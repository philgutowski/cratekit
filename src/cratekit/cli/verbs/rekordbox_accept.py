"""``crate rekordbox accept``: record a new rekordbox version after a person reads the difference (U978).

A write open accepts a rekordbox update on its own when a probe of a copy
finds the database unchanged. This verb is for the update that changed it, or
a machine with no fingerprint recorded yet: it runs the same probe, refuses
what no person may accept (a key that does not open, a changed ``DBVersion``,
a failed integrity check or canary), shows the fingerprint difference at an
explicit gate, and on apply records the installed version and the new
fingerprint as the baseline. ``config.toml`` is never written: the pin stays
the human's. An unchanged database is recorded without a gate, as a write
open would record it.
"""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING, Any

from cratekit.cli import output, registry
from cratekit.cli.output import Envelope, load_config
from cratekit.core import rb_versions
from cratekit.core.cause import Outcome

if TYPE_CHECKING:  # pragma: no cover - import cycle avoidance for typing only
    from cratekit.cli import Context


def build(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    parser.set_defaults(_handler=accept)


def _plan(acceptance: rb_versions.Acceptance) -> dict[str, Any]:
    """What applying records, and the identity of that: the versions and both fingerprints."""
    result = acceptance.result
    new = None if result is None else result.fingerprint
    digest = output.digest_of(
        {
            "installed": acceptance.installed,
            "pinned": acceptance.pinned,
            "baseline": acceptance.baseline_fingerprint,
            "fingerprint": new,
            "replaces_unreadable": acceptance.replaces_unreadable,
        }
    )
    return {
        "digest": digest,
        "items": [dict(item) for item in acceptance.items],
        "totals": {
            "changes": len(acceptance.items),
            "installed": acceptance.installed,
            "pinned": acceptance.pinned,
            "baseline_fingerprint": acceptance.baseline_fingerprint,
            "fingerprint": new,
            "checks": None if result is None else dict(result.checks),
            "replaces_unreadable_record": acceptance.replaces_unreadable,
        },
        "chunk": None,
    }


def accept(ctx: "Context") -> Envelope:
    cfg = load_config(("cli.verbs.rekordbox_accept",))
    acceptance = rb_versions.prepare_acceptance(cfg)
    plan = _plan(acceptance)
    if acceptance.nothing_to_do:
        return ctx.envelope(data=plan, outcome=Outcome.NO_OP)
    if acceptance.needs_a_person:
        # The difference is shown through the gate layer, so a person reads it (R-693).
        option = ctx.gate.require(
            ctx.entry.gates[0],
            plan=plan,
            context={"installed": acceptance.installed, "changes": len(plan["items"])},
        )
        if option == "abort":
            return ctx.envelope(data=plan, outcome=Outcome.NO_OP)
    rb_versions.record_acceptance(acceptance)
    return ctx.envelope(data=plan, outcome=Outcome.OK)
