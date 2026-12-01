"""``crate metadata mytags-vocals`` with a person's vocals answers read first (U999).

The plan and the write are :mod:`cratekit.write.metadata_cli`'s. That module is
in the write layer, which may not read the swipe answers store (KTD23), so this
one reads each row's standing vocals answer and hands it down: a hand ``yes``
gives ``vox`` whatever the score, a hand ``no`` never has it added back.

THE ANSWER THAT STANDS is the latest by decision 10 of idea #1148, across every
phone, read by :func:`cratekit.swipe.vocals.hand_answers` on the verb's own
handle, the same test ``swipe apply`` plans by: an answer of no effect, or one
on a row gone or no longer the track the phone was shown, is not read. A
missing store is no answers, and is never created here.

Layer: modules. The swipe package is imported where it is called, so the verb
builds with the swipe toggle off.
"""

from __future__ import annotations

from typing import Any

from cratekit.core import config
from cratekit.write import metadata_cli


def hand_answers(cfg: config.Config, db: Any) -> dict[str, str]:
    """Each row's standing vocals answer on ``db``, ``yes`` or ``no``, by content id."""
    from cratekit.swipe import store, vocals

    path = store.store_path(cfg)
    if not path.is_file():
        return {}
    with store.open_store(path=path) as held:
        history = store.history(held)
    return vocals.hand_answers(db, history)


def build_mytags_vocals(parser: Any, entry: Any) -> None:
    """Declare the verb as the write layer does, with this handler."""
    metadata_cli.build_mytags_vocals(parser, entry)
    parser.set_defaults(_handler=mytags_vocals)


def mytags_vocals(ctx: Any) -> Any:
    """The write layer's verb, given the hand answers."""
    return metadata_cli.mytags_vocals(ctx, hand=hand_answers)


__all__ = ["build_mytags_vocals", "hand_answers", "mytags_vocals"]
