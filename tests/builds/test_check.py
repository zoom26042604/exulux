from poe2_builder.builds.check import compare, snapshot
from poe2_builder.paths import ROOT


def build(problems=(), **stats):
    return {"stats": stats, "problems": list(problems)}


def test_builds_are_sorted_into_broken_changed_and_intact():
    before = {"a": build(Life=1000), "b": build(Life=1000), "c": build(Life=1000), "d": build(["Gemme inconnue : x"], Life=1000)}
    after = {"a": build(["Nœud passif inconnu : y"], Life=1000), "b": build(Life=1100), "c": build(Life=1010), "d": build(Life=1000)}
    a, b, c, d = compare(before, after)
    assert (a.status, a.problems) == ("cassé", ["Nœud passif inconnu : y"])
    assert (b.status, b.stats) == ("modifié", {"Life": (1000, 1100)})
    assert c.status == "intact"  # sous le seuil
    assert (d.status, d.fixed) == ("modifié", ["Gemme inconnue : x"])


def test_snapshot_reports_what_pob_does_not_know():
    data = snapshot(ROOT / "tests/fixtures/builds", "1_0")
    assert set(data) == {"sample/early.build", "sample/late.build"}
    late = data["sample/late.build"]
    assert late["stats"]["Life"] > 0
    assert len(late["problems"]) == 2  # l'objet et la gemme inventés, pas les simples remarques
