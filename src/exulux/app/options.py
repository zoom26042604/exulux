"""What a player can choose besides the build: uniques as good as the gear to aim for, a rare in the place of a unique, and extra skills."""
from __future__ import annotations

import copy
import re

from ..sheet.assets import gem_cards
from . import character as char
from .goals import Goals

CLOSE = -0.05  # overall loss up to which a unique is as good as the ideal rare, which is hard to find
FASTER, SLOWER_BUT = 0.1, -0.15  # a unique that moves this much faster is worth this loss
BRINGS = 0.05  # damage, survival or speed a unique must add to be worth a line
OFFERED = 2  # uniques by slot
HELPS = 0.02  # damage a curse must add
SOCKETS, SOCKET_REACH = 3, 5  # jewel sockets shown near a build that takes none, and how far they can be


class Options(Goals):
    def goal_uniques(self, id: int, act: int = 0) -> dict | None:
        """By slot, the uniques to wear in the place of the rare to aim for at the end of an act, and a rare in the place of a unique."""
        goal, plan = self.goal(id, act), self._plan(self.store.state(id))
        if not goal or not plan:
            return None

        def compute() -> dict:
            state, weight = self._stage_state(plan, act), char.FOCUS[plan["focus"]]
            self._load(state)
            uniques, rares = {}, {}
            for i in goal["stage"]["items"]:
                slot = i["slot"]
                if re.match(r"Flask|Charm|Jewel", slot) or slot.endswith("Swap"):
                    continue
                if i["rarity"] == "UNIQUE":
                    if base := self.advisor.top_base(slot, state["level"]):
                        rares[slot] = self.workshop.rare(slot, base, state["level"], weight)
                    continue
                found = [u | {"source": u.get("source")} for u in self.workshop.alternatives(slot, state["level"], bool(act), self.league.name, weight)
                         if max(u["dps"], u["ehp"], u["speed"]) >= BRINGS and (u["score"] >= CLOSE or u["speed"] >= FASTER and u["score"] >= SLOWER_BUT)]
                if found:
                    best = found[:OFFERED]
                    fast = max(found, key=lambda u: u["speed"])
                    if fast["speed"] >= FASTER and fast not in best:
                        best[-1] = fast
                    uniques[slot] = best
            return {"act": act, "uniques": uniques, "rares": rares}
        return self._remember(plan, f"goal uniques {act}", compute)

    def jewels(self, id: int) -> dict:
        """The jewel to look for in each empty socket of the complete build. When it takes no socket: the closest ones, with their path."""
        plan = self._plan(self.store.state(id))
        if not plan:
            return {"sockets": [], "near": []}

        def compute() -> dict:
            weight, keys = char.FOCUS[plan["focus"]], {"dps": "CombinedDPS", "ehp": "TotalEHP"}
            self._load(plan)
            taken, before = self.advisor.tree_sockets(), self.engine.stats([*keys.values()])
            held = {i["slot"] for i in self._slots(plan)}

            def jewel(node: int, path: list[int], ratio: dict) -> dict | None:
                g = self.advisor.jewel(node, weight)
                if not g or not g["look"]:
                    return None
                mods, count = [], {"Prefix": 0, "Suffix": 0}
                for m in g["look"]:
                    if count[m["kind"]] < 2:
                        count[m["kind"]] += 1
                        mods.append(m["tiers"][m["best"] - 1]["lines"])
                # The path and the jewel together, from the lowest rolls to the highest
                gains = {end: {k: ratio[k] * (1 + g[end][k]) - 1 for k in keys} for end in ("low", "high")}
                return {"node": node, "path": path, "base": g["base"], "art": self.pictures.get("base", g["base"]), "mods": mods} | gains

            sockets = [j for n in taken if f"Jewel {n}" not in held and (j := jewel(n, [], dict.fromkeys(keys, 1)))]
            near = []
            for s in [] if taken else self.advisor.sockets_near(SOCKET_REACH)[:SOCKETS]:
                more = copy.deepcopy(plan)
                char.allocate(more, self.tree, [n["sid"] for n in s["path"]])
                self._load(more)
                after = self.engine.stats([*keys.values()])
                ratio = {k: (after.get(v) or 0) / before[v] if before.get(v) else 1 for k, v in keys.items()}
                if j := jewel(s["id"], [n["id"] for n in s["path"]], ratio):
                    near.append(j)
            return {"sockets": sockets, "near": near}
        return self._remember(plan, "jewels", compute)

    def extras(self, id: int, act: int = 0) -> dict | None:
        """Skills worth trying outside the build: to move faster, for bosses, to stay alive. The build does not need them."""
        goal, plan = self.goal(id, act), self._plan(self.store.state(id))
        if not goal or not plan:
            return None

        def compute() -> dict:
            state = self._stage_state(plan, act)
            self._load(state)
            own = self.engine.stats(["Str", "Dex", "Int", "SpiritUnreserved", "CombinedDPS", "Life", "EnergyShield"])
            kinds = {b["name"]: b["type"] for b in self.item_bank["bases"]}
            worn = {i["slot"]: kinds.get(i["base"]) for i in goal["stage"]["items"]}
            hands = {worn.get("Weapon 1"), worn.get("Weapon 2")} - {None}
            other = sorted({worn.get("Weapon 1 Swap"), worn.get("Weapon 2 Swap")} - {None})
            used = {s["name"] for s in self._skill_names(plan)}
            out, measured = [], []
            for x in self.campaign.extras:
                gem = self.gem_bank.get(("skill", x["skill"]))
                if not gem or x["skill"] in used or x.get("energyShield") and own.get("EnergyShield", 0) < own.get("Life", 0) / 2:
                    continue
                spirit, level = gem.get("spirit") or 0, self._used_from({"id": self.gem_ids[x["skill"], False]})
                if level > (self.campaign.reach(act) if act else state["level"]) or spirit > (own.get("SpiritUnreserved") or 0):
                    continue
                kind = x.get("needs") or (None if not gem["weapons"] or hands & set(gem["weapons"]) else gem["weapons"][0])
                swap = bool(kind) and kind not in hands
                needs = dict(gem["needs"])
                if swap:
                    for k, v in self._easiest(kind).items():
                        needs[k] = max(needs.get(k, 0), v)
                entry = {k: x[k] for k in ("skill", "for", "why", "how", "source")} | {
                    "level": level, "spirit": spirit, "key": "Persistent" not in (gem.get("tags") or ""), "weapon": kind, "swap": swap,
                    "holds": other if swap and kind not in other else [],
                    "lacks": {k: round(v - (own.get(k) or 0)) for k, v in needs.items() if v > (own.get(k) or 0)}}
                (measured if x.get("measure") else out).append(entry)
            before = own.get("CombinedDPS") or 0
            for entry in measured if before else []:
                tried = copy.deepcopy(state)
                tried["build"]["skills"].append({"id": self.gem_ids[entry["skill"], False], "support_skills": []})
                self._load(tried)
                entry["dps"] = (self.engine.stats(["CombinedDPS"]).get("CombinedDPS") or 0) / before - 1
            if helps := [e for e in measured if e.get("dps", 0) >= HELPS]:
                out.append(max(helps, key=lambda e: e["dps"]))
            order = {k: n for n, k in enumerate(("speed", "bosses", "safety"))}
            return {"act": act, "extras": sorted(out, key=lambda e: order[e["for"]]),
                    "spirit": [s for s in ("Weapon 1", "Weapon 2") for i in goal["stage"]["items"]
                               if i["slot"] == s and any("to Spirit" in m["line"] for m in i["mods"])],
                    "keys": [sum(s["key"] for s in goal["skills"]), goal["keys"]],
                    "gems": gem_cards(self.engine, {e["skill"] for e in out}, self.icons, self.pictures)}
        return self._remember(plan, f"extras {act}", compute)

    def _easiest(self, kind: str) -> dict[str, int]:
        """What the easiest item of this type asks for."""
        bases = [b for b in self.item_bank["bases"] if b["type"] == kind]
        first = min(bases, key=lambda b: (b["level"], sum(b.get(k) or 0 for k in ("str", "dex", "int")), b["name"]))
        return {k: first[k.lower()] for k in ("Str", "Dex", "Int") if first.get(k.lower())}
