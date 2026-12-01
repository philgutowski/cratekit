"""What a doctor check and a status line answer with: the status, the finding, the report.

Split out of ``cli.doctor_model`` by U1004, so ``crate status`` and the reports
build findings without importing the doctor's probes, the write package or the
catalogue clients. ``cli.doctor_model`` and ``cli.doctor`` still name all three.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from cratekit.core.cause import Cause, Remediation, Scope, access_refusal
from cratekit.core.exit_codes import Remedy


class Status(StrEnum):
    """The three answers a check gives.

    ``INFO`` is not a weaker ``FAIL``: it means "worth knowing, nothing to do
    now", and filing such notes under red would train people to ignore red.
    """

    OK = "ok"
    FAIL = "fail"
    INFO = "info"


@dataclass(frozen=True, slots=True)
class Finding:
    """One check's answer: what was asked, what was seen, what fixes it.

    ``remedy`` is a token the CLI renders, never a command line (D2); when no
    token fits it is None and ``detail`` states the act. A finding built from a
    caught exception is classified here, as a raised refusal is, so pass
    ``error`` and the remedy follows the kind of refusal the operating system
    made, without each reporting site having to get it right.
    """

    key: str
    title: str
    status: Status
    detail: str
    remedy: Remedy | None = None
    #: The structured cause when a check refused under a declared reason. It
    #: carries the reason slug and so the reserved exit code, which
    #: ``failure_cause`` uses instead of the report's generic one.
    cause: Cause | None = None
    #: The exception this answer came from catching, read once at construction to
    #: decide whether the operating system refused. Never rendered or serialized,
    #: and outside equality, since two findings saying the same thing are equal.
    error: BaseException | None = field(default=None, compare=False, repr=False)

    def __post_init__(self) -> None:
        """Correct the remedy, and give a failure a cause, when the answer is an OS refusal.

        The remedy follows the kind of refusal, so a read only volume is not sent
        to Full Disk Access, and a failing finding with no cause gains one so a
        machine consumer sees the remedy. The words are left alone, and a finding
        with no exception, or one the OS did not refuse, is left as built.
        """
        if self.error is None:
            return
        refusal = access_refusal(self.error)
        if refusal is None:
            return
        if self.remedy is not refusal.remedy:
            object.__setattr__(self, "remedy", refusal.remedy)
        if self.cause is None and self.status is Status.FAIL:
            object.__setattr__(
                self,
                "cause",
                Cause(
                    reason=refusal.reason,
                    message=self.detail,
                    remediation=Remediation(remedy=refusal.remedy),
                    scope=Scope.RUN,
                    origin=("cli.doctor",),
                    detail={
                        "path": refusal.path,
                        "access": str(refusal.kind),
                        "check": self.key,
                    },
                ),
            )

    @property
    def failed(self) -> bool:
        return self.status is Status.FAIL

    def to_json(self) -> dict[str, Any]:
        """The ported check shape, with ``fix`` replaced by a remediation token."""
        return {
            "key": self.key,
            "title": self.title,
            "status": str(self.status),
            "detail": self.detail,
            "remedy": str(self.remedy) if self.remedy is not None else None,
        }


@dataclass(frozen=True, slots=True)
class Report:
    """Every check's answer from one run, in the declared order."""

    findings: tuple[Finding, ...] = ()

    @property
    def failures(self) -> tuple[Finding, ...]:
        return tuple(f for f in self.findings if f.failed)

    @property
    def ok(self) -> bool:
        return not self.failures

    def payload(self) -> dict[str, Any]:
        """The ``diagnostic`` surface: the checks, plus counts for a consumer."""
        counted = {
            str(status): sum(1 for f in self.findings if f.status is status)
            for status in Status
        }
        return {
            "checks": [f.to_json() for f in self.findings],
            "summary": {
                "checked": len(self.findings),
                "failing": len(self.failures),
                "counts": counted,
            },
        }


__all__ = ["Finding", "Report", "Status"]
