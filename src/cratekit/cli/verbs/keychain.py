"""``crate keychain allow``: raise this program's keychain prompts at once (U1013).

macOS keeps a list per keychain item of the programs allowed to read it, and
Cratekit runs under three interpreters on Phillip's Mac. Run from the
interpreter an unattended run uses, at the start of a sitting, this reads
every recorded item so each prompt that program would meet comes up now, and
a person answers Always Allow once. When every item reads, asked or not, it
records this interpreter as approved, so each later save names it on the
item's access list (U1054). With no person at a terminal it asks
nobody and reports what would prompt. It prints names and outcomes only, never
a value.
"""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

from cratekit.cli import registry
from cratekit.cli.output import Envelope
from cratekit.core import secrets

if TYPE_CHECKING:  # pragma: no cover - import cycle avoidance for typing only
    from cratekit.cli import Context

#: Each outcome's row status: readable is done, anything else is left to see.
_STATUS = {secrets.Access.READABLE: "ok", secrets.Access.ABSENT: "info"}


def build(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    parser.set_defaults(_handler=allow)


def allow(ctx: Context) -> Envelope:
    asked = secrets.attended()
    answers = secrets.access(interaction=asked)
    program = secrets.interpreter()
    # Every recorded item read, asked or not, proves this interpreter is on
    # each list; with nothing recorded there is nothing to prove it by.
    approved = bool(answers) and all(answer in _STATUS for answer in answers.values())
    if approved:
        secrets.approve(program)
    if answers is None:
        checks = []
        said = "this keychain backend keeps no list of allowed programs; nothing to allow"
    else:
        checks = [
            {
                "key": f"keychain.{name}",
                "title": f"keychain item {name}",
                "status": _STATUS.get(answer, "fail"),
                "detail": str(answer),
                "remedy": None,
            }
            for name, answer in answers.items()
        ]
        if not answers:
            said = "no credential is recorded, so there is nothing to allow"
        elif asked:
            said = f"asked for every recorded item as {program}"
        else:
            said = (
                f"no person at a terminal to answer, so nothing was asked; run it at "
                f"the Mac as {secrets.allow_command()}"
            )
    return ctx.envelope(
        data={
            "checks": checks,
            "summary": {
                "interpreter": program, "asked": asked, "approved": approved, "said": said,
            },
        }
    )


__all__ = ["allow", "build"]
