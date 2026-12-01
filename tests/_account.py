"""Hold a test run by root to the file permissions an ordinary account meets (U1006).

On a Mac the suite runs as Phillip, whom a ``0o000`` file, a ``0o555``
directory or a ``0o444`` file refuses. A cloud container runs it as root, and
root's two capabilities that override file permissions, ``CAP_DAC_OVERRIDE``
and ``CAP_DAC_READ_SEARCH``, make every such seal open, so each test that
proves what the code does with a refusal fails there for the machine's reason.

``ordinary_account`` takes those two capabilities out of the calling thread's
effective set, keeping them permitted, and puts them back afterwards. The
kernel then enforces the mode bits for real: nothing is faked and no call is
intercepted. Root still owns every file the test made, so the owner bits
decide, which is what the Mac's account meets on its own files. It is a no op
anywhere but Linux under root.

What it cannot reach: a thread that already existed keeps its capabilities,
and a child process root launches regains them at ``execve``.
"""

from __future__ import annotations

import contextlib
import ctypes
import ctypes.util
import os
import sys
from typing import Iterator

#: ``_LINUX_CAPABILITY_VERSION_3``, which carries two 32 bit words of each set.
_VERSION_3 = 0x20080522
#: The two capabilities by which root ignores a file's mode bits.
CAP_DAC_OVERRIDE = 1
CAP_DAC_READ_SEARCH = 2
_OVERRIDES = (1 << CAP_DAC_OVERRIDE) | (1 << CAP_DAC_READ_SEARCH)


class _Header(ctypes.Structure):
    _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]


class _Data(ctypes.Structure):
    _fields_ = [
        ("effective", ctypes.c_uint32),
        ("permitted", ctypes.c_uint32),
        ("inheritable", ctypes.c_uint32),
    ]


def applies() -> bool:
    """True where root's overrides open what an ordinary account is refused."""
    return sys.platform.startswith("linux") and os.geteuid() == 0


def _libc():
    return ctypes.CDLL(ctypes.util.find_library("c") or "libc.so.6", use_errno=True)


def _call(name: str, header: _Header, data) -> None:
    if getattr(_libc(), name)(ctypes.byref(header), data) != 0:
        errno = ctypes.get_errno()
        raise OSError(errno, f"{name} failed: {os.strerror(errno)}")


def effective() -> int:
    """The calling thread's first word of effective capabilities."""
    data = (_Data * 2)()
    _call("capget", _Header(_VERSION_3, 0), data)
    return data[0].effective


@contextlib.contextmanager
def ordinary_account() -> Iterator[None]:
    """Within the block, the calling thread meets file permissions as their owner would."""
    if not applies():
        yield
        return
    header = _Header(_VERSION_3, 0)
    data = (_Data * 2)()
    _call("capget", header, data)
    kept = data[0].effective
    data[0].effective = kept & ~_OVERRIDES
    _call("capset", header, data)
    try:
        yield
    finally:
        restore = (_Data * 2)()
        _call("capget", header, restore)
        restore[0].effective = kept
        _call("capset", header, restore)
