"""U995: the swipe app's phone screen, its route contract and its browser tests.

The static half holds what the screen may load and what it calls: nothing from
any host but the Mac, the client's paths exactly the contract's, the answers it
sends exactly the batch ``answers.parse_batch`` reads, and every file shipped as
package data. The browser half runs each scenario of ``tests/browser/swipe_app.cjs``
in Chromium against a fake of the contract; it needs Node with Playwright and a
browser it can launch, and is skipped, with the reason, where those are absent.
"""

from __future__ import annotations

import fnmatch
import functools
import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

from cratekit.swipe import answers

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "src" / "cratekit" / "swipe" / "web"
SCRIPT = ROOT / "tests" / "browser" / "swipe_app.cjs"
CONTRACT = json.loads((WEB / "contract.json").read_text(encoding="utf-8"))


def _web_files() -> list[Path]:
    return sorted(p for p in WEB.iterdir() if p.is_file())


def test_no_web_file_names_another_host() -> None:
    """No CDN, no outside font, no analytics: no address with a host at all."""
    for path in _web_files():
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
                 ("vocals", "yes"), ("vocals", "no"), ("genre", "verified"), ("genre", "Techno")])]
    assert all(set(one) <= fields for one in batch)
    read = answers.parse_batch(json.dumps({"version": CONTRACT["version"], "answers": batch}),
                               lambda genre: genre == "Techno")
    assert [str(a.kind) for a in read] == [one["kind"] for one in batch]


def test_the_deal_item_is_the_deal_verbs_item_plus_its_addresses() -> None:
    item = set(CONTRACT["routes"]["deal"]["reply"]["tracks"][0])
    verb = (ROOT / "src" / "cratekit" / "swipe" / "deal_cli.py").read_text(encoding="utf-8")
    facts = set(re.findall(r'"(\w+)": str\(getattr\(row', verb))
    extra = set(re.findall(r'^\s+"(\w+)": (?:_model_vocals|hand\.|content_id in)', verb, re.M))
    assert facts and extra
    assert item == {"content_id"} | facts | extra | {"clip", "cover"}


def test_every_web_file_ships_as_package_data() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = data["tool"]["setuptools"]["package-data"]["cratekit.swipe"]
    for path in _web_files():
        relative = f"web/{path.name}"
        assert any(fnmatch.fnmatch(relative, pattern) for pattern in patterns), relative


def _scenarios() -> list[str]:
    return re.findall(r"^  async (\w+)\(browser\)", SCRIPT.read_text(encoding="utf-8"), re.M)


@functools.lru_cache(maxsize=1)
def _browser_missing() -> str:
    """Why the browser scenarios cannot run here, or empty when they can."""
    node = shutil.which("node")
    if node is None:
        return "no node on PATH"
    try:
        probe = subprocess.run([node, str(SCRIPT), "--probe"], capture_output=True, text=True,
                               timeout=120, cwd=SCRIPT.parent)
    except subprocess.TimeoutExpired:
        return "the browser probe did not finish"
    if probe.returncode != 0:
        return "node has no Playwright with a browser it can launch: " + (probe.stderr.strip().splitlines() or [""])[-1]
    return ""


def test_the_scenarios_cover_the_brief() -> None:
    assert set(_scenarios()) >= {
        "four_swipes", "spring_back", "no_request_at_swipe", "slow_network", "vocals_and_genre",
        "undo_unsent", "pairing", "layout_narrow", "empty_deck", "source_chooser",
    }


@pytest.mark.parametrize("scenario", _scenarios())
def test_browser_scenario(scenario: str) -> None:
    missing = _browser_missing()
    if missing:
        pytest.skip(missing)
    run = subprocess.run(["node", str(SCRIPT), scenario], capture_output=True, text=True,
                         timeout=180, cwd=SCRIPT.parent)
    assert run.returncode == 0, run.stdout + run.stderr
