"""The session hook's rclone step (U1176), driven with a stand in `apt-get` and `dpkg`.

The hook runs in a copy of itself inside a temporary checkout whose `.venv/bin/python`
is a stand in that answers every import, so no test builds a venv. PATH holds the stand
ins, `timeout` and the system's base directories, and no rclone.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOK = REPO_ROOT / "scripts" / "cloud_session.sh"
STEP_BOUND = 2

# Logs each call, then acts by STUB_APT: `ok`, `fail` (update fails), `nodeb`, or `hang`.
APT_GET = """#!/bin/sh
printf '%s\\n' "$*" >> "$STUB_LOG"
case "$STUB_APT" in hang) sleep 60; exit 0 ;; esac
case "$1" in
    update)
        [ "$STUB_APT" = fail ] && exit 100
        : > "$STUB_LISTS/stand-in_Packages"; exit 0 ;;
    download)
        [ "$STUB_APT" = nodeb ] && exit 0
        : > rclone_1.60.1+dfsg-3_amd64.deb; exit 0 ;;
esac
exit 1
"""

# `dpkg -x DEB DIR` leaves the executable a package would hold, answering `version`.
DPKG = """#!/bin/sh
printf 'dpkg %s\\n' "$*" >> "$STUB_LOG"
[ "$1" = -x ] || exit 2
mkdir -p "$3/usr/bin"
printf '#!/bin/sh\\necho "rclone v1.60.1-DEV"\\n' > "$3/usr/bin/rclone"
chmod +x "$3/usr/bin/rclone"
"""

# A `timeout` for a machine with none (macOS has no coreutils by default): run, kill late.
PY_TIMEOUT = f"""#!{sys.executable}
import subprocess, sys
args = sys.argv[1:]
while args[0].startswith("-"):
    args = args[2:] if args[0] == "-k" else args[1:]
try:
    sys.exit(subprocess.run(args[1:], timeout=float(args[0])).returncode)
except subprocess.TimeoutExpired:
    sys.exit(124)
"""


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.fixture
def checkout(tmp_path):
    """A checkout holding the hook and a stand in venv, the stand ins and a lists folder."""
    root = tmp_path / "checkout"
    (root / "scripts").mkdir(parents=True)
    shutil.copy2(HOOK, root / "scripts" / "cloud_session.sh")
    _write(root / ".venv" / "bin" / "python", "#!/bin/sh\nexit 0\n")
    stubs = tmp_path / "stubs"
    _write(stubs / "apt-get", APT_GET)
    _write(stubs / "dpkg", DPKG)
    if shutil.which("timeout") is None:
        _write(stubs / "timeout", PY_TIMEOUT)
    lists = tmp_path / "lists"
    lists.mkdir()
    return root, stubs, lists, tmp_path


def _path(stubs: Path) -> str:
    parts = [str(stubs)]
    real = shutil.which("timeout")
    if real:
        parts.append(str(Path(real).parent))
    return os.pathsep.join([*parts, "/usr/bin", "/bin"])


def _hook(checkout, *, apt="ok", remote=True, env_file=True):
    root, stubs, lists, tmp = checkout
    log = tmp / "calls.log"
    env_path = tmp / "claude-env"
    env = {
        "PATH": _path(stubs),
        "HOME": str(tmp),
        "CLAUDE_PROJECT_DIR": str(root),
        "CRATEKIT_APT_LISTS": str(lists),
        "CRATEKIT_FETCH_TIMEOUT": str(STEP_BOUND),
        "STUB_APT": apt,
        "STUB_LOG": str(log),
        "STUB_LISTS": str(lists),
    }
    if remote:
        env["CLAUDE_CODE_REMOTE"] = "true"
    if env_file:
        env_path.write_text("", encoding="utf-8")
        env["CLAUDE_ENV_FILE"] = str(env_path)
    started = time.monotonic()
    done = subprocess.run(
        ["/bin/sh", str(root / "scripts" / "cloud_session.sh")],
        env=env, capture_output=True, text=True, timeout=60, check=False,
    )
    elapsed = time.monotonic() - started
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    written = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    return done, calls, written, elapsed


def _path_line(root: Path) -> str:
    return f'export PATH="{root.resolve()}/.cloud-rclone/usr/bin:$PATH"\n'


def test_empty_lists_are_refreshed_and_rclone_is_fetched_extracted_and_put_on_path(checkout):
    root = checkout[0]
    done, calls, written, _ = _hook(checkout)
    assert done.returncode == 0
    assert calls[0] == "update -qq"
    assert calls[1] == "download -qq rclone"
    assert calls[2].startswith("dpkg -x .cloud-rclone/deb/rclone_1.60.1+dfsg-3_amd64.deb")
    assert (root / ".cloud-rclone" / "usr" / "bin" / "rclone").is_file()
    assert written == _path_line(root)
    assert "rclone: rclone v1.60.1-DEV put first on PATH from .cloud-rclone/usr/bin." in done.stdout


def test_lists_already_present_are_not_refreshed(checkout):
    (checkout[2] / "archive_noble_main_binary-amd64_Packages").write_text("", encoding="utf-8")
    done, calls, written, _ = _hook(checkout)
    assert [c.split()[0] for c in calls] == ["download", "dpkg"]
    assert written == _path_line(checkout[0])


def test_a_checkout_holding_the_extracted_rclone_reuses_it_and_writes_the_same_line(checkout):
    first, calls, written, _ = _hook(checkout)
    again, calls_again, written_again, _ = _hook(checkout)
    assert again.returncode == 0
    assert calls_again == calls, "nothing was fetched the second time"
    assert written_again == written == _path_line(checkout[0])
    assert "rclone: rclone v1.60.1-DEV put first on PATH" in again.stdout


@pytest.mark.parametrize(
    ("apt", "why"),
    [("fail", "refreshing the package lists failed"),
     ("nodeb", "apt-get download left no rclone package"),
     ("hang", f"took over {STEP_BOUND}s")],
)
def test_a_fetch_that_fails_or_hangs_ends_zero_inside_its_bound_writing_nothing(
        checkout, apt, why):
    done, _, written, elapsed = _hook(checkout, apt=apt)
    assert done.returncode == 0
    assert written == ""
    assert "rclone could not be fetched: " in done.stdout and why in done.stdout
    assert elapsed < STEP_BOUND + 20
    assert "Cratekit cloud session: .venv is built" in done.stdout, "the session goes on"


def test_no_env_file_says_so_and_never_fails(checkout):
    done, calls, _, _ = _hook(checkout, env_file=False)
    assert done.returncode == 0
    assert "rclone could not be fetched: the hook was given no CLAUDE_ENV_FILE" in done.stdout


def test_outside_a_cloud_container_the_rclone_step_never_runs(checkout):
    done, calls, written, _ = _hook(checkout, remote=False)
    assert done.returncode == 0
    assert calls == []
    assert written == ""
    assert not (checkout[0] / ".cloud-rclone").exists()
    assert "rclone" not in done.stdout


def test_a_download_that_hangs_once_the_lists_are_there_ends_inside_its_bound(checkout):
    (checkout[2] / "archive_noble_main_binary-amd64_Packages").write_text("", encoding="utf-8")
    done, calls, written, elapsed = _hook(checkout, apt="hang")
    assert done.returncode == 0
    assert calls == ["download -qq rclone"]
    assert written == ""
    assert "apt-get download rclone failed or took over" in done.stdout
    assert elapsed < STEP_BOUND + 20


def test_a_cached_rclone_that_cannot_say_its_version_is_fetched_once_more(checkout):
    root = checkout[0]
    _hook(checkout)
    broken = root / ".cloud-rclone" / "usr" / "bin" / "rclone"
    broken.write_text("#!/bin/sh\nexit 139\n", encoding="utf-8")
    done, calls, written, _ = _hook(checkout)
    assert done.returncode == 0
    assert [c.split()[0] for c in calls].count("download") == 2
    assert written == _path_line(root)
    assert "rclone: rclone v1.60.1-DEV put first on PATH" in done.stdout
