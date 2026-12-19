"""Assemble le compagnon : état enregistré, calculs de PoB et journal du jeu."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
from importlib.metadata import version
from pathlib import Path
from typing import Any

from ..builds.build_file import BuildFile
from ..builds.importer import SLOT_MAP, estimate_level, load_into_engine
from ..builds.share_code import decode_pob_code
from ..league import League, active_league
from ..paths import SITE
from ..pob import PobEngine
from ..pob.tree import TreeIndex
from ..site import extract
from ..site.art import GameArt
from ..site.generate import add_pictures, gem_cards, write_art, write_assets
from . import character as char
from . import game_log
from .advisor import Advisor
from .campaign import Campaign
from .store import Store

ROUTE_POINTS = 12  # longueur de l'itinéraire conseillé
MEMORY = 40  # résultats gardés en mémoire
SCENE_TAIL = 400_000  # octets relus en fin de journal pour retrouver la zone actuelle


def _in_engine(f):
    """PoB a un seul état global : tout ce qui y touche passe par le même fil d'exécution."""
    @wraps(f)
    def run(self, *args, **kwargs):
        return self._thread.submit(f, self, *args, **kwargs).result()
    return run


def _support_ids(skill: dict) -> list[str]:
    return [x if isinstance(x, str) else x["id"] for x in skill.get("support_skills", [])]


class Companion:
    def __init__(self, assets: Path, store: Store | None = None, league: League | None = None, log: Path | None = None):
        self.league, self.store, self.assets = league or active_league(), store or Store(), assets
        self.campaign = Campaign.load(self.league)
        self.guides = self._read_guides()
        self._default_log, self._log_searched = log, log is not None
        self._thread = ThreadPoolExecutor(1)
        self._memo: dict[tuple, Any] = {}
        self._loaded: tuple[str, list[str]] | None = None
        self._art: dict[str, str | None] = {}
        self._start()

    @_in_engine
    def _start(self) -> None:
        self.engine, self.tree = PobEngine(), TreeIndex(self.league.tree_version)
        self.engine.run("newBuild()")
        self.icons = write_assets(self.assets, self.engine, self.tree)
        self.pictures = GameArt(self.assets / "items")
        self.advisor = Advisor(self.engine)
        gems = self.advisor.gems()
        self.gem_ids = {(g["name"], g["support"]): g["id"] for g in gems}
        self.gem_names = {g["id"]: g["name"] for g in gems}
        self.unique_names = self.advisor.uniques()
        self.links, self.starts = self.advisor.links()
        self.sid = {v: k for k, v in self.tree.by_string_id.items()}

    def close(self) -> None:
        self._thread.shutdown()

    # --- guides -----------------------------------------------------------
    def _read_guides(self) -> dict[str, dict]:
        out = {}
        for file in sorted(self.league.builds.glob("*/guide.json")):
            g = json.loads(file.read_text(encoding="utf-8"))
            out[file.parent.name] = {"folder": file.parent.name, "title": g["title"], "summary": g["summary"], "kind": g.get("kind", ""),
                                     "stages": [{"label": s["label"], "file": s["file"], "text": s.get("text", "")} for s in g["stages"]]}
        return out

    def stage_file(self, guide: str, file: str) -> Path:
        if guide not in self.guides or file not in [s["file"] for s in self.guides[guide]["stages"]]:
            raise ValueError("This guide does not exist in the current league.")
        return self.league.builds / guide / file

    def _stage_level(self, guide: str, file: str) -> int:
        """Niveau qu'il faut pour avoir tous les passifs de l'étape (estimé par PoB, puis gardé en base)."""
        path = self.stage_file(guide, file)
        build = BuildFile.load(path)
        if build.character:
            return build.character["level"]
        key = "level:" + hashlib.md5(path.read_bytes() + self.league.pob_commit.encode()).hexdigest()
        if (level := self.store.get(key)) is None:
            self._loaded = None
            level = estimate_level(self.engine, build, self.tree)
            self.store.set(key, level)
        return level

    def _target(self, state: dict) -> dict | None:
        """Étape du guide visée : celle choisie, sinon la première qui demande un niveau plus haut."""
        follow = state.get("guide")
        if follow and "plan" in follow:
            try:
                plan = self.store.state(follow["plan"])
            except LookupError:  # build supprimé depuis
                return None
            return {"plan": follow["plan"], "title": plan["name"], "label": plan["name"], "text": "", "auto": False,
                    "level": plan["level"], "key": self._key(plan)}
        if not follow or follow["folder"] not in self.guides:
            return None
        guide = self.guides[follow["folder"]]
        stages, level = guide["stages"], lambda s: self._stage_level(guide["folder"], s["file"])
        chosen = next((s for s in stages if s["file"] == follow.get("stage")), None)
        stage = chosen or next((s for s in stages if level(s) > state["level"]), stages[-1])
        return {"folder": guide["folder"], "title": guide["title"], **stage, "auto": not chosen, "level": level(stage)}

    def _target_build(self, target: dict) -> BuildFile:
        if "plan" in target:
            return char.to_build(self.store.state(target["plan"]), self.campaign)
        return BuildFile.load(self.stage_file(target["folder"], target["file"]))

    # --- chargement dans PoB ---------------------------------------------
    def _key(self, state: dict) -> str:
        return hashlib.md5(json.dumps(state, sort_keys=True).encode()).hexdigest()

    def _load(self, state: dict) -> list[str]:
        key = self._key(state)
        if not self._loaded or self._loaded[0] != key:
            self._loaded = None
            self._loaded = (key, load_into_engine(self.engine, char.to_build(state, self.campaign), self.tree))
        return self._loaded[1]

    def _remember(self, state: dict, what: str, compute) -> Any:
        target = (state.get("guide") or {}).get("plan")  # le conseil change aussi quand le build visé change
        key = (self._key(state), what, self._key(self.store.state(target)) if self._target(state) and target else None)
        if key not in self._memo:
            value = compute()
            while len(self._memo) >= MEMORY:
                self._memo.pop(next(iter(self._memo)))
            self._memo[key] = value
        return copy.deepcopy(self._memo[key])

    # --- lecture ----------------------------------------------------------
    def saved(self) -> dict[str, str]:
        """Personnages enregistrés dans la league, avec leur situation réelle : chemin -> nom."""
        out = {}
        for folder, guide in self.guides.items():
            for s in guide["stages"]:
                if self.stage_file(folder, s["file"]).with_suffix(".character.json").exists():
                    out[f"{folder}/{s['file']}"] = f"{guide['title']}, {s['label']}"
        return out

    def _guide_list(self) -> list[dict]:
        page = lambda folder: f"{self.league.id}/{folder}/index.html"
        return [g | {"page": f"/guides/{page(f)}" if (SITE / page(f)).exists() else None} for f, g in self.guides.items()]

    def _summary(self, id: int) -> dict:
        s, target = self.store.state(id), None
        if follow := s.get("guide"):
            target = self._target(s)
        ascendancy = self.tree.ascendancies.get(s["build"]["ascendancy"], (None, None))[1]
        look = ascendancy or s["class"]
        if look not in self._art:
            self._art[look] = write_art(ascendancy or "", s["class"], self.assets, self.icons)
        return {"id": id, "name": s["name"], "plan": bool(s.get("plan")), "level": s["level"], "class": s["class"], "ascendancy": ascendancy,
                "art": self._art[look], "aim": target and follow and f"{target['title']}" + ("" if "plan" in target else f", {target['label']}"),
                "last": self.store.history(id, 1)[0]["at"]}

    @_in_engine
    def overview(self) -> dict:
        characters = [self._summary(c["id"]) for c in self.store.characters(self.league.id)]
        current = self.store.get("current")
        if current not in [c["id"] for c in characters]:
            current = characters[0]["id"] if characters else None
        return {"league": {"name": self.league.name, "gameVersion": self.league.game_version, "pobDate": self.league.pob_date,
                           "late": self.league.pob_may_be_late},
                "characters": characters, "current": current, "guides": self._guide_list(),
                "classes": sorted({c for c, _ in self.tree.ascendancies.values()}), "saved": self.saved(),
                "gems": {"skills": sorted({n for n, s in self.gem_ids if not s}), "supports": sorted({n for n, s in self.gem_ids if s})},
                "conditions": char.CONDITIONS, "uniques": self.unique_names, "version": version("poe2-builder")}

    @_in_engine
    def character(self, id: int) -> dict:
        """Tout ce que la fiche du personnage affiche."""
        state = self.store.state(id)

        def compute() -> dict:
            data = extract.loaded(self.engine, char.to_build(state, self.campaign), self._load(state))
            add_pictures(data, self.icons, self.pictures)
            names = {g["name"] for s in data["skills"] for g in s}
            return {"stage": data | {"label": state["name"], "text": "", "file": "character.build"},
                    "gems": gem_cards(self.engine, names, self.icons, self.pictures),
                    "art": write_art(data["ascendancy"] or "", data["class"], self.assets, self.icons)}
        return self._remember(state, "character", compute) | {
            "id": id, "plan": bool(state.get("plan")), "name": state["name"], "level": state["level"], "penalty": state["penalty"], "focus": state["focus"],
            "conditions": state["conditions"], "points": char.points(state, self.campaign),
            "quests": state["quests"], "rewards": self.campaign.rewards, "skills": self._skill_names(state),
            "attributes": self._attributes(state), "follow": state.get("guide"), "target": self._target(state),
            "history": self.store.history(id)}

    def _attributes(self, state: dict) -> dict[int, str]:
        """Attribut choisi sur chaque passif d'attribut."""
        return {self.tree.by_string_id[p["id"]]: p["additional_text"].removeprefix("Allocate ") for p in state["build"]["passives"]
                if p["id"] in self.tree.by_string_id and (p.get("additional_text") or "").startswith("Allocate ")}

    def _gem(self, id: str) -> str:
        return self.gem_names.get(id, id.rsplit("/", 1)[-1])

    def _skill_names(self, state: dict) -> list[dict]:
        out = []
        for s in state["build"]["skills"]:
            level = re.match(r"Level (\d+)", s.get("additional_text") or "")
            out.append({"name": self._gem(s["id"]), "level": int(level[1]) if level else None,
                        "supports": [self._gem(x) for x in _support_ids(s)]})
        return out

    @_in_engine
    def advice(self, id: int) -> dict:
        """Passifs et gemmes : quoi prendre maintenant."""
        state = self.store.state(id)
        return self._remember(state, "advice", lambda: self._advice(state))

    def _named(self, sid: str) -> dict:
        return {"sid": sid, "name": self.tree.nodes[str(self.tree.by_string_id[sid])]["name"]}

    def _advice(self, state: dict) -> dict:
        weight, target = char.FOCUS[state["focus"]], self._target(state)
        out = {"target": target, "route": [], "gems": [], "extra": [], "ascendancy": [], "progress": None}
        taken = {p["id"] for p in state["build"]["passives"] if p["id"] in self.tree.by_string_id}
        wanted: set[int] = set()
        if target:
            build = self._target_build(target)
            ids = [i for i in build.passives if i in self.tree.by_string_id]
            main = [i for i in ids if not i.startswith("Ascendancy")]
            wanted = {self.tree.by_string_id[i] for i in main}
            out["progress"] = {"have": len(set(main) & taken), "all": len(set(main))}
            out["extra"] = [self._named(i) for i in sorted(taken - set(main)) if not i.startswith("Ascendancy")]
            out["ascendancy"] = [self._named(i) for i in ids if i.startswith("Ascendancy") and i not in taken]
            out["gems"] = self._gem_advice(state, build)
            self._load(state)
            out["route"] = self.advisor.route(wanted, ROUTE_POINTS, weight)
        self._load(state)
        out["nearby"] = self.advisor.nearby(wanted, weight)
        for step in out["route"] + out["nearby"]:
            step["icon"] = self.icons.get(step.get("icon"))
        return out

    def _own_dps(self, state: dict, index: int) -> float:
        """DPS de la compétence n° `index` du personnage, prise seule."""
        self._loaded = None
        load_into_engine(self.engine, char.to_build(state, self.campaign), self.tree)
        self.engine.run(f"build.mainSocketGroup = {index + 1}")
        self.engine.recalc()
        return self.engine.stats(["CombinedDPS"]).get("CombinedDPS", 0)

    def _gem_advice(self, state: dict, target: BuildFile) -> list[dict]:
        """Différences de gemmes avec l'étape visée, et ce qu'elles changent pour la compétence concernée."""
        have = {s["id"]: i for i, s in enumerate(state["build"]["skills"])}
        out = []
        for skill in target.skills:
            index, wanted = have.get(skill["id"]), _support_ids(skill)
            owned = _support_ids(state["build"]["skills"][index]) if index is not None else []
            add = [x for x in wanted if x not in owned]
            if index is not None and not add:
                continue
            change = None
            if index is not None and (before := self._own_dps(state, index)):
                after = copy.deepcopy(state)
                after["build"]["skills"][index]["support_skills"] = wanted
                change = self._own_dps(after, index) / before - 1
            out.append({"skill": self._gem(skill["id"]), "new": index is None, "add": [self._gem(x) for x in add],
                        "remove": [self._gem(x) for x in owned if x not in wanted], "from": skill.get("level_interval", [1])[0],
                        "dps": change, "supports": [self._gem(x) for x in wanted]})
        names = {n for e in out for n in (e["skill"], *e["add"], *e["remove"])}
        cards = gem_cards(self.engine, names, self.icons, self.pictures)
        return [e | {"cards": {n: cards[n] for n in (e["skill"], *e["add"], *e["remove"]) if n in cards}} for e in out]

    @_in_engine
    def gear(self, id: int) -> list[dict]:
        state = self.store.state(id)

        def compute():
            self._load(state)
            return self.advisor.gear(char.FOCUS[state["focus"]])
        return self._remember(state, "gear", compute)

    @_in_engine
    def compare(self, id: int, text: str) -> dict:
        state = self.store.state(id)
        self._load(state)
        found = self.advisor.compare(text.strip(), char.FOCUS[state["focus"]])
        if not found:
            raise ValueError("Path of Building does not recognise this item. Hover it in game, press Ctrl+C and paste everything here.")
        found["slots"] = [s for s in found["slots"] if s["slot"] in char.SLOTS]  # PoB a aussi des emplacements réservés à certaines classes
        item = found["item"]
        kind = ("unique", item["name"].split(", ")[0]) if item["rarity"] == "UNIQUE" else ("base", item["base"])
        item["art"] = self.pictures.get(*kind)
        item["tooHigh"] = (item.get("level") or 0) > state["level"]
        return found

    @_in_engine
    def unique(self, name: str) -> dict:
        """Texte d'un unique connu de PoB, avec des valeurs moyennes."""
        if not (text := self.advisor.unique(name)):
            raise ValueError(f"Path of Building does not have a unique called “{name}”. Copy yours in game instead.")
        return {"text": text}

    # --- changements ------------------------------------------------------
    def _change(self, id: int, what: str, edit) -> None:
        """Applique `edit`, vérifie que PoB charge le résultat, puis l'enregistre."""
        state = self.store.state(id)
        before = self._key(state)
        edit(state)
        if self._key(state) != before:
            self._load(state)
            self.store.save(id, state, what)

    def _attribute(self, state: dict) -> str:
        """Attribut le plus demandé par l'équipement et les gemmes."""
        self._load(state)
        s = self.engine.stats(["ReqStr", "ReqDex", "ReqInt"])
        most = max(("ReqInt", "ReqStr", "ReqDex"), key=lambda k: s.get(k, 0))
        return {"ReqStr": "Strength", "ReqDex": "Dexterity", "ReqInt": "Intelligence"}[most]

    @staticmethod
    def _name(name) -> str:
        name = re.sub(r"\s+", " ", str(name or "")).strip()
        if not 1 <= len(name) <= 40:
            raise ValueError("Give the character a name of 1 to 40 characters.")
        return name

    @_in_engine
    def create(self, name: str, class_name: str = "", guide: dict | None = None, source: str | None = None,
               stage: dict | None = None, copy_of: int | None = None, plan: bool = False) -> int:
        """Nouveau personnage ou build préparé : d'une classe, d'un personnage enregistré, d'une étape de guide ou d'un autre build."""
        name = self._name(name)
        if copy_of:
            state = self.store.state(copy_of) | {"name": name, "guide": None}
            state["build"]["name"] = name
        elif stage:
            build = BuildFile.load(self.stage_file(stage["folder"], stage["file"]))
            state = char.new(name, self.tree.ascendancies[build.ascendancy][0])
            state["level"] = self._stage_level(stage["folder"], stage["file"])
            state["build"] |= {"ascendancy": build.ascendancy} | {k: build.raw.get(k, []) for k in ("passives", "skills", "inventory_slots")}
            if plan:  # un build préparé suppose la campagne finie ; les choix restent à faire
                state["quests"] = {r["id"]: True for r in self.campaign.rewards if "options" not in r}
        elif source:
            if source not in self.saved():
                raise ValueError("This saved character does not exist.")
            build = BuildFile.load(self.league.builds / source)
            c = build.character or {}
            state = char.new(name, self.tree.ascendancies[build.ascendancy or ""][0]) | {
                "level": c["level"], "penalty": c.get("resistancePenalty", 0), "quests": c.get("quests", {}),
                "conditions": c.get("conditions", [])}
            state["build"] |= {"ascendancy": build.ascendancy} | {k: build.raw.get(k, []) for k in ("passives", "skills", "inventory_slots")}
        else:
            if class_name not in self.tree.class_int_id:
                raise ValueError("Choose a class.")
            state = char.new(name, class_name)
        state["plan"] = bool(plan)
        state["guide"] = self._follow(guide)
        self._load(state)
        id = self.store.create(self.league.id, state, "Created")
        self.store.set("current", id)
        if log := self._log():
            self.store.set(f"log:{id}", log.stat().st_size)
        return id

    def _follow(self, v: dict | None, id: int | None = None) -> dict | None:
        """Vérifie ce qu'on veut viser."""
        if v is None:
            return None
        if isinstance(v, dict) and type(v.get("plan")) is int:
            if v["plan"] == id:
                raise ValueError("A build cannot aim for itself.")
            self.store.state(v["plan"])
            return {"plan": v["plan"]}
        if not isinstance(v, dict) or v.get("folder") not in self.guides:
            raise ValueError("This guide does not exist in the current league.")
        if v.get("stage"):
            self.stage_file(v["folder"], v["stage"])
        return {"folder": v["folder"], "stage": v.get("stage")}

    def select(self, id: int) -> None:
        self.store.state(id)
        self.store.set("current", id)

    def delete(self, id: int) -> None:
        self.store.delete(id)

    @_in_engine
    def update(self, id: int, values: dict) -> None:
        """Réglages simples : nom, niveau, pénalité, priorité, situation de combat, guide suivi."""
        def edit(state):
            for key, v in values.items():
                if key == "name":
                    state["name"] = state["build"]["name"] = self._name(v)
                elif key == "level" and type(v) is int and 1 <= v <= 100:
                    state["level"] = v
                elif key == "penalty" and type(v) is int and v in char.PENALTIES:
                    state["penalty"] = v
                elif key == "focus" and v in char.FOCUS:
                    state["focus"] = v
                elif key == "conditions" and isinstance(v, list) and set(v) <= set(char.CONDITIONS):
                    state["conditions"] = sorted(v)
                elif key == "guide":
                    state["guide"] = self._follow(v, id)
                else:
                    raise ValueError(f"This value is not valid: {key}.")
        words = {"name": "Renamed", "level": f"Level {values.get('level')}", "penalty": "Resistance penalty", "focus": "Priority",
                 "conditions": "Combat conditions", "guide": "Guide followed"}
        self._change(id, ", ".join(words.get(k, k) for k in values), edit)

    @_in_engine
    def quest(self, id: int, reward: str, value) -> None:
        self.campaign.check(reward, value)

        def edit(state):
            if value is False:
                state["quests"].pop(reward, None)
            else:
                state["quests"][reward] = value
        self._change(id, f"Reward: {self.campaign.by_id[reward]['who']}", edit)

    @_in_engine
    def take(self, id: int, nodes: list[str] | None = None, node: int | None = None) -> None:
        """Prend un chemin conseillé, ou un passif et le plus court chemin qui y mène."""
        state = self.store.state(id)
        attribute = self._attribute(state)
        if nodes is None:
            nodes = self.advisor.path(node)
        if not nodes or any(n not in self.tree.by_string_id for n in nodes):
            raise ValueError("This passive is already taken or cannot be reached.")
        ids = [self.tree.by_string_id[n] for n in nodes]
        have = self._taken(state)
        if len(char.connected(have | self._starts_of(state), [n for n in ids if n not in have], self.links)) < len(set(ids) - have):
            raise ValueError("This path no longer connects to the character's tree.")
        self._change(id, f"Took {self._named(nodes[-1])['name']}", lambda s: char.allocate(s, self.tree, nodes, attribute))

    @_in_engine
    def refund(self, id: int, node: int) -> None:
        """Rend un passif, et ceux qui ne tiennent plus à l'arbre sans lui."""
        state = self.store.state(id)
        have = self._taken(state)
        if node not in have:
            raise ValueError("This passive is not taken.")
        kept = set(char.connected(self._starts_of(state), sorted(have - {node}), self.links))
        self._change(id, f"Refunded {self.tree.nodes[str(node)]['name']}", lambda s: char.refund(s, [self.sid[n] for n in have - kept]))

    @_in_engine
    def attribute(self, id: int, node: int, attribute: str) -> None:
        self._change(id, f"{attribute} passive", lambda s: char.set_attribute(s, self.sid.get(node, ""), attribute))

    @_in_engine
    def equip(self, id: int, slot: str, text: str | None) -> None:
        what, raw = f"Emptied {slot}", None
        if text:
            raw = text.strip().replace("\r\n", "\n")
            self._load(self.store.state(id))
            found = self.advisor.compare(raw, .5)
            if not found or slot not in [s["slot"] for s in found["slots"]]:
                raise ValueError("This item does not fit in that slot.")
            what = f"Equipped {found['item']['name']}"
        self._change(id, what, lambda s: char.equip(s, slot, raw))

    @_in_engine
    def reroll(self, id: int, slot: str, values: dict) -> None:
        """Change les valeurs des modificateurs d'un objet porté, sans changer les modificateurs."""
        numbers = {int(i): v for i, v in values.items()}
        if slot not in char.SLOTS or not all(isinstance(v, list) and all(type(n) in (int, float) for n in v) for v in numbers.values()):
            raise ValueError("These values cannot be read.")
        self._load(self.store.state(id))
        found = self.advisor.reroll(slot, numbers)
        if "error" in found:
            raise ValueError(found["error"])
        self._change(id, f"Changed values on {slot}", lambda s: char.equip(s, slot, found["raw"]))

    @_in_engine
    def skills(self, id: int, skills: list[dict]) -> None:
        """Remplace toutes les gemmes : [{name, level, supports: [nom]}]."""
        def gem(name: str, support: bool) -> str:
            found = self.gem_ids.get((name, support))
            if not found and support:  # une gemme « méta » (Cast on Critical) porte une compétence
                found = self.gem_ids.get((name, False))
            if not found:
                raise ValueError(f"Path of Building does not have a {'support' if support else 'skill'} gem called “{name}”.")
            return found

        def edit(state):
            out = []
            for s in skills:
                level = s.get("level")
                if level is not None and not (type(level) is int and 1 <= level <= 40):
                    raise ValueError("A gem level goes from 1 to 40.")
                entry = {"id": gem(s["name"], False)}
                if level:
                    entry["additional_text"] = f"Level {level}"
                if s.get("supports"):
                    entry["support_skills"] = [gem(x, True) for x in dict.fromkeys(s["supports"])]
                out.append(entry)
            state["build"]["skills"] = out
        self._change(id, "Skill gems", edit)

    @_in_engine
    def import_build(self, id: int, text: str) -> None:
        """Importe un code d'export de PoB, ou le contenu d'un fichier .build."""
        text, slots = text.strip(), None
        if text.startswith("{"):
            try:
                d = json.loads(text)
                data = {"ascendancy": d.get("ascendancy") or "", "passives": d.get("passives") or [], "skills": d.get("skills") or []}
                slots = d.get("inventory_slots") or []
                data["class"], data["level"] = self.tree.ascendancies.get(data["ascendancy"], (None,))[0], None
            except ValueError:
                raise ValueError("This .build file cannot be read.") from None
        else:
            try:
                xml = decode_pob_code(text)
            except Exception:  # base64, zlib ou UTF-8 : le code est abîmé ou ce n'en est pas un
                raise ValueError("This is not a Path of Building code. In PoB: Import/Export Build, Generate, then Copy.") from None
            if "<PathOfBuilding2" not in xml:
                raise ValueError("This code is not from Path of Building for Path of Exile 2.")
            self._loaded = None
            self.engine.load_xml(xml)
            self.engine.recalc()
            data = self.advisor.export()

        def edit(state):
            state["class"], state["level"] = data["class"] or state["class"], data["level"] or state["level"]
            state["build"] |= {k: data[k] for k in ("ascendancy", "passives", "skills")} | {"inventory_slots": slots or []}
            for i in data.get("items", []):
                if i["slot"] in char.SLOTS:
                    char.equip(state, i["slot"], i["raw"])
        self._change(id, "Imported a build", edit)

    @_in_engine
    def restore(self, id: int, entry: int) -> None:
        state, at = self.store.past_state(id, entry)

        def edit(current):
            current.clear()
            current.update(state)
        self._change(id, f"Went back to {at}", edit)

    def export(self, id: int) -> tuple[str, str]:
        """Fichier .build du personnage, sans nos ajouts, pour le Build Planner du jeu."""
        items, state = self.character(id)["stage"]["items"], self.store.state(id)
        build, worn = state["build"], {i["slot"]: i for i in items}
        for e in build["inventory_slots"]:
            item = worn.get(SLOT_MAP.get((e["inventory_id"], e.get("slot_x", 0))))
            if e.pop("raw", None) and item:
                if item["rarity"] == "UNIQUE":
                    e["unique_name"] = item["name"].split(", ")[0]
                lines = item["implicits"] + [m["line"] for m in item["mods"]]
                e["additional_text"] = "\n".join([item["base"], *(f"{n}. {l}" for n, l in enumerate(lines, 1))])
        if not build["ascendancy"]:
            del build["ascendancy"]
        return re.sub(r'[\\/:*?"<>|]+', "-", state["name"]) + ".build", json.dumps(build, ensure_ascii=False, indent=1)

    def backup(self) -> str:
        """Tous les personnages et builds de la league, pour les garder ou les mettre sur un autre ordinateur."""
        return json.dumps({"league": self.league.id, "builds": [
            {"id": c["id"], "state": self.store.state(c["id"])} for c in self.store.characters(self.league.id)]}, ensure_ascii=False, indent=1)

    @_in_engine
    def add_backup(self, text: str) -> None:
        """Ajoute les builds d'une copie. Ceux qui sont déjà là ne changent pas."""
        try:
            builds = json.loads(text)["builds"]
            states = {b["id"]: char.new(self._name(b["state"]["name"]), b["state"]["class"]) | b["state"] for b in builds}
            for s in states.values():
                self._load(s)  # rien n'est ajouté si un seul est illisible
        except Exception:
            raise ValueError("This is not a copy of your builds, or it is damaged.") from None
        old = self.store.characters(self.league.id)
        have = {json.dumps(self.store.state(c["id"]) | {"guide": None}, sort_keys=True): c["id"] for c in old}
        ids = {}
        for i, s in states.items():
            same = have.get(json.dumps(s | {"guide": None}, sort_keys=True))
            ids[i] = same or self.store.create(self.league.id, s, "Added from a copy")
        for i, s in states.items():  # les builds visés ont pris un nouveau numéro
            if ids[i] not in have.values() and "plan" in (s.get("guide") or {}):
                aim = ids.get(s["guide"]["plan"])
                self.store.save(ids[i], s | {"guide": aim and {"plan": aim}}, "Added from a copy")

    # --- journal du jeu ---------------------------------------------------
    def _log_path(self) -> Path | None:
        if custom := self.store.get("log-path"):
            return Path(custom) if Path(custom).is_file() else None
        if not self._log_searched:
            self._default_log, self._log_searched = game_log.find(), True
        return self._default_log

    def _log(self) -> Path | None:
        """Journal à lire, si le joueur a donné son accord."""
        return self._log_path() if self.store.get("log-on", False) else None

    def set_log(self, on: bool, path: str | None = None) -> None:
        missing = ValueError("The game log was not found. Give the full path of Client.txt, in the logs folder of the game.")
        if path:
            file = Path(path.strip().strip('"'))
            if file.name.lower() != "client.txt" or not file.is_file():
                raise missing
            self.store.set("log-path", str(file))
        log = self._log_path()
        if on and not log:
            raise missing
        self.store.set("log-on", bool(on))
        if on:
            for c in self.store.characters(self.league.id):  # on part de maintenant
                self.store.set(f"log:{c['id']}", log.stat().st_size)

    def live(self, id: int) -> dict:
        """Zone actuelle, et changements lus dans le journal depuis la dernière réponse du joueur."""
        log, state = self._log(), self.store.state(id)
        if not log:
            return {"on": False, "found": self._log_path() is not None}
        now = game_log.read(log, max(0, log.stat().st_size - SCENE_TAIL))
        here = [r for r in self.campaign.missing(state["quests"]) if now.scene and now.scene in (r["area"], r.get("turnIn"))]
        return {"on": True, "scene": now.scene, "sceneLevel": now.scene_level, "here": here, "changes": self._changes(id, state, log)}

    def _taken(self, state: dict) -> set[int]:
        return {self.tree.by_string_id[p["id"]] for p in state["build"]["passives"] if p["id"] in self.tree.by_string_id}

    def _starts_of(self, state: dict) -> set[int]:
        """Départs de l'arbre pour la classe et l'ascendance. Sans ascendance, toutes celles de la classe sont possibles."""
        chosen = self.tree.ascendancies.get(state["build"]["ascendancy"], (None, None))[1]
        own = [a for c, a in self.tree.ascendancies.values() if c == state["class"] and chosen in (None, a)]
        return {n for n, name in self.starts.items() if name == state["class"] or name in own}

    def _changes(self, id: int, state: dict, log: Path, stop: int | None = None) -> dict | None:
        found = game_log.read(log, self.store.get(f"log:{id}", log.stat().st_size), stop)
        have = self._taken(state)
        ids = lambda names: [self.tree.by_string_id[i] for i in names if i in self.tree.by_string_id]
        refunded = [n for n in ids(found.refunded) if n in have]
        new = char.connected((have | self._starts_of(state)) - set(refunded), [n for n in ids(found.allocated) if n not in have], self.links)
        level = {n.casefold(): v for n, v in found.levels.items()}.get(state["name"].casefold(), 0)
        node = lambda n: self._named(self.sid[n]) | {"attribute": bool(self.tree.nodes[str(n)].get("isAttribute"))}
        points = [{"scene": scene, "points": n, "rewards": r} for scene, n in found.points
                  if (r := self.campaign.points_from(state["quests"], scene, n))]
        out = {"end": found.end, "level": level if level > state["level"] else None, "allocated": [node(n) for n in new],
               "refunded": [node(n) for n in refunded], "points": points}
        return out if any(out[k] for k in ("level", "allocated", "refunded", "points")) else None

    @_in_engine
    def apply_log(self, id: int, end: int, accept: bool, attributes: dict, rewards: list[str]) -> None:
        """Applique (ou écarte) les changements montrés, lus jusqu'à la position `end`."""
        log, state = self._log(), self.store.state(id)
        if not log:
            raise ValueError("The game log is not followed.")
        changes = accept and self._changes(id, state, log, end)
        if changes:
            usual = self._attribute(state)
            for r in rewards:
                self.campaign.check(r, True)

            def edit(s):
                s["level"] = changes["level"] or s["level"]
                char.refund(s, [n["sid"] for n in changes["refunded"]])
                for n in changes["allocated"]:
                    choice = attributes.get(n["sid"], usual)
                    if choice not in char.ATTRIBUTES:
                        raise ValueError("Choose Strength, Dexterity or Intelligence.")
                    char.allocate(s, self.tree, [n["sid"]], choice)
                s["quests"] |= {r: True for r in rewards}
            self._change(id, "From the game log", edit)
        self.store.set(f"log:{id}", end)
