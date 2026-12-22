"""Every page of the interface, opened in Edge: the engine of the application's own window, already part of Windows 11."""
import os
import threading
import time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from exulux.app.server import make_server
from exulux.app.service import App
from exulux.app.store import Store

SAMPLE = Path(__file__).parents[1] / "fixtures" / "builds" / "sample" / "late.build"
TABS = ["now", "campaign", "character", "gear", "gems", "passives", "builds", "loot", "merchants", "guide", "settings"]
WAIT = 60  # seconds: the first calculation of a page takes several, more on a busy computer
# A block that could not be drawn shows its error instead of its content (`fill` in api.js), so the page itself does not fail
BROKEN = "() => [...document.querySelectorAll('#main p.down:only-child')].filter(p => /undefined|null|not a function|not defined/.test(p.textContent)).map(p => p.textContent)"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    folder = tmp_path_factory.mktemp("web")
    app = App(folder / "assets", Store(folder / "c.db"), log=folder / "none.txt")
    app.newer = lambda now=False: {}  # no question to GitHub about new versions
    text = SAMPLE.read_text(encoding="utf-8")
    plan = app.create("Plan", text=text, plan=True)
    app.select(app.create("Ada", text=text, guide={"plan": plan}))
    server = make_server(app, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/"
    server.shutdown()
    app.close()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        yield browser
        browser.close()


@pytest.fixture
def page(browser, site):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_default_timeout(WAIT * 1000)
    page.errors, page.asked = [], set()
    page.on("request", lambda r: page.asked.add(r) if "/api/" in r.url else None)
    page.on("requestfinished", page.asked.discard)
    page.on("requestfailed", page.asked.discard)
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    page.on("response", lambda r: page.errors.append(f"{r.status} {r.url}") if "/api/" in r.url and r.status >= 400 else None)
    page.goto(site)
    page.wait_for_selector(".tabs a")
    yield page
    page.close()


def settle(page):
    """Waits for the end of what the page asked: an answer often leads to another question."""
    limit, quiet = time.monotonic() + WAIT, 0
    while quiet < 3:
        assert time.monotonic() < limit, f"still waiting for {[r.url for r in page.asked] or page.inner_text('#main .loading')}"
        page.wait_for_timeout(50)
        quiet = 0 if page.asked or page.locator("#main .loading").count() else quiet + 1


def go(page, tab):
    page.evaluate("tab => { location.hash = tab; }", tab)
    page.wait_for_selector(f'nav.tabs a[href="#{tab}"][aria-current="page"]')
    settle(page)


@pytest.mark.parametrize("tab", TABS)
def test_page_is_drawn_without_error_at_every_width(page, tab):
    go(page, tab)
    assert len(page.inner_text("#main").strip()) > 40
    assert page.evaluate(BROKEN) == [] and page.errors == []
    for width in (1440, 768, 320):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{tab} is wider than a {width} px window"


def test_every_tab_of_the_menu_is_tested(page):
    assert page.eval_on_selector_all("nav.tabs a", "links => links.map(a => a.hash.slice(1))") == TABS


def test_a_section_opened_or_closed_stays_so_after_another_page(page):
    seen = set()
    for tab in TABS:
        go(page, tab)
        for key in page.eval_on_selector_all("#main details[data-fold]", "all => all.map(d => d.dataset.fold)"):
            seen.add(key)
            section = f'details[data-fold="{key}"]'
            before = page.eval_on_selector(section, "d => d.open")
            page.click(f"{section} > summary")
            go(page, "guide")
            go(page, tab)
            assert page.eval_on_selector(section, "d => d.open") is not before, key
    assert {"vendor", "left-out"} <= seen
    assert page.errors == []


def test_character_page_lists_the_stats(page):
    go(page, "character")
    assert page.locator("#all-stats dt").count() > 20


def test_character_page_saves_a_reward_and_keeps_its_history(page):
    go(page, "character")
    page.locator("[data-act=sheet-reward]:visible").first.click()
    settle(page)
    assert page.locator("[data-act=sheet-reward]:visible").first.get_attribute("aria-pressed") == "true"
    page.get_by_role("button", name="History").click()
    page.locator(".ch-past [data-act=restore]").first.click()
    settle(page)
    page.get_by_role("button", name="Rewards").click()
    assert page.locator("[data-act=sheet-reward]:visible").first.get_attribute("aria-pressed") == "false"
    assert page.errors == []


def test_list_of_gems_scrolls_by_itself(page):
    go(page, "gems")
    assert page.eval_on_selector("#vault-list", "l => l.scrollHeight > l.clientHeight && getComputedStyle(l).overflowY === 'auto'")


def test_gems_page_shows_the_error_of_a_failed_calculation(page):
    page.route("**/api/bench", lambda r: r.fulfill(status=400, content_type="application/json", body='{"error": "The engine stopped."}'))
    go(page, "gems")
    page.locator("#bench-numbers", has_text="The engine stopped.").wait_for()
    assert "The engine stopped." in page.inner_text("#vault-list")


@pytest.fixture
def follower(page):
    """A new character that follows a build with two skills. Goes back to the first character afterwards."""
    ask = "([path, body]) => fetch('/api/' + path, body && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(async r => { const d = await r.json(); if (!r.ok) throw new Error(d.error); return d; })"
    call = lambda path, body=None: page.evaluate(ask, [path, body])
    first = call("overview")["current"]
    plan = call("create", {"name": "Two skills", "class": "Sorceress", "plan": True})["id"]
    call("update", {"id": plan, "level": 90})
    call("skills", {"id": plan, "skills": [{"name": "Spark", "supports": ["Controlled Destruction", "Rapid Casting II"]}, {"name": "Orb of Storms", "supports": []}]})
    id = call("create", {"name": "Bea", "class": "Sorceress", "guide": {"plan": plan}})["id"]
    call("update", {"id": id, "level": 90})
    call("select", {"id": id})
    page.reload()
    page.wait_for_selector(".tabs a")
    skills = lambda: [[s["name"], s["supports"]] for s in call(f"character?id={id}")["skills"]]
    skills.set = lambda skills: call("skills", {"id": id, "skills": skills})
    yield skills
    call("select", {"id": first})


def test_each_gem_of_the_build_is_taken_on_its_own(page, follower):
    go(page, "gems")
    have = lambda name: page.locator("#goal-gems").get_by_role("button", name=f"I have it: {name}", exact=True)
    aim(page)
    assert follower() == [] and have("Orb of Storms").count() == 1
    assert have("Rapid Casting II").count() == 0  # a support goes in a skill: first the skill
    have("Spark").click()
    settle(page)
    assert follower() == [["Spark", []]] and have("Spark").count() == 0
    for width in (320, 1440):  # the buttons are whole
        page.set_viewport_size({"width": width, "height": 900})
        rows = page.eval_on_selector_all(".to-get li", "all => all.map(li => [li.lastElementChild.getBoundingClientRect().right, li.closest('section').getBoundingClientRect().right])")
        assert len(rows) == 2 and all(right <= edge for right, edge in rows), rows
    have("Rapid Casting II").click()
    settle(page)
    assert follower() == [["Spark", ["Rapid Casting II"]]]
    assert have("Rapid Casting II").count() == 0 and have("Controlled Destruction").count() == 1
    assert page.errors == []


def test_a_support_takes_the_place_of_its_lesser_version_then_of_one_the_build_does_not_use(page, follower):
    follower.set([{"name": "Spark", "supports": ["Arcane Surge", "Rapid Casting I"]}])
    page.reload()
    go(page, "gems")
    aim(page)
    for name, supports in (("Rapid Casting II", ["Arcane Surge", "Rapid Casting II"]), ("Controlled Destruction", ["Rapid Casting II", "Controlled Destruction"])):
        page.locator("#goal-gems").get_by_role("button", name=f"I have it: {name}", exact=True).click()
        settle(page)
        assert follower() == [["Spark", supports]]


def aim(page, on=True):
    """Shows the gems of the build act by act, or those of the character."""
    page.click(f"[data-act='gems-aim'][data-v='{str(on).lower()}']")
    settle(page)


def guide(page, does, gem, skill=None):
    aim(page)
    if skill:  # its supports show once it is chosen
        page.locator("#goal-gems .gm-head", has_text=skill).click()
    page.locator("#goal-gems").get_by_role("button", name=f"{does}: {gem}", exact=True).click()
    settle(page)


def on_character(page):
    """The chosen skill of the character, and the gems in its sockets."""
    aim(page, False)
    return page.inner_text(".gm-entry.on .gm-name b"), page.eval_on_selector_all(".gm-entry.on .slot-ring.has", "all => all.map(b => b.dataset.gem)")


def test_gems_taken_in_the_guide_show_on_the_character_at_once(page, follower):
    go(page, "gems")
    guide(page, "I have it", "Orb of Storms")
    guide(page, "I have it", "Spark")
    assert on_character(page) == ("Spark", [])
    guide(page, "I have it", "Rapid Casting II")
    assert on_character(page) == ("Spark", ["Rapid Casting II"])
    assert page.locator("[data-act='bench-keep']").count() == 0  # nothing left to save, and nothing to lose
    guide(page, "Take out", "Rapid Casting II")
    assert on_character(page) == ("Spark", []) and follower() == [["Orb of Storms", []], ["Spark", []]]
    aim(page)
    page.click("[data-act='goal-gems']")
    settle(page)
    assert sorted(follower()) == [["Orb of Storms", []], ["Spark", ["Controlled Destruction", "Rapid Casting II"]]]
    assert page.locator("[data-act='bench-keep']").count() == 0
    assert page.errors == []


def test_a_gem_being_tried_stays_when_another_is_taken_in_the_guide(page, follower):
    follower.set([{"name": "Spark", "supports": []}])
    page.reload()
    go(page, "gems")
    page.fill("#vault-find", "Arcane Surge")
    page.click("#vault-list [data-act='bench-put']")
    settle(page)
    guide(page, "I have it", "Rapid Casting II")
    assert on_character(page) == ("Spark", ["Arcane Surge", "Rapid Casting II"])
    assert follower() == [["Spark", ["Rapid Casting II"]]]  # the one being tried is not saved yet
    page.click("[data-act='bench-keep']")
    settle(page)
    assert follower() == [["Spark", ["Arcane Surge", "Rapid Casting II"]]]


def test_a_finished_skill_of_the_guide_can_be_changed(page, follower):
    follower.set([{"name": "Spark", "supports": ["Controlled Destruction", "Rapid Casting II"]}, {"name": "Orb of Storms", "supports": []}])
    page.reload()
    go(page, "gems")
    guide(page, "Take out", "Controlled Destruction", "Spark")
    assert follower()[0] == ["Spark", ["Rapid Casting II"]]
    guide(page, "Take out", "Orb of Storms", "Orb of Storms")
    assert follower() == [["Spark", ["Rapid Casting II"]]]


def test_the_gear_page_offers_uniques_and_the_gems_page_extra_skills(page):
    go(page, "gear")
    page.click("[data-act='gear-mode'][data-v='\"aim\"']")
    settle(page)
    offered = page.locator(".finds .UNIQUE")
    assert offered.count() and page.locator(".finds span").first.inner_text()
    go(page, "gems")
    aim(page)
    page.click("[data-act='gems-tab'][data-v='\"out\"']")
    settle(page)
    extra = page.locator("#extras li b").all_inner_texts()
    page.click("#extras .gm-tile >> nth=0")
    assert page.inner_text("#gem-tip h2") == extra[0] and "Why" in page.inner_text("#gem-tip")
    assert extra and not {x.lower() for x in extra} & {x.lower() for x in page.locator("#goal-gems .gm-name b").all_inner_texts()}
    assert page.errors == []


DAGGER = """Item Class: Daggers
Rarity: Magic
Heated Glass Shank of Menace
--------
Physical Damage: 4-7
Fire Damage: 1-4 (fire)
Critical Hit Chance: 17.40% (augmented)
Attacks per Second: 1.85
--------
Item Level: 3
--------
{ Prefix Modifier "Heated" (Tier: 10) — Damage, Elemental, Fire, Attack }
Adds 1(1-2) to 4(3-5) Fire Damage
{ Suffix Modifier "of Menace" (Tier: 6) — Attack, Critical }
16(10-16)% increased Critical Hit Chance
"""
FOUND = """Item Class: Gloves
Rarity: Rare
Doom Paw
Righteous Cuffs
--------
Item Level: 60
--------
+80 to maximum Life
+35% to Fire Resistance"""


def test_an_item_is_checked_worn_corrected_and_taken_off(page):
    go(page, "gear")
    page.click("[data-act='gear-tool'][data-v='\"check\"']")
    page.fill("#item-text", FOUND)
    page.click("[data-form='check'] button")
    settle(page)
    assert "Doom Paw" in page.inner_text("#gear-mid") and "Life" in page.inner_text("#gear-right")
    page.click("[data-act='equip']")
    settle(page)
    page.click("[data-act='gear-edit']")
    page.fill("#values input >> nth=0", "70")
    page.click("#values button")
    settle(page)
    assert "+70 to maximum Life" in page.inner_text("#gear-mid")
    page.click("[data-act='gear-beside'][data-v='\"uniques\"']")
    settle(page)
    assert page.locator("#gear-list .UNIQUE").count() > 5
    page.click("[data-act='take-off']")
    settle(page)
    assert "Doom Paw" not in page.inner_text("#gear-mid")
    assert page.errors == []


def test_a_weapon_is_put_in_the_second_set(page):
    go(page, "gear")
    page.click("[data-act='gear-set'][data-v='2'] >> nth=0")
    page.click("[data-act='gear-tool'][data-v='\"check\"']")
    page.fill("#item-text", DAGGER)
    page.click("[data-form='check'] button")
    settle(page)
    first = page.locator("#gear-right .verdicts li").first  # the set in hand comes first
    assert "weapon set II" in first.inner_text()
    first.get_by_role("button", name="Put it in weapon set II").click()
    settle(page)
    assert "Heated Glass Shank" in page.inner_text("#gear-mid") and "weapon set II" in page.inner_text("#gear-mid")
    assert page.locator("[data-act='gear-set'][data-v='2'][aria-pressed='true']").count()
    page.click("[data-act='take-off']")
    settle(page)
    assert page.errors == []


def test_an_item_read_in_a_picture_is_compared_at_once(page):
    page.route("**/api/screenshot", lambda r: r.fulfill(json={"text": FOUND, "doubt": []}))  # what Windows would have read
    go(page, "gear")
    page.click("[data-act='gear-tool'][data-v='\"check\"']")
    page.set_input_files("[data-shot-file]", {"name": "item.png", "mimeType": "image/png", "buffer": b"picture"})
    page.wait_for_selector("#gear-mid .item-card")
    settle(page)
    assert "Doom Paw" in page.inner_text("#gear-mid") and page.locator("#gear-right [data-act='equip']").count() == 1
    assert page.errors == []


def test_the_loot_filter_is_downloaded(page):
    go(page, "loot")
    assert page.locator("#lt-looks li").count() > 5 and "you wear" not in page.inner_text("#lt-looks")
    with page.expect_download() as got:
        page.click("#main a[download]")
    assert got.value.suggested_filename == "Exulux for all.filter"
    text = Path(got.value.path()).read_text(encoding="utf-8")
    assert "# TYPE:     0-SOFT" in text and "Divine Orb" in text and page.errors == []


def test_merchants_follow_the_chosen_act(page):
    go(page, "merchants")
    assert page.locator(".gr-search input").count() > 0
    for box in page.locator(".gr-search input").all():
        assert 0 < len(box.input_value()) <= 250
    page.click(".stop >> nth=1")
    settle(page)
    assert "act 2" in page.inner_text("#mc-text") and page.errors == []


@pytest.mark.parametrize("width", [320, 768, 1151, 1300, 1440])
def test_the_tabs_never_cover_each_other(page, width):
    page.set_viewport_size({"width": width, "height": 900})
    boxes = page.eval_on_selector_all(".who, #up, nav.tabs a", "all => all.map(e => e.getBoundingClientRect()).map(r => [r.left, r.top, r.right, r.bottom])")
    for i, a in enumerate(boxes):
        assert a[0] >= 0 and a[2] <= width
        for b in boxes[i + 1:]:
            assert a[2] <= b[0] + 1 or b[2] <= a[0] + 1 or a[3] <= b[1] + 1 or b[3] <= a[1] + 1, (a, b)


def test_every_tool_of_the_inventory_opens_and_goes_back(page):
    go(page, "gear")
    for tool in ("check", "uniques", "forge", "filter"):
        page.click(f"[data-act='gear-tool'][data-v='\"{tool}\"']")
        settle(page)
        assert len(page.inner_text("#gear-mid")) > 40, tool
        if tool == "forge":
            page.click("#gear-list [data-act='forge-base'] >> nth=0")
            settle(page)
            page.click("#forge-offers [data-act='forge-add'] >> nth=0")
            settle(page)
            assert page.locator(".made .MAGIC").count() == 1
            page.click("[data-act='gear-back']")
            settle(page)
        page.click("[data-act='gear-back']")
        settle(page)
        assert page.locator("#gear-mid .doll").count() == 1, tool
    assert page.errors == []


def test_the_act_chosen_under_the_page_is_the_one_every_page_shows(page):
    go(page, "gems")
    page.click('.stop[data-v="3"]')
    settle(page)
    for tab in ("gear", "passives", "settings"):
        go(page, tab)
        assert page.get_attribute('.stop[data-v="3"]', "aria-checked") == "true"
    assert page.inner_text('[data-of="CombinedDPS"]').startswith("of ")  # Ada follows a build: its number is beside hers
    page.focus('.stop[data-v="3"]')
    page.keyboard.press("ArrowRight")
    settle(page)
    assert page.evaluate("document.activeElement.dataset.v") == "4"
    assert page.errors == []


def test_the_size_of_the_interface_is_kept(page):
    go(page, "settings")
    assert page.inner_text("#size output") == "85%"
    page.click('#size [aria-label="Larger"]')
    settle(page)
    page.reload()
    page.wait_for_selector("#size output")
    assert page.inner_text("#size output") == "90%"
    assert page.evaluate("getComputedStyle(document.querySelector('.top')).zoom") == "0.9"
    page.click('#size [aria-label="Smaller"]')
    settle(page)
    assert page.errors == []


def test_passive_opened_from_the_list_shows_beside_the_tree(page):
    go(page, "passives")
    page.click('.stop[data-v="1"]')
    settle(page)
    assert page.inner_text("#ps-title") == "Act 1"
    page.locator('#ps-list [data-act="ps-open"]').first.click()
    page.wait_for_selector("#ps-card.on")
    assert page.inner_text("#ps-card h3") == page.locator("#ps-list .ps-row b").first.inner_text()
    page.keyboard.press("Escape")
    page.wait_for_selector("#ps-card", state="hidden")
    page.fill("#ps-find", "maximum life")
    assert int(page.inner_text("#ps-found").split()[0]) > 5
    assert page.errors == []


def test_campaign_choice_is_made_on_the_tree(page):
    go(page, "passives")
    page.locator("#ps-list button", has_text="Venom Draught").click()
    option = page.locator("#ps-card .opt", has_text="Mana Regeneration Rate")
    option.click()
    page.wait_for_selector('#ps-card .opt[aria-pressed="true"]:has-text("Mana Regeneration Rate")')
    settle(page)
    rewards = page.evaluate("fetch('/api/overview').then(r => r.json()).then(o => fetch('/api/character?id=' + o.current)).then(r => r.json()).then(c => c.quests)")
    assert rewards["venom-draught"] == 2
    page.locator("#ps-list button", has_text="25% increased Mana Regeneration Rate").wait_for()
    page.click("#ps-card >> text=I do not have it yet")
    settle(page)
    assert page.errors == []


def test_campaign_steps_and_rewards_are_ticked_on_the_road(page):
    go(page, "campaign")
    page.click('.stop[data-v="2"]')
    settle(page)
    assert page.inner_text("#cp-act") == "Act 2" and page.locator('.cp-acts [aria-current="true"]').inner_text().startswith("Act 2")
    before = int(page.inner_text("#cp-count").split()[0])
    page.locator("#cp-road [data-step]:not(:checked)").first.click()
    page.wait_for_function("n => parseInt(document.getElementById('cp-count').textContent) === n", arg=before + 1)
    page.locator("#cp-road [data-reward-check]:not(:checked)").first.click()
    page.wait_for_function("n => parseInt(document.getElementById('cp-count').textContent) === n", arg=before + 2)
    settle(page)
    assert page.inner_text("#cp-act") == "Act 2"  # a reward redraws the page, not the act chosen
    page.reload()
    page.wait_for_selector("#cp-road .cp-step")
    page.click('.stop[data-v="2"]')
    settle(page)
    assert int(page.inner_text("#cp-count").split()[0]) == before + 2
    assert page.errors == []


def test_guide_reads_part_by_part(page):
    go(page, "guide")
    page.locator("#gd-text button").click()
    assert page.inner_text("#gd-title") == "While you play" and page.evaluate("document.activeElement.id") == "gd-title"
    page.locator(".gd-list button").last.click()
    assert page.inner_text("#gd-title") == "Keep your builds" and page.locator("#gd-text button").count() == 0
    assert page.errors == []


def test_now_says_what_to_do_in_the_act_chosen(page):
    go(page, "now")
    page.click('.stop[data-v="2"]')
    assert page.get_attribute('.stop[data-v="2"]', "aria-checked") == "true"  # at once, before the numbers
    settle(page)
    assert page.inner_text("#nw-act") == "Act 2" and page.locator("#nw-todo h3", has_text="Gear to look for").count() == 1
    line = page.locator("#nw-todo .nw-deed button").first
    name = line.locator("b").inner_text()
    line.click()
    page.wait_for_selector("#ps-card h3")
    assert page.inner_text("#ps-card h3") == name
    assert page.errors == []


def test_a_gem_can_be_dragged_into_a_socket_and_back_to_the_list(page):
    go(page, "gems")
    aim(page, False)
    page.click(".gm-entry .gm-head >> nth=0")
    settle(page)
    before = on_character(page)[1]
    for gem in before:  # room for one
        page.drag_and_drop(f'.gm-entry.on [data-gem="{gem}"]', "#vault-list")
        settle(page)
    assert on_character(page)[1] == []
    gem = page.get_attribute("#vault-list .gm-tile >> nth=0", "data-gem")
    page.drag_and_drop("#vault-list .gm-tile >> nth=0", ".gm-entry.on .slot-ring >> nth=2")
    settle(page)
    assert on_character(page)[1] == [gem]
    page.click("[data-act='bench-cancel']")
    settle(page)
    assert page.locator(".gm-entry").first.locator(".slot-ring.has").evaluate_all("all => all.map(b => b.dataset.gem)") == before
    assert page.errors == []


def test_a_build_is_created_renamed_copied_and_deleted(page):
    go(page, "builds")
    names = lambda: page.locator("#bd-list li b").all_inner_texts()
    before = names()
    mine = page.inner_text(".who b")
    page.click("#bd-list >> text=New build")
    page.fill("#create [name=name]", "Fresh")
    page.check('#create [value="Witch"]', force=True)
    page.click("text=Create the build")
    page.wait_for_function("document.querySelector('.who b')?.textContent === 'Fresh'")
    go(page, "builds")
    assert "Fresh" in names()
    page.click("#bd-sheet summary >> text=Rename")
    page.fill("[data-form=rename] [name=name]", "Fresher")
    page.click("[data-form=rename] button")
    page.wait_for_function("document.querySelector('.who b')?.textContent === 'Fresher'")
    page.click("text=Make a copy")
    page.wait_for_function("document.querySelector('.who b')?.textContent === 'Fresher copy'")
    for name in ("Fresher copy", "Fresher"):
        if page.inner_text(".who b") != name:
            page.locator("#bd-list li button", has_text=name).click()
            page.click("#bd-sheet >> text=Open this build")
            page.wait_for_function("name => document.querySelector('.who b')?.textContent === name", arg=name)
            go(page, "builds")
        if not page.locator("[data-form=delete] [name=confirm]").is_visible():
            page.click("#bd-sheet summary >> text=Delete")
        page.fill("[data-form=delete] [name=confirm]", name)
        page.click("text=Delete for good")
        page.wait_for_function("name => document.querySelector('.who b') && document.querySelector('.who b').textContent !== name", arg=name)
        settle(page)
    if page.inner_text(".who b") != mine:
        page.locator("#bd-list li button", has_text=mine).click()
        page.click("#bd-sheet >> text=Open this character")
        page.wait_for_function("name => document.querySelector('.who b')?.textContent === name", arg=mine)
        settle(page)
        go(page, "builds")
    assert names() == before
    assert page.errors == []


def test_changing_page_while_a_character_loads_breaks_nothing(page):
    go(page, "builds")
    held = []
    page.route("**/api/character?*", lambda r: held.append(r))  # a slow answer
    page.click("#bd-list [data-act='look'][data-v='1']")  # Plan
    page.click("#bd-sheet >> text=Open this build")
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(50)
    page.evaluate("location.hash = 'character'")
    page.wait_for_timeout(500)
    assert held and page.errors == []
    for route in held:
        route.continue_()
    page.unroute("**/api/character?*")
    page.wait_for_function("document.querySelector('.who b')?.textContent === 'Plan'")
    settle(page)
    go(page, "builds")
    page.click("#bd-list [data-act='look'][data-v='2']")  # Ada
    page.click("#bd-sheet >> text=Open this character")
    page.wait_for_function("document.querySelector('.who b')?.textContent === 'Ada'")
    settle(page)
    assert page.errors == []


def test_first_launch_asks_who_you_play(page):
    over = page.evaluate("fetch('/api/overview').then(r => r.json())")
    page.route("**/api/overview", lambda r: r.fulfill(json=over | {"current": None, "characters": []}))
    page.reload()
    page.wait_for_selector("#create")
    assert page.inner_text("h1") == "Who are you playing?" and page.locator("nav.tabs").count() == 0
    page.check('#create [value="Witch"]', force=True)
    assert "witch" in page.get_attribute("#bd-art", "src")
    page.click("text=Read how it works")
    page.wait_for_selector(".gd-list")
    page.click("text=Create a character")
    page.wait_for_selector("#create")
    assert page.errors == []


def test_jewels_a_build_could_use_show_on_its_tree(page):
    go(page, "passives")
    found = page.evaluate("fetch('/api/overview').then(r => r.json()).then(o => fetch('/api/jewels?id=' + o.current)).then(r => r.json())")
    wanted = found["sockets"] + found["near"]
    assert wanted
    page.click(f'#ps-list [data-act="ps-open"][data-v="{wanted[0]["node"]}"]')
    page.wait_for_selector("#ps-card.on")
    text = page.inner_text("#ps-card")
    assert wanted[0]["base"] in text and "undefined" not in text and page.locator("#ps-card li").count() == len(wanted[0]["mods"])
    assert page.errors == []


def test_downloads_can_be_turned_off_in_settings(page):
    go(page, "settings")
    pictures = page.locator('.gr-switch', has_text="Download missing pictures")
    for state in ("false", "true"):
        pictures.click()
        page.wait_for_selector(f'.gr-switch[aria-checked="{state}"]:has-text("Download missing pictures")')
    assert page.errors == []


def test_animations_follow_windows_until_the_player_chooses(page):
    still = lambda: page.evaluate("document.documentElement.classList.contains('still')")
    page.emulate_media(reduced_motion="no-preference")
    page.wait_for_selector("html:not(.still)")
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_selector("html.still")
    go(page, "settings")
    page.click("#motion")
    page.wait_for_selector('#motion[aria-checked="true"]')
    settle(page)
    page.reload()
    page.wait_for_selector("#motion")
    assert not still()  # kept, although Windows says otherwise
    faded = page.evaluate("""() => { window.fades = 0; const real = document.startViewTransition.bind(document);
                             document.startViewTransition = f => { window.fades++; return real(f); }; }""")
    assert faded is None
    go(page, "gear")
    page.locator(".gr-all .slot[data-slot]").first.click()
    page.wait_for_selector(".item-card.big")
    page.locator('[data-act="gear-back"]').first.click()
    page.wait_for_selector(".gr-all .slot[data-slot]")
    assert page.evaluate("window.fades") == 3
    page.evaluate("fetch('/api/motion', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{\"on\": null}'})")
    settle(page)
    assert page.errors == []


def test_the_answer_from_before_stays_until_the_new_one_is_here(page):
    go(page, "gear")
    known = page.inner_text("#gear-left")
    held = []
    page.route("**/api/gear?*", lambda r: held.append(r))  # a slow calculation
    page.click("#up")
    page.wait_for_selector("#gear-left .before .updating")
    during = page.inner_text("#gear-left")
    assert len(known) > 60 and during.replace("Updating", "").split() == known.split()
    for route in held:
        route.continue_()
    page.unroute("**/api/gear?*")
    page.wait_for_function("!document.querySelector('.before')")
    assert held and page.errors == []


def test_a_new_version_is_downloaded_then_waits_for_the_restart(page):
    answer = {"version": "9.0.0", "url": "https://github.com/", "notes": ["Something new"], "file": {"size": 39e6}, "possible": True, "weight": None, "update": {"step": "idle"}}
    asked = []
    page.route("**/api/release", lambda r: r.fulfill(json=answer))
    page.route("**/api/update-*", lambda r: (asked.append(r.request.url.rsplit("/", 1)[1]), r.fulfill(body="null", content_type="application/json")))
    page.reload()
    panel = page.locator("#update")
    panel.get_by_role("button", name="Install it", exact=True).wait_for()
    answer["weight"] = 4_400_000
    panel.get_by_role("button", name="Install it (4.4 MB)").wait_for()  # the size comes once known
    answer["update"] = {"step": "download", "done": 1_100_000, "size": 4_400_000}
    panel.get_by_role("button", name="Install it").click()
    panel.get_by_text("1.1 of 4.4 MB").wait_for()
    answer["update"] = {"step": "ready"}
    panel.get_by_role("button", name="Restart Exulux").wait_for()
    for width in (320, 768, 1440):
        page.set_viewport_size({"width": width, "height": 800})
        box = panel.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= width
    if folder := os.environ.get("SHOT"):
        panel.screenshot(path=folder)
    panel.get_by_role("button", name="Restart Exulux").click()
    page.wait_for_timeout(200)
    assert asked == ["update-start", "update-restart"]
