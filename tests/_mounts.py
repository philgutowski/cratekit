"""Stand directories in as mount points, so a test can hold two volumes on one disk.

Only ``preflight.containing_mount``'s climb is replaced; the identity
comparison, state machine and refusals are the real ones. ``platform_adapter``
and ``recorded_volume`` (U980) give a fixture the recorded volume on every
platform, so a test's own process does not lean on Linux having no identity
adapter; a child process it launches is not reached.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Mapping

import pytest

from cratekit.core import preflight

Identity = str | None | Callable[[], str | None]


def stand_in(
    monkeypatch,
    mounted: Mapping[Path, Identity],
    *,
    otherwise: str | None,
    enumerated: tuple[Path, ...] | None = None,
    slots_under: Path | None = None,
) -> None:
    """Treat each key of ``mounted`` as a mount point holding the volume it names.

    ``otherwise`` is the identity of every other path, the library root's disk.
    An identity may be a callable, asked on every read, to swap the disk between
    assertions. ``enumerated`` is what the mount table lists, by default the
    stand-ins. ``slots_under`` declares this pretend platform's ``/Volumes``: a
    directory there that is no stand-in is an empty mount slot, which
    ``preflight.identity_source`` refuses to read through, as on a real machine.
    """
    # The REAL climb, captured once: a test that ejects a volume calls this again,
    # and the module attribute would then be the first stand-in.
    real_climb = getattr(preflight.containing_mount, "real_climb", preflight.containing_mount)
    held = {Path(mount).resolve(): identity for mount, identity in mounted.items()}

    def containing_mount(path: Path) -> Path:
        deepest = preflight.deepest_existing(Path(path))
        # Deepest first, because a volume mounted inside another is the one a
        # path under it is on, and the real climb stops at the first mount too.
        for mount in sorted(held, key=lambda mount: len(mount.parts), reverse=True):
            if deepest == mount or mount in deepest.parents:
                return mount
        return real_climb(Path(path))

    def identity_of(path: Path) -> str | None:
        key = Path(path).resolve()
        if key not in held:
            return otherwise
        identity = held[key]
        return identity() if callable(identity) else identity

    real_is_mount = getattr(preflight.is_mount_point, "real_is_mount", preflight.is_mount_point)

    def is_mount_point(path: Path) -> bool:
        return Path(path).resolve() in held or real_is_mount(Path(path))

    is_mount_point.real_is_mount = real_is_mount  # type: ignore[attr-defined]
    declared = () if slots_under is None else ((Path(slots_under).resolve(), 1),)
    containing_mount.real_climb = real_climb  # type: ignore[attr-defined]
    monkeypatch.setattr(preflight, "is_mount_point", is_mount_point)
    monkeypatch.setattr(preflight, "volume_mount_locations", lambda: declared)
    listed = tuple(held) if enumerated is None else tuple(enumerated)
    monkeypatch.setattr(preflight, "containing_mount", containing_mount)
    monkeypatch.setattr(preflight, "default_identity_provider", lambda: identity_of)
    monkeypatch.setattr(preflight, "local_mount_points", lambda: listed)


#: A volume identity shaped like the macOS adapter's answer, a UUID, belonging to
#: no disk and never the synthetic one a fixture records. The platform shape a
#: Mac gives a temp folder, so a test run on Linux sees what the Mac sees.
FOREIGN_PLATFORM_VOLUME = "4C1D7A52-0B9E-4F3A-9C61-2E8D5B7F0A13"

#: The two platform shapes a reader of the library volume meets: an adapter that
#: answers the temp folder's own volume (macOS), and none at all (Linux).
PLATFORM_SHAPES = (
    pytest.param(FOREIGN_PLATFORM_VOLUME, id="an-adapter"),
    pytest.param(None, id="no-adapter"),
)


def platform_adapter(monkeypatch, identity: str | None) -> None:
    """Make the platform's own identity adapter answer ``identity`` for every path.

    ``FOREIGN_PLATFORM_VOLUME`` is the Mac's shape, None is Linux's, so a test
    that leans on one platform's answer fails on the other where it runs.
    """
    monkeypatch.setattr(preflight, "default_identity_provider", lambda: lambda _path: identity)


def platform_shape(request, monkeypatch) -> str | None:
    """A file's autouse ``platform`` fixture: the Mac's shape unless parametrized.

    A test names both shapes with ``@pytest.mark.parametrize("platform",
    PLATFORM_SHAPES, indirect=True)``.
    """
    identity = getattr(request, "param", FOREIGN_PLATFORM_VOLUME)
    platform_adapter(monkeypatch, identity)
    return identity


def recorded_volume(monkeypatch, root: Path, identity: str) -> None:
    """Stand ``root`` in as the mount holding the recorded volume ``identity``.

    Every other path answers what the platform's adapter answers for the volume
    the temp folder is on, asked once here, so a reader that resolves the mount
    with no injected provider reads the recorded volume on every platform. The
    volume answers only while ``root`` exists: a test that renames the root away
    has ejected it, and the reader meets an absent volume, never this one.
    """
    root = Path(root)
    otherwise = preflight.default_identity_provider()(preflight.containing_mount(root.parent))
    stand_in(
        monkeypatch, {root: lambda: identity if root.is_dir() else None}, otherwise=otherwise
    )
