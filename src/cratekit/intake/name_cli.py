"""``crate name apply``, handed what notes each file it renames for a rehearsal beside it (R-3013).

The verb is :mod:`cratekit.write.naming_cli`, a layer below the notes, so this passes them down.
"""

from __future__ import annotations

from cratekit.cli.output import Envelope
from cratekit.intake import file_steps
from cratekit.write import naming_cli


def build(parser, entry) -> None:
    naming_cli.build(parser, entry)
    parser.set_defaults(_handler=name_apply)


def name_apply(ctx) -> Envelope:
    return naming_cli.name_apply(ctx, brought=file_steps.brought, noted=file_steps.noted)


__all__ = ["build", "name_apply"]
