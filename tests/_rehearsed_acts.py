"""The two acts of a gated verb on the rehearsal rule, driven as a sitting drives them (U1193).

For the four favourites verbs, whose approval is refused until the plan was
rehearsed where the rule requires it.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal
from tests import _rehearse_witness
from tests.cli_drive import drive

OK = int(ExitCode.OK)


def asked(verb: list[str]) -> dict:
    """The first act, refused at the gate."""
    code, refused = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    return refused


def shown(refused: dict) -> dict:
    return refused["cause"]["detail"]["shown"]


def verdict(refused: dict) -> str:
    return shown(refused)["rehearsal_verdict"]["verdict"]


def answered(refused: dict, verb: list[str], *, actor: str = "session") -> tuple[int, dict]:
    """The gate approved by ``actor``, then the second act."""
    run_id, gate = refused["run_id"], refused["cause"]["detail"]["gate"]
    decided = ["run", "decide", run_id, gate, "approve", "--actor", actor]
    if actor != "session":
        # An app's answer names the plan its screen showed.
        decided += ["--expect-digest", shown(refused)["digest"]]
    code, envelope = drive(decided)
    assert code == OK, envelope
    return drive(["--run", run_id, *verb])


def rehearsed(verb: list[str]) -> dict:
    """``--rehearse``, ended OK, nothing live written and no area left."""
    code, envelope = drive([*verb, "--rehearse"])
    assert code == OK, envelope
    return envelope


def rehearsed_where_required(refused: dict, verb: list[str]) -> None:
    """The plan just refused at its gate rehearsed, when its gate says the rule asks one."""
    said = shown(refused).get("rehearsal_verdict")
    if said is not None and said["verdict"] in ("none", "differs-in-writes"):
        rehearsed(verb)


def everything(cfg: config.Config) -> dict[str, str]:
    """Every live file under the library root and its state, hashed, the rehearsal areas aside."""
    areas = (rehearsal.volume_root(cfg), rehearsal.local_root())
    found = {
        str(one): hashlib.sha256(one.read_bytes()).hexdigest()
        for one in sorted(Path(cfg.library.root).rglob("*"))
        if one.is_file()
    }
    found |= _rehearse_witness.live(cfg)
    kept = {
        one: hashed
        for one, hashed in found.items()
        if not any(Path(one).is_relative_to(area) for area in areas)
    }
    assert kept, "the fixture library holds no file to witness"
    return kept


def refused_unrehearsed(cfg: config.Config, verb: list[str], *actors: str) -> dict:
    """The verb refused for each actor with no rehearsal kept, nothing live moved; the last gate."""
    for actor in actors or ("session", "app"):
        before = everything(cfg)
        refused = asked(verb)
        assert verdict(refused) == "none"
        assert shown(refused)["rehearsal requirement"].startswith("a rehearsal is required")
        code, failed = answered(refused, verb, actor=actor)
        assert code != OK
        assert failed["cause"]["reason"] == "rehearsal-required", failed
        assert f"crate {' '.join(verb)} --rehearse" in failed["cause"]["message"]
        assert failed["cause"]["detail"]["actor"] == actor
        assert everything(cfg) == before
    return refused


def rehearsed_untouched(cfg: config.Config, verb: list[str]) -> dict:
    """``--rehearse`` with every live file the same before and after: what the copy answered."""
    before = everything(cfg)
    said = rehearsed(verb)["data"]["totals"]["rehearsal"]
    assert everything(cfg) == before
    assert _rehearse_witness.areas_left(cfg) == []
    assert (said["verdict"], said["integrity"]) == ("rehearsed", "ok")
    return said


def refused_for_other_code(cfg: config.Config, verb: list[str], monkeypatch) -> None:
    """The rehearsal just kept read against other write code: said on the gate, and refused."""
    from cratekit.intake import rehearsal_rule

    before = everything(cfg)
    with monkeypatch.context() as patched:
        patched.setattr(rehearsal_rule, "fingerprint", lambda _sources: "other-code")
        refused = asked(verb)
        assert verdict(refused) == "differs-in-writes"
        code, failed = answered(refused, verb)
    assert code != OK and failed["cause"]["reason"] == "rehearsal-required", failed
    assert "was of other write code" in failed["cause"]["message"]
    assert everything(cfg) == before


def moved_after_the_gate(verb: list[str], monkeypatch, move) -> None:
    """The library moved once the approval was admitted and before the write: refused, unproven."""
    from cratekit.intake import rehearsal_rule, rehearsal_verbs

    refused = asked(verb)
    assert verdict(refused) == "equal", shown(refused)
    real = rehearsal_verbs.assert_may_apply

    def admitted(*args, **kwargs):
        real(*args, **kwargs)
        move()

    proven = rehearsal_rule.last_proven(" ".join(verb))
    with monkeypatch.context() as patched:
        patched.setattr(rehearsal_verbs, "assert_may_apply", admitted)
        code, failed = answered(refused, verb)
    assert code != OK and failed["cause"]["reason"] == "decision-stale", failed
    assert f"{' '.join(verb)} writes are not as its plan read them" in failed["cause"]["message"]
    assert rehearsal_rule.last_proven(" ".join(verb)) == proven


def lands_and_proves(verb: list[str]) -> dict:
    """The gate reads ``equal``, the approval writes, and the verb is recorded proven."""
    from cratekit.intake import rehearsal_rule

    refused = asked(verb)
    assert verdict(refused) == "equal", shown(refused)
    code, acted = answered(refused, verb)
    assert code == OK, acted
    proven = rehearsal_rule.last_proven(" ".join(verb))
    assert proven is not None and proven["run_id"] == refused["run_id"]
    assert proven["rehearsal_run"] == shown(refused)["rehearsal_verdict"]["rehearsal_run"]
    return acted


__all__ = [
    "OK",
    "answered",
    "asked",
    "everything",
    "lands_and_proves",
    "moved_after_the_gate",
    "refused_for_other_code",
    "refused_unrehearsed",
    "rehearsed",
    "rehearsed_untouched",
    "rehearsed_where_required",
    "shown",
    "verdict",
]
