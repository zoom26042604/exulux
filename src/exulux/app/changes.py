"""Everything that changes a character: PoB must be able to load the result, then it is saved with its history."""
from __future__ import annotations

import json
import re

from ..builds.importer import estimate_level
from ..builds.share_code import decode_pob_code
from . import character as char
from .core import Core, in_engine, support_ids
from .goals import PLAY

QUALITY = 30  # 20% with currency; corruption and some uniques go further


class Changes(Core):
    @in_engine
    def create(self, name: str, class_name: str = "", text: str | None = None, copy_of: int | None = None,
               plan: bool = False, guide: dict | None = None) -> int:
        """New character or planned build: from a class, an imported build (PoB code or .build file), or a copy."""
        name = self._name(name)
        if copy_of:
            state = self.store.state(copy_of) | {"name": name, "guide": None}
            state["build"]["name"] = name
        else:
            found = self._parse(text) if text else {"class": None}
            chosen = found["class"] or class_name
            if chosen not in self.tree.class_int_id:
                raise ValueError("Choose a class.")
            state = char.new(name, chosen)
            if text:
                self._fill(state, found)
                if not found["level"]:
                    self._loaded = None
                    state["level"] = estimate_level(self.engine, char.to_build(state, self.campaign), self.tree)
            state["penalty"] = self.campaign.penalty(state["level"])
        if plan and not copy_of:  # a planned build assumes the campaign is finished; its choices remain to be made
            state["quests"] = {r["id"]: True for r in self.campaign.rewards if "options" not in r}
            state["penalty"] = min(char.PENALTIES)
        state["plan"] = bool(plan)
        state["guide"] = self._follow(guide)
        self._load(state)
        id = self.store.create(self.league.id, state, "Created")
        self.store.set("current", id)
        if log := self._log():
            self.store.set(f"log:{id}", log.stat().st_size)
        return id

    def select(self, id: int) -> None:
        self.store.state(id)
        self.store.set("current", id)

    def delete(self, id: int) -> None:
        self.store.delete(id)

    @in_engine
    def play(self, id: int, play: dict) -> None:
        """How to use the skills of a planned build: one text for each kind of fight, a step on each line."""
        state = self.store.state(id)
        if not state.get("plan"):
            raise ValueError("Only a planned build says how to play. Change the one your character follows.")
        if not isinstance(play, dict) or set(play) - set(PLAY) or \
                any(not isinstance(v, str) or len(v) > 4000 for v in play.values()):
            raise ValueError("Write at most 4000 letters for each kind of fight.")
        state["play"] = {k: play.get(k, "").strip() for k in PLAY if play.get(k, "").strip()}
        self.store.save(id, state, "How to play")

    @in_engine
    def update(self, id: int, values: dict) -> None:
        """Simple settings: name, level, penalty, priority, combat situation, target build."""
        def edit(state):
            follows = "penalty" not in values and state["penalty"] in (0, self.campaign.penalty(state["level"]))  # not chosen by the player
            for key, v in values.items():
                if key == "name":
                    state["name"] = state["build"]["name"] = self._name(v)
                elif key == "level" and type(v) is int and 1 <= v <= 100:
                    state["level"] = v
                elif key == "penalty" and type(v) is int and v in char.PENALTIES:
                    state["penalty"] = v
                elif key == "focus" and v in char.FOCUS:
                    state["focus"] = v
                elif key == "enemy" and v in char.ENEMIES:
                    state["enemy"] = v
                elif key == "conditions" and isinstance(v, list) and set(v) <= set(char.CONDITIONS):
                    state["conditions"] = sorted(v)
                elif key == "ascendancy" and (v == "" or self.tree.ascendancies.get(v, (None,))[0] == state["class"]):
                    char.set_ascendancy(state, v)
                elif key == "guide":
                    state["guide"] = self._follow(v, id)
                else:
                    raise ValueError(f"This value is not valid: {key}.")
            if follows and not state.get("plan"):
                state["penalty"] = self.campaign.penalty(state["level"])
        words = {"name": "Renamed", "level": f"Level {values.get('level')}", "penalty": "Resistance penalty", "focus": "Priority",
                 "conditions": "Combat conditions", "enemy": "Enemy", "ascendancy": "Ascendancy", "guide": "Target changed"}
        self._change(id, ", ".join(words.get(k, k) for k in values), edit)

    @in_engine
    def quest(self, id: int, reward: str, value) -> None:
        self.campaign.check(reward, value)

        def edit(state):
            if value is False:
                state["quests"].pop(reward, None)
            else:
                state["quests"][reward] = value
        self._change(id, f"Reward: {self.campaign.by_id[reward]['who']}", edit)

    @in_engine
    def take(self, id: int, nodes: list[str] | None = None, node: int | None = None) -> None:
        """Takes a suggested path, or a passive and the shortest path to it."""
        state = self.store.state(id)
        attribute = self._attribute(state)
        if nodes is None:
            internal = next((a for a in self.tree.ascendancies if self.sid.get(node, "").startswith(f"Ascendancy{a}")), None)
            first = internal and not state["build"]["ascendancy"]  # its first passive also chooses it
            self._load(state | {"build": state["build"] | {"ascendancy": internal}} if first else state)
            nodes = self.advisor.path(node)
        if not nodes or any(n not in self.tree.by_string_id for n in nodes):
            raise ValueError("This passive is already taken or cannot be reached.")
        ids = [self.tree.by_string_id[n] for n in nodes]
        have = self._taken(state)
        if len(char.connected(have | self._starts_of(state), [n for n in ids if n not in have], self.links)) < len(set(ids) - have):
            raise ValueError("This path no longer connects to the character's tree.")
        self._change(id, f"Took {self._named(nodes[-1])['name']}", lambda s: char.allocate(s, self.tree, nodes, attribute))

    @in_engine
    def refund(self, id: int, node: int) -> None:
        """Refunds a passive, and those no longer connected to the tree without it."""
        state = self.store.state(id)
        have = self._taken(state)
        if node not in have:
            raise ValueError("This passive is not taken.")
        kept = set(char.connected(self._starts_of(state), sorted(have - {node}), self.links))
        self._change(id, f"Refunded {self.tree.nodes[str(node)]['name']}", lambda s: char.refund(s, [self.sid[n] for n in have - kept]))

    @in_engine
    def attribute(self, id: int, node: int, attribute: str) -> None:
        self._change(id, f"{attribute} passive", lambda s: char.set_attribute(s, self.sid.get(node, ""), attribute))

    @in_engine
    def equip(self, id: int, slot: str, text: str | None) -> None:
        what, raw = f"Emptied {slot}", None
        if text:
            raw = text.strip().replace("\r\n", "\n")
            self._load(self.store.state(id))
            found = self.advisor.compare(raw, .5)
            if not found or slot not in [s["slot"] for s in found["slots"]]:
                raise ValueError("This item does not fit in that slot.")
            what = f"Equipped {found['item']['name']}"
        self._change(id, what, lambda s: self._equip(s, slot, raw))

    @in_engine
    def reroll(self, id: int, slot: str, values: dict, quality: int | None = None) -> None:
        """Changes the values of the modifiers of a worn item, not the modifiers themselves, and its quality."""
        numbers = {int(i): v for i, v in values.items()}
        if not self._is_slot(slot) or not all(isinstance(v, list) and all(type(n) in (int, float) for n in v) for v in numbers.values()):
            raise ValueError("These values cannot be read.")
        if quality is not None and (type(quality) is not int or not 0 <= quality <= QUALITY):
            raise ValueError(f"Quality goes from 0 to {QUALITY}%.")
        self._load(self.store.state(id))
        found = self.advisor.reroll(slot, numbers, quality)
        if "error" in found:
            raise ValueError(found["error"])
        self._change(id, f"Changed values on {slot}", lambda s: self._equip(s, slot, found["raw"]))

    @in_engine
    def runes(self, id: int, slot: str, index: int) -> list[dict]:
        """Runes that fit a socket of a worn item, with their effect and picture."""
        state = self.store.state(id)

        def compute():
            self._load(state)
            found = self.advisor.runes(slot, index, char.FOCUS[state["focus"]]) if slot in char.SLOTS and type(index) is int else None
            if found is None:
                raise ValueError("This item does not have that socket.")
            return [r | {"art": self.pictures.get("base", r["name"])} for r in found]
        return self._remember(state, f"runes {slot} {index}", compute)

    @in_engine
    def sockets(self, id: int, slot: str, runes: list[str]) -> None:
        """Changes how many sockets a worn item has, and what they hold ("None": empty)."""
        if slot not in char.SLOTS or not isinstance(runes, list) or not all(isinstance(r, str) for r in runes):
            raise ValueError("These sockets cannot be read.")
        self._load(self.store.state(id))
        found = self.advisor.sockets(slot, runes)
        if "error" in found:
            raise ValueError(found["error"])
        self._change(id, f"Changed runes on {slot}", lambda s: char.equip(s, slot, found["raw"]))

    @in_engine
    def skills(self, id: int, skills: list[dict]) -> None:
        """Replaces all gems: [{name, level, supports: [name]}]."""
        found = self._skill_list(skills, self.store.state(id))
        self._change(id, "Skill gems", lambda state: state["build"].update(skills=found))

    @in_engine
    def restore(self, id: int, entry: int) -> None:
        state, at = self.store.past_state(id, entry)

        def edit(current):
            current.clear()
            current.update(state)
        self._change(id, f"Went back to {at}", edit)

    def _change(self, id: int, what: str, edit) -> None:
        """Applies `edit`, checks that PoB can load the result, then saves it."""
        state = self.store.state(id)
        before = self._key(state)
        edit(state)
        if self._key(state) != before:
            self._load(state)
            self.store.save(id, state, what)

    def _attribute(self, state: dict) -> str:
        """Attribute most needed by gear and gems."""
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

    def _follow(self, v: dict | None, id: int | None = None) -> dict | None:
        """Checks the build to aim for."""
        if v is None:
            return None
        if isinstance(v, dict) and type(v.get("plan")) is int:
            if v["plan"] == id:
                raise ValueError("A build cannot aim for itself.")
            self.store.state(v["plan"])
            return {"plan": v["plan"]}
        raise ValueError("This build does not exist.")

    def _equip(self, state: dict, slot: str, raw: str | None) -> None:
        if char.is_jewel(slot) and self._is_slot(slot):
            char.set_jewel(state, self.sid[int(slot[6:])], raw)
        else:
            char.equip(state, slot, raw)

    def _skill_list(self, skills: list[dict], state: dict | None = None) -> list[dict]:
        """Gems of the interface -> gems of a .build file. A gem the character has stays, even if a patch removed it from PoB."""
        owned = {self._gem(i): i for s in (state["build"]["skills"] if state else []) for i in (s["id"], *support_ids(s))}

        def gem(name: str, support: bool) -> str:
            found = self.gem_ids.get((name, support))
            if not found and support:  # a "meta" gem (Cast on Critical) holds a skill
                found = self.gem_ids.get((name, False))
            found = found or owned.get(name)
            if not found:
                raise ValueError(f"Path of Building does not have a {'support' if support else 'skill'} gem called “{name}”.")
            return found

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
            if isinstance(s.get("part"), str) and re.fullmatch(r"\w+/\d+", s["part"]):
                entry["part"] = s["part"]
            out.append(entry)
        return out

    def _parse(self, text: str) -> dict:
        """Reads a PoB export code, or the content of a .build file (which does not give the level)."""
        text = text.strip()
        if text.startswith("{"):
            try:
                d = json.loads(text)
                data = {"ascendancy": d.get("ascendancy") or "", "passives": d.get("passives") or [], "skills": d.get("skills") or [],
                        "inventory_slots": d.get("inventory_slots") or [], "level": None}
                return data | {"class": self.tree.ascendancies.get(data["ascendancy"], (None,))[0]}
            except (ValueError, AttributeError, TypeError):
                raise ValueError("This .build file cannot be read.") from None
        try:
            xml = decode_pob_code(text)
        except Exception:  # base64, zlib or UTF-8: the code is damaged, or is not one
            raise ValueError("This is not a Path of Building code. In PoB: Import/Export Build, Generate, then Copy.") from None
        if "<PathOfBuilding2" not in xml:
            raise ValueError("This code is not from Path of Building for Path of Exile 2.")
        self._loaded = None
        self.engine.load_xml(xml)
        self.engine.recalc()
        return self.advisor.export()

    def _fill(self, state: dict, found: dict) -> None:
        state["class"], state["level"] = found["class"] or state["class"], found["level"] or state["level"]
        state["build"] |= {k: found[k] for k in ("ascendancy", "passives", "skills")} | {"inventory_slots": found.get("inventory_slots", [])}
        for i in found.get("items", []):
            if self._is_slot(i["slot"]):
                self._equip(state, i["slot"], i["raw"])
