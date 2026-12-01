"""``crate metadata mytags-vocals`` with a person's vocals answers read first (U999).

The plan and the write are :mod:`cratekit.write.metadata_cli`'s. That module is
in the write layer, which may not read the swipe answers store (KTD23), so this
one reads each row's standing vocals answer and hands it down: a hand ``yes``
gives ``vox`` whatever the score, a hand ``no`` never has it added back.

THE ANSWER THAT STANDS is the latest by decision 10 of idea #1148, across every
phone. One ``swipe apply`` settled as of no effect, its row gone or no longer
the track the phone was shown, stands for nothing, and no earlier answer is
read in its place. A missing store is no answers, and is never created here.

Layer: modules. The swipe package is imported where it is called, so the verb
builds with the swipe toggle off.
"""

from __future__ import annotations

from typing import Any

from cratekit.core import config
from cratekit.write import metadata_cli


def hand_answers(cfg: config.Config) -> dict[str, str]:
    """Each row's standing vocals answer, ``yes`` or ``no``, by content id."""
    from cratekit.swipe import answers, store

    path = store.store_path(cfg)
    if not path.is_file():
        return {}
    with store.open_store(path=path) as held:
        standing = store.standing(held)
    return {
        content_id: one.vocals.answer.value
        for content_id, one in standing.items()
        if one.vocals is not None and one.vocals.state is not answers.State.NO_EFFECT
    }


def build_mytags_vocals(parser: Any, entry: Any) -> None:
    """Declare the verb as the write layer does, with this handler."""
    metadata_cli.build_mytags_vocals(parser, entry)
    parser.set_defaults(_handler=mytags_vocals)


def mytags_vocals(ctx: Any) -> Any:
    """The write layer's verb, given the hand answers."""
    return metadata_cli.mytags_vocals(ctx, hand=hand_answers)


__all__ = ["build_mytags_vocals", "hand_answers", "mytags_vocals"]
