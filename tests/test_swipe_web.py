"""U995: the swipe app's phone screen and its route contract, the static half.

These hold what the screen may load and what it calls: nothing from any host
but the Mac, the client's paths exactly the contract's, the answers it sends
exactly the batch ``answers.parse_batch`` reads, and every file shipped as
package data. The browser half, ``tests/browser/swipe_app.cjs``, needs Node with
Playwright and a browser, which the Mac's battery cannot be assumed to have and
for which no skip may be constructed here, so it is not collected by the suite:
it is run by hand, ``node tests/browser/swipe_app.cjs <scenario>``, and its
result is in the unit's record (docs/restart/u995.md, and docs/restart/u996.md
for the pack and offline scenarios).
"""

from __future__ import annotations

import fnmatch
import json
import re
import struct
import tomllib
from pathlib import Path

from cratekit.swipe import answers, service, store

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "src" / "cratekit" / "swipe" / "web"
SCRIPT = ROOT / "tests" / "browser" / "swipe_app.cjs"
CONTRACT = json.loads((WEB / "contract.json").read_text(encoding="utf-8"))


def _web_files() -> list[Path]:
    return sorted(p for p in WEB.iterdir() if p.is_file())


#: The icons are the app's only files that are not text (U996).
_BINARY = {".png"}


def test_no_web_file_names_another_host() -> None:
    """No CDN, no outside font, no analytics: no address with a host at all."""
    for path in _web_files():
        if path.suffix in _BINARY:
            continue
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"(?i)\b(?:https?|wss?):|(?<![:/\w])//[\w.-]+\.\w", text), path.name
        assert "@import" not in text, path.name


def test_the_page_pins_its_sources_to_its_own_origin() -> None:
    html = (WEB / "index.html").read_text(encoding="utf-8")
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', html)
    assert policy, "the page carries a content security policy"
    for directive in ("default-src 'self'", "script-src 'self'", "connect-src 'self'",
                      "style-src 'self'", "media-src 'self' blob:"):
        assert directive in policy.group(1)


def _client_paths() -> dict[str, str]:
    source = (WEB / "api.js").read_text(encoding="utf-8")
    block = re.search(r"export const PATHS = \{(.*?)\};", source, re.S)
    assert block, "api.js declares its paths in one place"
    prefix = re.search(r'export const PREFIX = "([^"]+)"', source).group(1)
    return {name: value.replace("${PREFIX}", prefix)
            for name, value in re.findall(r"(\w+): `([^`]+)`", block.group(1))}


def test_the_client_calls_exactly_the_contract_routes() -> None:
    routes = CONTRACT["routes"]
    expected = {name: route["path"].split("{")[0] for name, route in routes.items()}
    assert _client_paths() == expected
    assert all(route["path"].startswith(CONTRACT["prefix"] + "/") for route in routes.values())


def test_the_versions_agree() -> None:
    source = (WEB / "api.js").read_text(encoding="utf-8")
    client = int(re.search(r"export const VERSION = (\d+);", source).group(1))
    assert CONTRACT["version"] == client == answers.BATCH_VERSION


def test_the_answers_body_is_the_batch_parse_batch_reads() -> None:
    """One answer of each kind the phone sends, with exactly the contract's fields
    and the shapes outbox.js gives them, is read whole by the engine."""
    fields = set(CONTRACT["routes"]["answers"]["request"]["answers"][0])
    sent = re.findall(r"^\s+(\w+)[,:]", re.search(
        r"const answer = \{(.*?)\};", (WEB / "outbox.js").read_text(encoding="utf-8"), re.S).group(1), re.M)
    assert set(sent) | {"value"} == fields
    base = {"phone": "phone-1", "content_id": "7", "artist": "A", "title": "T",
            "location": "/fixture/7.mp3", "phone_time": "2026-12-01T06:20:47.706Z"}
    batch = [{**base, "id": f"a{i}", "kind": kind, **({"value": value} if value else {})}
             for i, (kind, value) in enumerate([
                 ("like", ""), ("dislike", ""), ("skip", ""), ("favorite", ""),
                 ("vocals", "yes"), ("vocals", "no"), ("genre", "verified"), ("genre", "Techno"),
                 ("energy", "low"), ("energy", "medium"), ("energy", "high"), ("energy", "peak")])]
    assert all(set(one) <= fields for one in batch)
    read = answers.parse_batch(json.dumps({"version": CONTRACT["version"], "answers": batch}),
                               lambda genre: genre == "Techno")
    assert [str(a.kind) for a in read] == [one["kind"] for one in batch]


def test_the_deal_item_is_the_deal_verbs_item_plus_its_addresses() -> None:
    item = set(CONTRACT["routes"]["deal"]["reply"]["tracks"][0])
    verb = (ROOT / "src" / "cratekit" / "swipe" / "deal_cli.py").read_text(encoding="utf-8")
    facts = set(re.findall(r'"(\w+)": str\(getattr\(row', verb))
    extra = set(re.findall(r'^\s+"(\w+)": (?:_model_vocals|hand\.|hand_energy\(|content_id in|band,|split,|day_added\()', verb, re.M))
    assert facts and extra
    assert item == {"content_id"} | facts | extra | {"clip", "cover"}


def test_every_web_file_ships_as_package_data() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = data["tool"]["setuptools"]["package-data"]["cratekit.swipe"]
    for path in _web_files():
        relative = f"web/{path.name}"
        assert any(fnmatch.fnmatch(relative, pattern) for pattern in patterns), relative


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path.name
    return struct.unpack(">II", data[16:24])


def test_the_app_installs_to_the_home_screen() -> None:
    """U996: a manifest the page links, standalone, with icons that are what they say."""
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert '<link rel="manifest" href="manifest.webmanifest">' in html
    assert '<link rel="apple-touch-icon" href="icon-180.png">' in html
    manifest = json.loads((WEB / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == manifest["scope"] == "./"
    assert {icon["sizes"] for icon in manifest["icons"]} == {"180x180", "512x512"}
    for icon in manifest["icons"]:
        width, height = _png_size(WEB / icon["src"])
        assert icon["sizes"] == f"{width}x{height}"


def _shell() -> set[str]:
    source = (WEB / "sw.js").read_text(encoding="utf-8")
    block = re.search(r"const SHELL = \[(.*?)\];", source, re.S)
    assert block, "sw.js names the files it keeps in one place"
    return set(re.findall(r'"([^"]+)"', block.group(1)))


def test_the_worker_keeps_every_file_the_app_loads() -> None:
    """Offline, a file missing from the worker's list would leave the app broken."""
    loaded = {p.name for p in _web_files()} - {"sw.js", "CONTRACT.md", "contract.json"}
    assert _shell() == loaded | {"./"}


def test_the_service_serves_every_file_the_worker_keeps() -> None:
    """U996: each shell file is a flat name the swipe service serves, with its
    type; every reply carries no-store (tests/test_swipe_service.py holds it), so
    a new worker or shell reaches the phone the next time it is online."""
    for name in _shell() - {"./"}:
        assert service._WEB_NAME.fullmatch(name), name
        assert Path(name).suffix in service._WEB_TYPES, name
    assert service._WEB_TYPES[".webmanifest"] == "application/manifest+json"
    assert service._WEB_TYPES[".png"] == "image/png"
    assert service._WEB_TYPES[".js"].startswith("text/javascript")


def test_the_worker_leaves_the_routes_alone() -> None:
    """The Mac's replies are never kept or answered by the worker: answers and
    clips are the app's own stores, and a cached reply would be a stale read back."""
    source = (WEB / "sw.js").read_text(encoding="utf-8")
    fetch = source[source.index('addEventListener("fetch"'):]
    guard = fetch.index('url.pathname.startsWith("/api/")) return;')
    assert guard < fetch.index("event.respondWith(")
    assert 'request.method !== "GET"' in fetch[:guard]
    assert "url.origin !== self.location.origin" in fetch[:guard]


def test_the_worker_registers_only_in_a_secure_context() -> None:
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert 'if ("serviceWorker" in navigator && window.isSecureContext) {' in app
    assert 'navigator.serviceWorker.register("sw.js")' in app


def test_only_the_read_back_drops_a_clip() -> None:
    """U996: a clip leaves the phone when the Mac's reply names its answer as
    recorded, the store's own two outcomes, and never at the send."""
    pack = (WEB / "pack.js").read_text(encoding="utf-8")
    outcomes = re.search(r"export const READ_BACK = new Set\(\[(.*?)\]\);", pack).group(1)
    assert set(re.findall(r'"([^"]+)"', outcomes)) == {store.RECORDED, store.ALREADY_RECORDED}
    outbox = (WEB / "outbox.js").read_text(encoding="utf-8")
    assert outbox.count("this.onReadBack(") == 1
    success = outbox[outbox.index("api.sendAnswers("):outbox.index(".catch((error) =>")]
    assert "this.onReadBack(reply.results || []);" in success
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert "onReadBack: (results) => pack.readBack(results)" in app


def test_the_answers_and_the_clips_are_separate_stores() -> None:
    """Clearing the clips loses no answer: the outbox is in localStorage and its own
    IndexedDB database (U1042), the pack in the swipe-pack database, and neither
    file touches the other's."""
    outbox = (WEB / "outbox.js").read_text(encoding="utf-8")
    pack = (WEB / "pack.js").read_text(encoding="utf-8")
    assert 'export const DB_NAME = "swipe-outbox";' in outbox and "swipe-pack" not in outbox
    assert "localStorage.setItem(KEY" in outbox and "indexedDB.open(DB_NAME" in outbox
    assert "indexedDB.open(" in pack and "localStorage.setItem" not in pack and "swipe-outbox" not in pack


def test_every_save_writes_both_stores_and_the_start_merges_first() -> None:
    """U1042: one save writes both stores, and every IndexedDB write waits behind
    the start's read of it, so a write never overwrites answers not yet merged."""
    outbox = (WEB / "outbox.js").read_text(encoding="utf-8")
    save = outbox[outbox.index("  save() {"):outbox.index("  async merge() {")]
    assert "localStorage.setItem(KEY" in save and "writeDb(this.db" in save
    assert "this.ready = this.ready.then(" in save
    assert "this.ready = this.merge();" in outbox
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert "outbox.ready.then(() => pack.prune(" in app


def test_nothing_is_sent_while_the_phone_is_offline() -> None:
    """An answer given offline stays unsent, so it stays undoable."""
    outbox = (WEB / "outbox.js").read_text(encoding="utf-8")
    flush = outbox[outbox.index("async flush("):]
    assert flush.index("if (navigator.onLine === false) return null;") < flush.index("one.sent = true;")


def test_a_switch_names_what_it_let_go_on_the_next_deal() -> None:
    """U1027, U1045: the rows let go to make room for a source are sent with the next deal, within
    the Mac's bound, and forgotten only once a deal reply came."""
    pack = (WEB / "pack.js").read_text(encoding="utf-8")
    bound = int(re.search(r"export const RELEASED_MAX = (\d+);", pack).group(1))
    assert bound == service.RELEASED_MAX
    switch = pack[pack.index("  switchTo(source) {"):pack.index("  async makeRoom(")]
    assert "this.update(" not in switch, "U1045: a switch lets nothing go"
    room = pack[pack.index("  async makeRoom("):pack.index("  /** What the browser says")]
    assert "letGo.push(String(row.content_id));" in room
    assert room.index("this.update(") < room.index("this.released.add(id)")
    once = pack[pack.index("  async dealOnce("):pack.index("async function fetchRow(")]
    sent = once.index("reply = await api.deal(count, source, named, wantedOrder());")
    assert once.index("for (const id of named) this.released.delete(id);") < sent
    assert sent < once.index("for (const id of named) this.released.add(id);")
    assert once.count("if (run.stop") == 2 and once.count("this.released.add(") == 4
    # U1045: a refusal names what the deal brought and never stored.
    assert "for (const left of loaded.slice(at)) this.released.add(left.row.content_id);" in once
    client = (WEB / "api.js").read_text(encoding="utf-8")
    assert 'query.set("released", released.join(","));' in client
    assert "released" in CONTRACT["routes"]["deal"]["query"]


def _scenarios() -> list[str]:
    return re.findall(r"^  async (\w+)\(browser\)", SCRIPT.read_text(encoding="utf-8"), re.M)



def test_the_scenarios_cover_the_brief() -> None:
    assert set(_scenarios()) >= {
        "four_swipes", "spring_back", "no_request_at_swipe", "slow_network", "vocals_and_genre",
        # U1187: a landing approved from the phone.
        "phone_landing",
        "undo_unsent", "pairing", "layout_narrow", "empty_deck", "source_chooser",
        "refills_ahead", "refuses_other_addresses",
        # U996: the pack offline and the read back.
        "installable", "offline_swipes", "back_online", "lost_reply", "storage_refused",
        "cleared_pack", "two_phones", "rapid_swipes",
        # U1021: Keep and Delete, the quick undo, and pause.
        "keep_delete_words", "quick_undo", "quick_undo_guards", "quick_undo_expires", "quick_undo_next_swipe",
        "pause_holds", "hidden_pauses", "lock_screen_pause",
        # U1022: packing for a flight.
        "flight_pack", "fill_stops", "genres_offline", "source_kept_offline",
        "long_flight_lands", "pack_upgrade",
        # U1009: the Mac's status line.
        "mac_status",
        "mac_blockers",
        # U1020: the top bar below Safari's status area.
        "top_inset",
        # U1043: the top bar above the glow.
        "topbar_above_glow",
        # U1044: the top controls float as glass over a blurred veil.
        "floating_glass",
        # U1048: the Stats sheet.
        "stats_page", "stats_no_estimate", "stats_tally",
        # U1228: every sheet leaves the deck and its clip as they stand.
        "sheets_while_loading", "sheets_away_and_back",
        # U1010: the counts and one Approve.
        "phone_approval",
        # U1027: a switch while a deal is in flight releases what it brought.
        "switch_midfill",
        # U1046: the deck by the day added.
        "deck_order",
        # U1068: New downloads, its count, offline membership and its empty words.
        "new_downloads",
        # U1065: every genre folder by its name, sending its word.
        "genre_folders",
        # U1028: the clip's waveform, its playhead and seeking.
        "waveform_draws", "waveform_seeks", "waveform_playhead", "waveform_offline", "waveform_undecodable",
        # U1023: the energy answer.
        "energy_answer", "energy_hand_answer_shown", "energy_no_split", "energy_offline_undo",
        "energy_pack_before_update", "energy_no_split_shows_no_marks", "energy_undo_a_correction",
        # U1126: Peak after High.
        "energy_peak_answer", "energy_peak_by_hand", "energy_peak_no_split", "energy_peak_undo",
        "answer_words", "answer_words_fit",
        # U1032: the deck shares the height, and the Home Screen frame.
        "spacing", "frame_standalone",
        # U1033: the Mac's notice in plain words.
        "status_notice",
        # U1042: an answer is never lost silently.
        "unsaved_stops", "unsaved_one_store", "idb_missing", "one_store_cleared", "undone_stays_gone", "undo_unsaved_stops", "undo_one_store", "db_cleared_counts_again",
        "prune_waits_for_merge", "db_closed_reopens", "tab_warning",
        "persisted_shown",
        # U1047: as many tracks as the phone can safely keep.
        "fill_5000", "fit_stops_at_margin", "margin_binds_every_size", "fit_refused_keeps", "no_estimate_fit",
        "fill_stop", "pack_upgrade_v2", "take_reads_few", "margin_makes_room", "margin_clips_fail",
        "margin_drained_refills",
        # U1053: Sift approves on its own, and the swipe screen shows only the music.
        "auto_approve", "auto_approve_refused", "auto_approve_never_removes", "auto_approve_offline", "cover_size",
        "auto_approve_closed_midflight", "auto_approve_overlapping_reads",
        # U1235: over the removal limit, an Approve is a person's tap.
        "auto_approve_over_limit",
        # U1058: several phones on one library, two browser contexts against one Mac.
        "several_phones",
        # U1079: the phone cannot reach the Mac.
        "reach_banner", "reach_refused", "reach_nothing_unsent",
        # U1229: a run that waits for the swiping to stop is read when it starts.
        "status_after_wait",
    }



def test_the_quick_undo_shows_inside_the_hold() -> None:
    """U1021: a Delete's quick Undo is gone before its answer may be sent."""
    outbox = (WEB / "outbox.js").read_text(encoding="utf-8")
    hold = int(re.search(r"export const HOLD_MS = (\d+);", outbox).group(1))
    quick = int(re.search(r"export const QUICK_UNDO_MS = (\d+);", outbox).group(1))
    assert quick == 5000
    assert quick < hold


def test_the_phone_says_keep_and_delete_and_stores_the_kinds_as_before() -> None:
    """U1021: the words change on the phone only; the kinds it sends do not."""
    page = (WEB / "index.html").read_text(encoding="utf-8")
    assert '<span class="stamp" data-kind="like">Keep</span>' in page
    assert '<span class="stamp" data-kind="dislike">Delete</span>' in page
    assert 'data-kind="like" aria-label="Keep"' in page
    assert 'data-kind="dislike" aria-label="Delete"' in page
    assert "Dislike" not in page and "Like<" not in page
    outbox = (WEB / "outbox.js").read_text(encoding="utf-8")
    assert 'export const SWIPES = ["like", "dislike", "skip", "favorite"];' in outbox


def test_the_cache_version_moved_for_u1021() -> None:
    """The installed app takes the new files only when the worker's cache name changes."""
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1))
    assert version >= 5


def test_the_glow_is_unfiltered_and_the_cache_moved_for_u1043() -> None:
    """U1043: no blur filter on the glow, the top bar layered, and the installed app updates.

    The behaviour is held by the browser scenario ``topbar_above_glow``.
    """
    css = (WEB / "app.css").read_text(encoding="utf-8")
    glow = css.split("\n#app::before {", 1)[1].split("}", 1)[0]
    assert "filter" not in glow and "radial-gradient(" in glow
    bar = css.split("\n.topbar {", 1)[1].split("}", 1)[0]
    assert "position: relative;" in bar and "z-index: 3;" in bar
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1))
    assert version >= 9


def test_the_top_controls_are_glass_and_the_cache_moved_for_u1044() -> None:
    """U1044: the glass and the veils are declared, the veil is never fixed, and the installed app updates.

    The behaviour is held by the browser scenario ``floating_glass``.
    """
    css = (WEB / "app.css").read_text(encoding="utf-8")
    glass = css.split("\n.source::before, .icon::before, .close::before, .sheet-head h2::before {", 1)[1].split("}", 1)[0]
    assert "backdrop-filter: blur(" in glass and "background: var(--glass);" in glass
    veil = css.split("\n.topbar::before, .sheet::before {", 1)[1].split("}", 1)[0]
    assert "position: absolute;" in veil and "fixed" not in veil and "pointer-events: none;" in veil
    # U1057: solid to the controls' foot, fading only below them.
    assert "#000 calc(100% - var(--veil-fade))" in veil
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', (WEB / "sw.js").read_text(encoding="utf-8")).group(1))
    assert version >= 15
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1))
    assert version >= 10


def test_the_controls_content_carries_no_filter_and_the_cache_moved_for_u1060() -> None:
    """U1060: the glass is a layer behind each control, never on the element drawing it.

    The behaviour is held by the browser scenarios ``topbar_above_glow`` and ``floating_glass``.
    """
    css = (WEB / "app.css").read_text(encoding="utf-8")
    content = css.split("\n.source, .icon, .close, .sheet-head h2 {", 1)[1].split("}", 1)[0]
    for word in ("filter", "mask", "opacity"):
        assert word not in content
    # The element's own fill stays clear, or a button's default fill covers the glass.
    assert re.findall(r"background[\w-]*:[^;]*;", content) == ["background: transparent;"]
    assert "position: relative;" in content and "isolation: isolate;" in content
    layer = css.split("\n.source::before, .icon::before, .close::before, .sheet-head h2::before {", 1)[1].split("}", 1)[0]
    assert "position: absolute;" in layer and "z-index: -1;" in layer and "pointer-events: none;" in layer
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', (WEB / "sw.js").read_text(encoding="utf-8")).group(1))
    assert version >= 19


def test_the_frame_takes_the_screen_only_in_an_iphones_home_screen_app() -> None:
    """U1032: the frame keeps 100dvh unless app.js finds an iPhone's Home Screen app short.

    The behaviour is held by the browser scenario ``frame_standalone``; this holds the
    gate's shape, iOS's own flag and never the display mode, which an installed app
    on any system reports.
    """
    css = (WEB / "app.css").read_text(encoding="utf-8")
    assert "height: var(--frame-height, 100dvh);" in css
    script = (WEB / "app.js").read_text(encoding="utf-8")
    assert "navigator.standalone === true && portrait && inset >= 40" in script
    assert "matchMedia" not in script.split("function fitFrame")[1].split("\n}\n")[0]
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1))
    assert version >= 6


def test_the_notice_says_the_macs_wait_in_plain_words() -> None:
    """U1033: the status and the counts read as a DJ says them, and the cache moved."""
    script = (WEB / "app.js").read_text(encoding="utf-8")
    for old in ("Waiting: the Mac needs a person", "of yours waiting", "To apply:", "(read "):
        assert old not in script
    assert "Object.hasOwn(WAITS, String(reason))" in script
    for new in ("waiting until rekordbox is closed", "waiting for a fresh backup", "waiting on the Mac",
                "waiting for your OK", "Ready to apply: ", "to apply at the next sync", ", as of "):
        assert new in script, new
    page = (WEB / "index.html").read_text(encoding="utf-8")
    assert page.index('id="notice"') < page.index('id="mac-status"') < page.index('id="approve-button"')
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1))
    assert version >= 7


def _pack_constant(name: str) -> str:
    pack = (WEB / "pack.js").read_text(encoding="utf-8")
    return re.search(rf"export const {name} = (.+?);", pack).group(1)


def test_fill_now_deals_no_more_than_the_service_allows() -> None:
    """U1022: Fill now's deal is the contract's largest, never past it."""
    assert int(_pack_constant("FILL_DEAL_SIZE")) == service.DEAL_MAX
    assert int(_pack_constant("DEAL_SIZE")) == service.DEAL_DEFAULT


def test_the_pack_sizes_offered_are_the_ones_the_sheet_shows() -> None:
    """U1022: the History sheet's buttons are exactly the sizes, the default among
    them; U1047: up to 5000, then as many as fit."""
    sizes = [int(n) for n in re.findall(r"\d+", _pack_constant("PACK_SIZES"))]
    assert int(_pack_constant("PACK_SIZE")) in sizes and max(sizes) == 5000
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert re.findall(r'data-size="(\w+)"', html) == [str(n) for n in sizes] + ["fit"]
    assert _pack_constant("FIT") == '"fit"'


def test_the_pack_leaves_the_answers_their_margin() -> None:
    """U1047: the margin is the greater of 500 MB and a tenth of the quota, read
    for every size, and the order index walks only the unanswered rows."""
    assert float(_pack_constant("MARGIN_BYTES")) == 500e6
    assert float(_pack_constant("MARGIN_SHARE")) == 0.1
    pack = (WEB / "pack.js").read_text(encoding="utf-8")
    assert "return this.fits(source, Math.max(0, this.size() - holding), rows, holding);" in pack
    assert "const VERSION = 3;" in pack
    assert 'store.createIndex(ORDER, ["answer", "seq"]);' in pack


def test_choosing_a_source_needs_no_mac_and_lets_nothing_go() -> None:
    """U1045 replaces U1022's guard: one pack serves every source, so a choice is
    made offline without asking the Mac, and the pack reads the tree it kept."""
    app = (WEB / "app.js").read_text(encoding="utf-8")
    choose = app[app.index("function choose(id, name) {"):app.index("function treeItem(")]
    assert "api." not in choose and "reachable" not in choose
    assert "pack.setMembers(keptTree() || []);" in app
    tree = app[app.index("async function loadTree() {"):app.index("function keepTree(")]
    assert tree.index("pack.setMembers(items);") < tree.index("keepTree(items);")


def test_the_waveform_reads_only_the_bytes_the_phone_holds() -> None:
    """U1028: the peaks come from the clip in memory, so the strip draws offline;
    the strip sits outside the card, so a touch on it never starts a swipe."""
    wave = (WEB / "wave.js").read_text(encoding="utf-8")
    assert not re.search(r"\b(fetch\s*\(|XMLHttpRequest|import\s*\()", wave)
    assert "decodeAudioData" in wave
    page = (WEB / "index.html").read_text(encoding="utf-8")
    card = page[page.index('<article id="card" '):page.index("</article>", page.index('<article id="card" '))]
    assert 'id="wave"' in page and 'id="wave"' not in card
    assert "clipBlob: clip," in (WEB / "pack.js").read_text(encoding="utf-8")


def test_the_swipe_screen_holds_no_approval_and_the_cache_moved_for_u1053() -> None:
    """U1053: the approval block lives on the Stats sheet, never the swipe screen, the
    automatic Approve starts off, and the installed app updates.

    The behaviour is held by the browser scenarios ``auto_approve``, ``auto_approve_refused``,
    ``auto_approve_never_removes``, ``auto_approve_offline``, ``auto_approve_closed_midflight``,
    ``auto_approve_overlapping_reads`` and ``cover_size``.
    """
    page = (WEB / "index.html").read_text(encoding="utf-8")
    deck = page.split('<section id="screen-deck"', 1)[1].split("</section>", 1)[0]
    stats = page.split('<section id="screen-stats"', 1)[1].split("</section>", 1)[0]
    for part in ('id="approval"', 'id="approval-counts"', 'id="approve-button"', 'id="auto-approve"', 'id="approval-note"'):
        assert part not in deck and part in stats, part
    css = (WEB / "app.css").read_text(encoding="utf-8")
    assert "\n.notice { display: none; }" in css
    assert "(100cqh - 4px) * 0.8" not in css
    script = (WEB / "app.js").read_text(encoding="utf-8")
    assert "const AUTO_DEFAULT = false;" in script
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1))
    assert version >= 14


def test_stats_reads_the_shares_and_the_cache_moved_for_u1058() -> None:
    """U1058: Stats reads each phone's share, and the worker's cache moved past U1057's."""
    script = (WEB / "app.js").read_text(encoding="utf-8")
    assert "api.shares()" in script and "error.appliedBy" in script
    assert 'id="stats-shares"' in (WEB / "index.html").read_text(encoding="utf-8")
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1))
    assert version >= 16


def test_the_heart_reads_the_deals_favourite_and_the_cache_moved_for_u1063() -> None:
    """U1063: the heart shows held from the deal's ``favorite``, and the installed app updates.

    The behaviour is held by the browser scenarios ``favourite_held``, ``favourite_plain``,
    ``favourite_old_pack``, ``favourite_pressed_offline`` and
    ``favourite_undone_shows_the_usual_heart``.
    """
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert "track.favorite === true" in app and '"Favourite, already a favourite"' in app
    assert ".act.favorite.held" in (WEB / "app.css").read_text(encoding="utf-8")
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1))
    assert version >= 18


def test_no_answer_from_the_mac_shows_the_tailscale_banner_and_the_cache_moved_for_u1079() -> None:
    """U1079: the one fetch point says whether the Mac answered; only no answer at all
    shows the banner, with this phone's answers waiting and the Tailscale step.

    The behaviour is held by the browser scenarios ``reach_banner``, ``reach_refused``
    and ``reach_nothing_unsent``.
    """
    api = (WEB / "api.js").read_text(encoding="utf-8")
    failed = api.index('throw new ApiError(0, "network"')
    assert api.rindex("reached(false);", 0, failed) > api.index("} catch (error) {")
    assert api.index("reached(true);") < api.index("if (response.status === 401)")
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert "api.onReach(" in app and "outbox.pending().length" in app
    assert "Open the Tailscale app on this phone and tap Connect" in app
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert 'id="reach-banner"' in html and html.index('id="reach-banner"') < html.index('id="screen-pair"')
    css = (WEB / "app.css").read_text(encoding="utf-8")
    assert '#app[data-screen="pair"] .reach-banner' in css, "never over pairing"
    assert "REACH_AGAIN_MS" in app and 'addEventListener("visibilitychange"' in app
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    version = int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1))
    assert version >= 21


def test_peak_is_the_fourth_energy_button_and_the_cache_moved_for_u1126() -> None:
    """U1126: the page sends ``peak`` for a fourth button after High, the tally counts it, and
    the shell cache moved so a phone loads the new page. The behaviour is held by the browser
    scenarios ``energy_peak_answer``, ``energy_peak_by_hand``, ``energy_peak_no_split`` and
    ``energy_peak_undo``."""
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert html.index('id="energy-high"') < html.index('id="energy-peak"') < html.index('id="genre-label"')
    assert 'const ENERGY = ["low", "medium", "high", "peak"];' in (WEB / "app.js").read_text(encoding="utf-8")
    assert "peak: 0" in (WEB / "stats.js").read_text(encoding="utf-8")
    assert ".energy { grid-template-columns: 1fr 1fr 1fr 1fr; }" in (WEB / "app.css").read_text(encoding="utf-8")
    assert "peak" in CONTRACT["routes"]["answers"]["request"]["answers"][0]["value"]
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    assert int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1)) >= 22


def test_a_tap_says_it_is_one_and_the_cache_moved_for_u1235() -> None:
    """U1235: an Approve says it was tapped only when it was, and the worker's cache moved so an
    installed app learns to say it.

    The behaviour is held by the browser scenarios ``auto_approve_over_limit``, ``auto_approve``
    and ``phone_approval``.
    """
    script = (WEB / "app.js").read_text(encoding="utf-8")
    assert "{ byHand: !automatic }" in script and script.count("api.approve(") == 1
    assert "body: byHand ? { digest, by_hand: true } : { digest }" in (WEB / "api.js").read_text(encoding="utf-8")
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    assert int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1)) >= 25


def test_every_sheet_is_in_the_one_list_the_deck_reads_and_the_cache_moved_for_u1228() -> None:
    """U1228: a sheet the page has is in ``SHEETS``, is drawn over the deck by the
    stylesheet, and no other array in the script, nor a chain of comparisons, names one.

    The behaviour is held by the browser scenarios ``sheets_while_loading`` and
    ``sheets_away_and_back``.
    """
    page = (WEB / "index.html").read_text(encoding="utf-8")
    sheets = set(re.findall(r'<section id="screen-(\w+)" class="screen sheet"', page))
    assert sheets == set(re.findall(r'<section id="screen-(\w+)" class="[^"]*\bsheet\b', page))
    assert "stats" in sheets
    script = (WEB / "app.js").read_text(encoding="utf-8")
    listed = re.search(r"const SHEETS = new Set\(\[([^\]]*)\]\);", script).group(1)
    assert set(re.findall(r'"(\w+)"', listed)) == sheets
    css = (WEB / "app.css").read_text(encoding="utf-8")
    for sheet in sheets:
        assert f'#app[data-screen="{sheet}"] #screen-deck' in css, sheet
        assert f'#app[data-screen="{sheet}"] #screen-{sheet}' in css, sheet
    assert 'dataset.screen !== "' not in script, "a chain of comparisons naming the screens by hand"
    named = [found for found in re.findall(r"\[([^\[\]]*)\]", script) if sheets & set(re.findall(r'"(\w+)"', found))]
    assert named == [listed], "a second array naming the sheets by hand"
    assert script.count("deckShown()") == 3, "defined once, read by the drawing and by the clip"
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    assert int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1)) >= 23


def test_the_read_at_a_runs_start_sends_no_approve_and_the_cache_moved_for_u1229() -> None:
    """U1229: while a run waits for the swiping to stop the page reads the status once,
    when it starts, and never lets that read send an automatic Approve.

    The behaviour is held by the browser scenario ``status_after_wait``.
    """
    script = (WEB / "app.js").read_text(encoding="utf-8")
    assert "setTimeout(() => refreshStatus({ auto: false }), (startsIn + 1) * 1000)" in script
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    assert int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1)) >= 24


def test_no_word_on_the_page_says_model_and_the_cache_moved_for_u1247() -> None:
    """U1247: the buttons read "now", "by hand" or "you", and the one string in the scripts
    that says model is the class name, which an old stylesheet on the phone still draws.

    The behaviour is held by the browser scenarios ``answer_words`` and ``answer_words_fit``.
    """
    page = (WEB / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"(?i)\bmodel", page)
    said = []
    for path in sorted(WEB.glob("*.js")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.lstrip().startswith(("//", "*", "/*")) and re.search(r"(?i)\bmodel", line):
                said.append((path.name, line.strip()))
    assert said == [("app.js", 'button.classList.toggle("model", filed === value);')]
    assert ".big.model { border-style: dashed;" in (WEB / "app.css").read_text(encoding="utf-8")
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    assert int(re.search(r'const CACHE = "sift-shell-(\d+)";', worker).group(1)) >= 27
