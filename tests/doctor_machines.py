"""The two synthetic machines a doctor drive is measured against.

Shared by ``tests/test_doctor.py``, which breaks one seam at a time, and
``tests/test_cli_contract.py``, which asserts every declared precondition can
answer AND refuse, the assertion that keeps conformance 8 from being a
tautology. The green baseline answers every seam, so a test names only the
seam it breaks and never depends on the real machine; the hostile one breaks
everything, which a stub doctor emitting empty findings cannot survive.

The class is captured at IMPORT, so a test replacing ``doctor.Probes`` does
not replace what these build machines with.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from cratekit.acquire.export_rates import StoredRates
from cratekit.cli.doctor import InstallOrigin as _InstallOrigin
from cratekit.cli.doctor import Probes as _Probes
from cratekit.core.cause import refuse
from cratekit.deletion.trash import TrashLayout, TrashStatus
from cratekit.write.metadata_cli import ResolutionTotals
from cratekit.write.numbers import Item, NumbersPlan

#: A synthetic volume identity. Shaped like a real one and belonging to nobody,
#: because R1 forbids a shipped artifact from carrying a real library string.
VOLUME = "F1E2-D3C4"

#: The application version both machines agree is installed, so a pin recorded in
#: a fixture matches on the green machine and the drift is deliberate elsewhere.
INSTALLED_APP_VERSION = "7.0.1"


def _layout(path: Path) -> TrashLayout:
    """The Trash layout derived from the path the check was handed."""
    root = Path(path) / ".Trashes"
    return TrashLayout(root=root, files=root / "501")


def _usable_trash(path: Path) -> TrashStatus:
    return TrashStatus(_layout(path), True)


def _absent_trash(path: Path) -> TrashStatus:
    """Nobody has ever deleted from it: not a fault but the common case, since the Trash
    is created on first use and doctor asks with ``create=False``."""
    layout = _layout(path)
    return TrashStatus(layout, False, f"{layout.files} is not a directory", absent=True)


def _no_trash(path: Path) -> TrashStatus:
    """UNWRITABLE, the one shape no create can fix."""
    layout = _layout(path)
    return TrashStatus(layout, False, f"{layout.files} is not writable by this account")


#: The ranges and versions a green machine carries (U1174), the bounds as pyproject declares them.
PROVEN_RANGES = {"sqlalchemy": "<2.2,>=2.1.10", "rapidfuzz": "<5,>=4.0.1"}
PROVEN_VERSIONS = {"SQLAlchemy": "2.1.10", "rapidfuzz": "4.0.1"}


def green(**overrides) -> _Probes:
    """A machine on which every check passes, minus whatever a caller breaks."""
    defaults = dict(
        now=datetime(2026, 8, 2, tzinfo=timezone.utc),
        python_version=(3, 12, 4),
        requires_python=">=3.12,<3.14",
        find_binary=lambda name: f"/opt/probe/bin/{name}",
        binary_override_problem=lambda _name: None,
        identity_provider=lambda _path: VOLUME,
        mount_enumerator=lambda: (),
        process_lister=lambda: (),
        keychain_available=lambda: True,
        credential_recorded=lambda _name: True,
        environment_credential=lambda _name: None,
        installed_app_version=lambda _cfg: INSTALLED_APP_VERSION,
        binding_pin_problem=lambda _cfg: None,
        dependency_ranges=lambda: dict(PROVEN_RANGES),
        installed_version=PROVEN_VERSIONS.get,
        rclone_remotes=lambda _rclone: {},
        checkout_root=lambda: None,
        trash_probe=_usable_trash,
        # A collection whose every row resolves, described rather than built.
        path_survey=lambda _cfg: ResolutionTotals(active=10, unresolved=0, unmapped=0),
        # U958. Every playlist of the product's numbered 1 to N, described rather than built.
        numbers_survey=lambda _cfg, _declared: NumbersPlan(items=(), scanned=12),
        # U1077. Every lossless row stored at a rate rekordbox exports.
        rate_survey=lambda _cfg: StoredRates(held=(), scanned=10, unread=0),
        # U1075. Every keep folder found once at the root.
        keep_survey=lambda _cfg: (),
        # A release install that is current, so no green run reaches the
        # network and none depends on how the suite's own copy was installed.
        install_origin=lambda: _InstallOrigin(
            kind="vcs", version="0.1.0", url="https://github.com/philgutowski/cratekit"
        ),
        release_tags=lambda _url: ("v0.1.0",),
        # U185. No DEADCA7 on the green machine, so no run reads this account's
        # own support folder, nor (U224) its Applications or state folders.
        deadca7_home=lambda: None,
        deadca7_installed=lambda: (),
        # U181. A copy whose vocal model can score, so no green run imports torch.
        vocal_requirement=lambda: None,
    )
    defaults.update(overrides)
    return _Probes(**defaults)


def hostile(**overrides) -> _Probes:
    """A machine on which every precondition a verb can declare is broken.

    One machine, so a do-nothing doctor answers it exactly as the green one. The
    identity is a DIFFERENT one rather than absent, so the mount resolves to a
    foreign volume, a refusal, not a platform note.
    """
    defaults = dict(
        python_version=(3, 11, 0),
        find_binary=lambda _name: None,
        binary_override_problem=lambda _name: None,
        identity_provider=lambda _path: "0000-0000",
        mount_enumerator=lambda: (),
        process_lister=lambda: ("rekordbox",),
        keychain_available=lambda: False,
        credential_recorded=lambda _name: False,
        environment_credential=lambda _name: None,
        installed_app_version=lambda _cfg: INSTALLED_APP_VERSION,
        binding_pin_problem=lambda _cfg: "the recorded pyrekordbox pin is not satisfied",
        rclone_remotes=lambda _rclone: None,
        checkout_root=lambda: None,
        trash_probe=_no_trash,
        # The library R-372 was found on: every row under a drive name no rule maps.
        path_survey=lambda _cfg: ResolutionTotals(
            active=10, unresolved=10, unmapped=10, prefixes={"/renamed/DRIVE": 10}
        ),
        # U958. Sitting 107's playlist: 556 live rows numbered 1 to 557, 548 missing.
        numbers_survey=lambda _cfg, _declared: NumbersPlan(
            items=(
                Item(
                    playlist_id="1", path="BY GENRE + ENERGY / Tech House / High", rows=556,
                    lowest=1, highest=557, marked=1, moves=(("m", 557, 556),),
                ),
            ),
            scanned=12,
        ),
        # U1077. One of the eleven rows of 2026-12-07: a 192 kHz FLAC no USB export carries.
        rate_survey=lambda _cfg: StoredRates(
            held=(("Probe Title", "Music/Probe Title.flac", 192000),),
            scanned=10, unread=0,
        ),
        # U1075. A keep folder rekordbox holds with a case slip, 'wip ', which still refuses.
        keep_survey=lambda _cfg: (
            refuse(
                "keep-folder-unresolved",
                "the keep folder 'WIP' is not (the closest is 'wip ') at the root of the playlist tree",
                steps=("make or rename one folder 'WIP' at the root in rekordbox",),
            ).cause,
        ),
        # U181. The copy sitting 51 landed from: no vocals extra.
        vocal_requirement=lambda: ("extra", "the 'vocals' extra is not installed here"),
    )
    defaults.update(overrides)
    return green(**defaults)
