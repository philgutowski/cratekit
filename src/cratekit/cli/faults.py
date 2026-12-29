"""An exception nothing expected, as a cause, and its traceback in a private file (U1226).

A fault that shows only at night has to be found the next morning. Its cause
carries one sentence, which says what was raised and never where, so the
traceback is kept beside the run in a file only this account reads, and the
cause names the file.

ONE CONVERTER. The dispatcher and the sync pass both turn an exception into its
cause through :func:`cause_of`, so there is one classification and one writer.

NO CREDENTIAL REACHES THE FILE. A traceback carries more than the addresses
``cause.without_credentials`` reads: a header, a named value, a login in an
address, a key in a path. :func:`cut` takes each out of every message, the
chained exceptions' and their notes' among them. The frames are this build's own
file names and source lines, and no local variable is ever read.

NEVER IN THE WAY. A file that cannot be written costs the file: the fault is
still the cause, which then says why there is no file.

Layer: cli.
"""

from __future__ import annotations

import re
import string
import traceback
from collections.abc import Iterator
from pathlib import Path

from cratekit.cli import render
from cratekit.core import config
from cratekit.core.cause import (
    Cause,
    Remediation,
    access_refusal,
    classified,
    no_answer,
    no_answer_cause,
    without_credentials,
)
from cratekit.core.exit_codes import Remedy

#: The declared state entry the files are kept in, and how many are.
STATE_KEY = "faults"
KEPT = 30
SUFFIX = ".txt"

#: The cause's detail naming the file, and the one saying why there is none.
FILE_KEY = "fault_file"
UNWRITTEN_KEY = "fault_unwritten"

CUT = "[cut]"

#: The most characters one file holds, the end kept, where the last fault is.
MAX_CHARS = 400_000

#: The most of one exception's own words, which may quote a whole answer.
MAX_MESSAGE = 20_000

#: A login spelled in an address, before its host.
_LOGIN = re.compile(r"(?<=://)[^/\s@\"']+@")

#: A header whose whole value stands for an account, to the end of its line and
#: of any line folded under it.
_HEADER = re.compile(
    r"(\b(?:set-)?cookie\b|\b(?:proxy-)?authorization\b)([\"']?\s*[:=]\s*).*(?:\r?\n[ \t]+.*)*",
    re.IGNORECASE,
)

#: The word a header's credential follows, wherever it is quoted.
_BEARER = re.compile(r"\b(bearer|basic)\s+[^\s\"',;)}\]]+", re.IGNORECASE)

#: A name that stands for an account or signs a request.
_NAME = (
    r"(?:(?<![\w.-])[\w.-]*"
    r"(?:session|token|secret|passw|passphrase|pwd|signature|credential|cookie|(?:api|access|private|client)[_-]?key"
    r"|(?:device|user|auth|authorization)_?code)"
    r"[\w.-]*"
    r"|(?<![\w.-])(?:\w*sig|sid|jwt|auth|identity))"
)

#: A value given to such a name, by a sign or as a pair's second half, a list of
#: ordinary words being told from a pair by the value holding no digit: quoted,
#: its closing quote there or cut off, in quotes escaped once more, or bare.
_NAMED = re.compile(
    rf"({_NAME})"
    r"(\\*[\"']?\s*(?:=|:|%3D|%3A)\s*|\\*[\"']\s*,\s*(?:[\"']value[\"']\s*:\s*|(?=[\"'][^\"']*\d)))"
    r"(?!\[cut\])"
    r"(?:\\+[\"'][^\"'\\]*(?:\\+[\"'])?"
    r"|b?\"(?:[^\"\\\n]|\\.)*(?:\"|\\?$)|b?'(?:[^'\\\n]|\\.)*(?:'|\\?$)|[^\s\"',;&)}\]]+)",
    re.IGNORECASE | re.MULTILINE,
)

#: Such a name's own printed form, ``Session(id='...')``.
_HOLDER = re.compile(r"(\b\w*(?:session|token|credential|secret)\w*\()(?=[^)]*=)[^)]+", re.IGNORECASE)

#: A long word of letters and digits, the shape of a key whatever its name.
_OPAQUE = re.compile(r"(?<![\w-])(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[\w-]{24,}")

#: An address, whose path may hold such a word, and the word alone in a
#: sentence, never part of a path or of a name a person reads.
_ADDRESS = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s\"']+", re.IGNORECASE)
_ALONE = re.compile(r"(?<![\w/.-])(?=[A-Za-z]*\d)(?=\d*[A-Za-z])[A-Za-z0-9]{24,}(?![\w/-])")


def cut(text: str, *, opaque: bool = True) -> str:
    """``text`` with no credential left in it, as far as one can be told by its shape.

    ``opaque`` takes every long word of letters and digits too, which a file's
    own name may be, so a sentence a person reads loses only one in an address
    or standing alone.
    """
    text = without_credentials(text, every_query=True)
    text = _LOGIN.sub("", text)
    text = _HEADER.sub(rf"\1\2{CUT}", text)
    text = _BEARER.sub(rf"\1 {CUT}", text)
    text = _NAMED.sub(rf"\1\2{CUT}", text)
    text = _HOLDER.sub(rf"\1{CUT}", text)
    if opaque:
        return _OPAQUE.sub(CUT, text)
    text = _ADDRESS.sub(lambda found: _OPAQUE.sub(CUT, found.group()), text)
    return _ALONE.sub(CUT, text)


def _bounded(message: str) -> str:
    """One exception's words, held to :data:`MAX_MESSAGE` before they are searched.

    Never ended inside a word, since half a key has no longer a key's shape.
    """
    if len(message) <= MAX_MESSAGE:
        return message
    kept = message[:MAX_MESSAGE].rstrip(string.ascii_letters + string.digits + "-_.~+/=%")
    return f"{kept} [{len(message) - len(kept)} more characters]\n"


def _words(exc: BaseException) -> str:
    """``exc`` as one line, credentials cut, an exception that cannot say itself included."""
    try:
        said = str(exc)
    except Exception:  # noqa: BLE001 - its own words are what failed, and it is still the fault
        said = "its own words could not be read"
    return cut(_bounded(f"{type(exc).__name__}: {said}"), opaque=False)


def _said(exc: BaseException, seen: set[int]) -> Iterator[str]:
    """The traceback as Python prints it, first cause first, every message cut."""
    seen.add(id(exc))
    before = exc.__cause__
    joint = "The above exception was the direct cause of the following exception:"
    if before is None and not exc.__suppress_context__:
        before = exc.__context__
        joint = "During handling of the above exception, another exception occurred:"
    if before is not None and id(before) not in seen:
        yield from _said(before, seen)
        yield f"\n{joint}\n\n"
    if exc.__traceback__ is not None:
        yield "Traceback (most recent call last):\n"
        yield from traceback.format_tb(exc.__traceback__)
    yield cut(_bounded("".join(traceback.format_exception_only(exc))))
    if isinstance(exc, BaseExceptionGroup):
        for number, inner in enumerate(exc.exceptions, start=1):
            if id(inner) not in seen:
                yield f"\nWithin it, exception {number}:\n\n"
                yield from _said(inner, seen)


def folder() -> Path:
    return config.state_path(STATE_KEY)


def _prune(kept: Path) -> None:
    """Remove all but the newest :data:`KEPT` files, never the one just written."""
    aged: list[tuple[float, Path]] = []
    for path in kept.parent.glob(f"*{SUFFIX}"):
        if path == kept:
            continue
        try:
            aged.append((path.stat().st_mtime, path))
        except OSError:
            continue
    aged.sort(reverse=True)
    for _written, path in aged[KEPT - 1 :]:
        try:
            path.unlink()
        except OSError:
            # Left for the next fault, which tries again.
            continue


def keep(exc: BaseException, run_id: str) -> tuple[Path | None, str | None]:
    """Write ``exc``'s traceback under ``run_id``; answer the file, or why there is none.

    Never raises: the fault it records is the one that is reported.
    """
    try:
        target = folder() / f"{run_id}{SUFFIX}"
        text = "".join(_said(exc, set()))
        if len(text) > MAX_CHARS:
            text = f"[the first {len(text) - MAX_CHARS} characters are left out]\n{text[-MAX_CHARS:]}"
        config.atomic_write_bytes(text.encode("utf-8", "backslashreplace"), target)
        _prune(target)
    except Exception as failed:  # noqa: BLE001 - the first fault is the one to report
        return None, _words(failed)
    return target, None


def cause_of(exc: BaseException, run_id: str, *, kept: bool = True) -> Cause:
    """The cause for an exception that reached a boundary unconverted, its traceback kept.

    The blanket, not the classification, which lives in ``cause.classified``;
    this asks the same access question of the unstructured remainder. Anything
    else is ``internal-error`` with ``report-defect``, a kernel refusal with no
    path included, since there is nothing to grant access to. A configuration
    refusal is a file to mend and no fault, so it keeps no traceback, and
    ``kept`` is False for a plain read an app polls, which keeps no run either.
    """
    if isinstance(exc, config.ConfigError):
        # Through the classification, because a config this account cannot read
        # is an access problem, not a file to repair.
        return classified(
            Cause(
                reason="config-unusable",
                message=str(exc),
                remediation=Remediation(remedy=Remedy(str(exc.remedy))),
                origin=("cli",),
                detail={"kind": type(exc).__name__},
            ),
            exc,
        )
    silence = no_answer(exc)
    if silence is not None:
        # A provider call that met its limit on silence is said as one (U1223),
        # an answer known and no fault, so it keeps no traceback either.
        return no_answer_cause(silence, origin=("cli",))
    steps: tuple[str, ...] = ()
    detail: dict[str, str] = {}
    if kept:
        path, unwritten = keep(exc, run_id)
        if path is not None:
            detail[FILE_KEY] = str(path)
            steps = (f"where it was raised is kept in {path}, which only this account reads",)
        else:
            detail[UNWRITTEN_KEY] = str(unwritten)
    refusal = access_refusal(exc)
    if refusal is not None:
        return Cause(
            reason=refusal.reason,
            message=f"{_words(exc)}. {render.access_note(exc)}",
            remediation=Remediation(remedy=refusal.remedy, steps=steps),
            origin=("cli",),
            detail={"path": refusal.path, "access": str(refusal.kind), **detail},
        )
    message = (
        # A verb tried to exit the process; converted so status 2 keeps one meaning.
        f"a verb exited the process directly with status {exc.code!r}"
        if isinstance(exc, SystemExit)
        else _words(exc)
    )
    return Cause(
        reason="internal-error",
        message=message,
        remediation=Remediation(remedy=Remedy.REPORT_DEFECT, steps=steps),
        origin=("cli",),
        detail=detail,
    )


__all__ = [
    "CUT", "FILE_KEY", "KEPT", "STATE_KEY", "SUFFIX", "UNWRITTEN_KEY",
    "cause_of", "cut", "folder", "keep",
]
