"""The ``crate`` entry point: one parser, one dispatcher, one conversion to a status.

This is the only place a failure becomes a process exit status and a
remediation token becomes words. A verb's module is imported only when
argparse selects it (U248), and a missing extra makes a stub rather than an
exception, so ``crate --help`` works with every extra uninstalled (KTD7); any
other import failure propagates, for its own verb only. Every verb returns an
envelope whose exit code is the status, ``SystemExit`` is caught at the
boundary so 2 keeps argparse's meaning, and standard input is never read: an
unanswered gate exits with a code and leaves the run resumable (R33).
"""

from __future__ import annotations

import argparse
import contextlib
import contextvars
import dataclasses
import importlib
import shlex
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Mapping, Sequence

from cratekit import __version__
from cratekit.cli import gates, output, registry, render
from cratekit.cli.output import Envelope, PendingHumanAction
from cratekit.cli.registry import Entry
from cratekit.core import (
    client_log,
    config,
    pass_timings,
    processes,
    profiles,
    provider_gate,
    tag_write_log,
)
from cratekit.core.cause import (
    Cause,
    CratekitError,
    JobBlocked,
    JobCancelled,
    Outcome,
    Remediation,
    Scope,
    access_refusal,
    classified,
    no_answer,
    no_answer_cause,
)
from cratekit.core.exit_codes import ExitCode, Remedy

if TYPE_CHECKING:
    from cratekit.cli.progress import Writer

#: ``--progress``'s one value, :data:`cratekit.cli.progress.JSON` spelled here,
#: so the parser loads no writer and ``crate doctor --help`` stays lean (U248).
PROGRESS_JSON = "json"


@dataclass
class Context:
    """Everything a verb is handed, and the only way it produces a result.

    A verb never prints, exits or reads input; it returns an envelope, so the
    conformance suite drives every verb alike. ``progress`` is the standard
    error writer for a long verb's phase lines (R-924): English in human
    output, ``progress/1`` events under ``--progress json`` in either mode
    (U963), and None in JSON output without the flag; it is never the result.
    """

    entry: Entry
    args: argparse.Namespace
    run: gates.RunState
    gate: gates.Gates
    started: str
    progress: Writer | None = None

    def envelope(
        self,
        *,
        data: Mapping[str, Any],
        outcome: Outcome = Outcome.OK,
        code: ExitCode = ExitCode.OK,
        schema: str | None = None,
        pending: PendingHumanAction | None = None,
        warnings: Sequence[Mapping[str, str]] = (),
        resumable: bool = False,
    ) -> Envelope:
        return output.build(
            verb=self.entry.name,
            run_id=self.run.run_id,
            schema=schema or self.entry.output_schema or output.current_schema("diagnostic"),
            started=self.started,
            outcome=outcome,
            code=code,
            data=data,
            pending=pending,
            warnings=warnings,
            resumable=resumable,
        )

    def run_job(self, store, job):
        """Run one queued job's items here, in this process.

        A verb's only route to the driver, a method because a verb importing
        :mod:`cratekit.cli.handlers` would reach upward, which the layering
        guard refuses. Returns the ``DriveResult`` and the warnings for the
        envelope; when every attempted item failed the engine raises instead.
        The import is inside the method because a module scope one is a cycle
        through ``cratekit.core.jobs``.
        """
        from cratekit.cli import handlers

        result = handlers.run_job(store, job)
        return result, (*handlers.drift_warnings(result.drifted), *result.warnings)

    def approved_not_run(self, job) -> dict[str, str]:
        """The warning that an approval only queued ``job``, naming its command (U1213).

        The command is the verb's own resume builder's, read as ``job resume``
        and ``status --owed`` read it, so all three name one. Imported inside
        for :meth:`run_job`'s reason.
        """
        from cratekit.cli import jobs as cli_jobs
        from cratekit.core import jobs

        return jobs.not_run_warning(job, cli_jobs.argv_for(job))


Handler = Callable[[Context], Envelope]


# ---------------------------------------------------------------------------
# Parser construction
# ---------------------------------------------------------------------------


def _membership() -> profiles.Membership:
    """Which modules are on, tolerating an unconfigured machine.

    ``crate --help`` must work before setup has run, so a missing, corrupt or
    unreadable config, ``OSError`` included, resolves to the full preset. This
    runs outside the dispatcher's try; the verbs that need the config still
    meet the refusal and report it.
    """
    try:
        loaded = config.load()
    except (config.ConfigError, OSError):
        return profiles.resolve("full")
    try:
        return profiles.resolve(loaded.profile.name, dict(loaded.modules.explicit))
    except (profiles.UnknownProfile, profiles.UnknownModule):
        return profiles.resolve("full")


def _is_missing_extra(exc: ImportError, entry: Entry) -> bool:
    """True only when the failed import names one of the entry's extras modules.

    Otherwise a typo in our own module would read as "install the extra" and
    hide the real defect.
    """
    missing = (getattr(exc, "name", "") or "").split(".")[0]
    return bool(missing) and missing in entry.extras_modules


def _backup_ages(entry: Entry) -> Callable[[], dict[str, Any]] | None:
    """What a gate of ``entry`` shows of the backups, for a verb declaring a
    database write surface alone (U1177), else None. Display only, read off the
    configuration loaded when a gate stops, and never raising."""
    if not entry.writes & registry.DB_WRITE_SURFACES:
        return None

    def read() -> dict[str, Any]:
        from cratekit.core import session_ack

        try:
            cfg = config.load()
        except Exception as exc:  # noqa: BLE001 - a gate says what it could not read
            return {"unreadable": f"the configuration could not be loaded: {exc}"}
        return session_ack.gate_ages(cfg)

    return read


def _stub_cause(entry: Entry, exc: ImportError) -> Cause:
    return Cause(
        reason="module-extras-missing",
        message=(
            f"{entry.name} needs the {entry.extras!r} extra, and the dependency "
            f"{getattr(exc, 'name', 'it needs')!r} is not installed"
        ),
        remediation=Remediation(remedy=Remedy.INSTALL_MODULE_EXTRA),
        scope=Scope.RUN,
        origin=("cli.registry",),
        detail={
            "entry": entry.name,
            "extras": entry.extras,
            "install": render.install_command(entry),
        },
    )


def _positive_calls(text: str) -> int:
    """``--calls``: a positive whole number, refused by argparse otherwise (U193)."""
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"must be a positive whole number, found {text!r}")
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be a positive whole number, found {text!r}")
    return value


def _stub_help(entry: Entry) -> str:
    """The listing line of a verb whose extra is missing."""
    return f"{entry.summary}  (requires the {entry.extras!r} extra)"


class _Unbuilt:
    """One verb's subparser, made from registry data, whose module is not imported yet (U248).

    ``build`` does what the eager loop does, for the one verb argparse
    selected, on the subparser already listed under its name. ``listed`` is
    the pseudo action holding the listing line a stub replaces.
    """

    __slots__ = ("entry", "parser", "listed", "importer", "built", "asked")

    def __init__(
        self,
        entry: Entry,
        parser: argparse.ArgumentParser,
        listed: argparse.Action,
        importer: Callable[[str], Any],
    ) -> None:
        self.entry = entry
        self.parser = parser
        self.listed = listed
        self.importer = importer
        self.built = False
        self.asked = False

    def build(self) -> None:
        """Import the verb's module and run its builder, or make it the stub.

        An import failing for any reason but a missing extra propagates, so our
        own defect fails loudly. An ``ArgumentError`` leaves as a
        ``RuntimeError``, since inside argparse's parse it would read as the
        user's mistake. The verb counts as built only once its builder returned.
        """
        if self.built:
            return
        try:
            try:
                module = self.importer(self.entry.module)
            except ImportError as exc:
                if not _is_missing_extra(exc, self.entry):
                    raise
                self._stub(exc)
                return
            self.parser.set_defaults(_entry=self.entry, _stub=None)
            getattr(module, self.entry.builder)(self.parser, self.entry)
        except argparse.ArgumentError as exc:
            raise RuntimeError(
                f"building {self.entry.name} from {self.entry.module} is a defect: {exc}"
            ) from exc
        self.built = True

    def ask_for_listing(self) -> None:
        """Settle the listing line, importing only when the line could differ.

        Only a verb declaring extras can be a stub, so only it is imported, and
        only when a help screen lists it. Any other failure keeps the plain
        line, since its verb fails loudly when run. Asked once, because
        argparse walks the listing twice per help screen.
        """
        if self.built or self.asked or not self.entry.extras_modules:
            return
        self.asked = True
        try:
            self.importer(self.entry.module)
        except ImportError as exc:
            if _is_missing_extra(exc, self.entry):
                self._stub(exc)
        except Exception:  # noqa: BLE001 - see the docstring, the verb itself raises
            pass

    def _stub(self, exc: ImportError) -> None:
        self.built = True
        self.listed.help = _stub_help(self.entry)
        self.parser.set_defaults(_entry=self.entry, _stub=exc, _handler=None)


class _LazyChoices(argparse._SubParsersAction):
    """argparse's own subcommand action, building a verb only when it is chosen (U248).

    argparse still decides which word is the verb, so nothing here reads the
    command line itself.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.unbuilt: dict[str, _Unbuilt] = {}

    def __call__(self, parser, namespace, values, option_string=None):  # noqa: ANN001
        waiting = self.unbuilt.get(values[0])
        if waiting is not None:
            waiting.build()
        super().__call__(parser, namespace, values, option_string)

    def _get_subactions(self):  # noqa: ANN202 - argparse's own private hook
        for waiting in self.unbuilt.values():
            waiting.ask_for_listing()
        return super()._get_subactions()


def _group_parser(
    root: Any,
    groups: dict[tuple[str, ...], Any],
    path: tuple[str, ...],
    choices: type[argparse.Action] = argparse._SubParsersAction,
) -> Any:
    """Return the subparser collection for a dotted path, creating it as needed."""
    if path in groups:
        return groups[path]
    parent = root if len(path) == 1 else _group_parser(root, groups, path[:-1], choices)
    parser = parent.add_parser(path[-1], help=f"{path[-1]} commands")
    groups[path] = parser.add_subparsers(
        dest=f"_group_{'_'.join(path)}", metavar="<command>", action=choices
    )
    return groups[path]


def build_parser(
    entries: Sequence[Entry] | None = None,
    *,
    membership: profiles.Membership | None = None,
    importer: Callable[[str], Any] = importlib.import_module,
    eager: bool = False,
) -> argparse.ArgumentParser:
    """Assemble the whole command tree without importing a disabled module.

    ``importer`` is injected so the suite drives the missing extra path without
    uninstalling anything. Lazy by default (U248): a verb's module is imported
    when argparse selects it. ``eager=True`` imports every verb, for a caller
    that walks each verb's arguments and as the suite's parity check.
    """
    parser = argparse.ArgumentParser(
        prog="crate",
        description="Acquisition and curation for rekordbox libraries.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--output",
        choices=("human", "json"),
        default="human",
        help="human rendering (default) or one JSON envelope on standard output",
    )
    parser.add_argument(
        "--progress",
        dest="progress_format",
        choices=(PROGRESS_JSON,),
        default=None,
        help=(
            "write a long verb's progress as one JSON event per line on standard "
            "error, its steps, its jobs and its end, while the result stays where "
            "--output puts it"
        ),
    )
    parser.add_argument(
        "-d",
        "--decision",
        action="append",
        default=[],
        metavar="GATE=OPTION",
        help="answer a named gate; repeatable",
    )
    parser.add_argument(
        "--run",
        metavar="RUN_ID",
        help="continue a run that stopped at a gate, rather than starting a new one",
    )
    parser.add_argument(
        "--calls",
        type=_positive_calls,
        default=None,
        metavar="N",
        help=(
            "the most calls to the streaming provider this one run may make, raising "
            "[provider] calls_per_command for this run only"
        ),
    )
    parser.add_argument(
        "--calls-per-hour",
        dest="calls_per_hour",
        type=_positive_calls,
        default=None,
        metavar="N",
        help=(
            "the most calls the account may make to the streaming provider in an "
            "hour, counted across every command, raising [provider] calls_per_hour "
            "for this run only"
        ),
    )
    choices = argparse._SubParsersAction if eager else _LazyChoices
    root = parser.add_subparsers(dest="_verb", metavar="<command>", action=choices)

    groups: dict[tuple[str, ...], Any] = {}
    resolved = membership if membership is not None else _membership()

    for entry in entries if entries is not None else registry.landed_entries():
        if not entry.available_to(resolved):
            continue
        path = entry.path
        target = root if len(path) == 1 else _group_parser(root, groups, path[:-1], choices)
        if not eager:
            sub = target.add_parser(path[-1], help=entry.summary)
            target.unbuilt[path[-1]] = _Unbuilt(entry, sub, target._choices_actions[-1], importer)
            continue
        try:
            module = importer(entry.module)
        except ImportError as exc:
            if not _is_missing_extra(exc, entry):
                raise
            stub = target.add_parser(path[-1], help=_stub_help(entry))
            stub.set_defaults(_entry=entry, _stub=exc, _handler=None)
            continue
        sub = target.add_parser(path[-1], help=entry.summary)
        sub.set_defaults(_entry=entry, _stub=None)
        getattr(module, entry.builder)(sub, entry)
    return parser


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------


def _drive_argv(envelope: Envelope) -> list[str] | None:
    """The command line that drives the job this invocation just queued, or None.

    Human output only, never in the envelope, whose json would change. Only for
    the verb that queued it, since ``job resume`` has already spawned a driver.
    A failed lookup names no command and raises nothing, because this runs
    outside the boundary, after a success.
    """
    data = envelope.data
    if not envelope.schema.startswith("job_state/") or data.get("state") != "queued":
        return None
    job_id = data.get("job_id")
    if not isinstance(job_id, str) or not job_id:
        return None
    from cratekit.cli import jobs as cli_jobs
    from cratekit.core import jobs

    try:
        with jobs.open_store() as store:
            job = jobs.get(store, job_id)
        if registry.by_handler_key(job.handler_key).name != envelope.verb:
            return None
        return cli_jobs.argv_for(job)
    except Exception:  # noqa: BLE001 - see the docstring, a success stays a success
        return None


def _emit(envelope: Envelope, *, as_json: bool, stdout, stderr) -> None:
    """Write the result. In JSON mode stdout carries the envelope and NOTHING else.

    Human text goes to standard error in JSON mode, so a person still sees it.
    """
    if as_json:
        print(envelope.to_text(), file=stdout)
        if envelope.exit_code is not ExitCode.OK:
            # A person's copy of the result, which the envelope already carries.
            _to_stderr(render.render(envelope), stderr)
        return
    text = render.render(envelope, drive=_drive_argv(envelope))
    if envelope.exit_code is ExitCode.OK:
        print(text, end="", file=stdout)
    else:
        _to_stderr(text, stderr)
    if envelope.cause is not None and render.is_gate_screen(envelope.cause):
        _to_stderr(render.render_gate(envelope.cause), stderr)


def _to_stderr(text: str, stderr) -> None:
    """Write to standard error, dropping what a closed reader cannot take (U963).

    So a reader that closed the pipe never turns the run's own exit code into
    a traceback, the rule the progress writer keeps. A process started with
    standard error closed has None there, which print would take for standard
    output, so nothing is written.
    """
    if stderr is None:
        return
    try:
        print(text, end="", file=stderr, flush=True)
    except (OSError, ValueError):
        pass


def _run_state_for(entry: Entry, args: argparse.Namespace) -> gates.RunState:
    if args.run:
        state = gates.load(args.run)
        # A run belongs to the verb that made it, or a decision would answer a
        # question nobody asked.
        if state.verb != entry.name:
            raise CratekitError(
                Cause(
                    reason="decision-unknown-gate",
                    message=f"run {state.run_id} belongs to {state.verb}, not to {entry.name}",
                    remediation=Remediation(remedy=Remedy.ANSWER_DECISION),
                    origin=("cli",),
                    detail={"run_id": state.run_id, "verb": state.verb},
                )
            )
        return state
    return gates.new_run(entry)


#: The warning every run that reached the streaming provider carries, with its
#: calls and rate limits (R-705). A warning, because the spend belongs to the
#: run and not to any verb's payload.
PROVIDER_SPEND = "provider-spend"

#: The warning every run that looked an ISRC up carries (U206): lookups the
#: cache settled and lookups asked of the provider, and the codes never asked
#: since they cannot be an ISRC (U1130).
ISRC_LOOKUPS = "isrc-lookups"

#: The warning a run carries when the provider client logged an error during it
#: (U1130): its records never reach the terminal, so they are kept here.
PROVIDER_CLIENT_LOG = "provider-client-log"

#: How many skipped codes the ISRC line names before it counts the rest.
SKIPPED_NAMED = 5


def _with_sibling_runs(envelope: Envelope, state: gates.RunState) -> Envelope:
    """The envelope of a run persisted at its gate, with every sibling run named (U186).

    Only for a database writing verb: each other run of it with an open gate or
    an answer from the last twelve hours is named as a warning. It refuses
    nothing. A reading that breaks says so rather than raising, since this runs
    inside the boundary's handler, or reading as "no other run".
    """
    if not gates.writes_the_database(state.verb):
        return envelope
    try:
        found, unreadable = gates.siblings(state.verb, exclude=state.run_id)
        said = gates.sibling_warnings(found, unreadable, state.verb)
    except Exception as exc:  # noqa: BLE001 - see the docstring, the gate stays the gate
        said = [
            {
                "code": gates.SIBLING_RUN,
                "message": (
                    f"whether another run of {state.verb} holds or just answered a "
                    f"gate could not be read ({type(exc).__name__}: {exc})"
                ),
            }
        ]
    if not said:
        return envelope
    return dataclasses.replace(envelope, warnings=(*envelope.warnings, *said))


def _provider_spend() -> provider_gate.Spend:
    """What THIS process has spent so far, across every gate it built.

    Asked at the boundary so every verb and seam is counted. This process's
    count, not the shared file's, which every driver on the machine writes.
    """
    return provider_gate.process_spend()


def _with_provider_spend(
    envelope: Envelope,
    before: provider_gate.Spend,
    said: provider_gate.Spend = provider_gate.Spend(),
) -> Envelope:
    """The envelope with one spend line added when this run reached the provider.

    ``said`` is what a boundary nested inside this one already reported, a
    continued verb's spend (U1131), so a call is counted on one line only.
    """
    spent = _provider_spend().since(before).since(said)
    if spent.calls == 0:
        return envelope
    calls = "1 call" if spent.calls == 1 else f"{spent.calls} calls"
    limited = (
        "none answered with a rate limit"
        if spent.rate_limited == 0
        else f"{spent.rate_limited} answered with a rate limit"
    )
    entry = {
        "code": PROVIDER_SPEND,
        "message": f"{calls} to the streaming provider this run, {limited}",
    }
    return dataclasses.replace(envelope, warnings=(*envelope.warnings, entry))


def _isrc_lookups() -> tuple[int, int, tuple[str, ...]]:
    """Lookups the ISRC cache settled, lookups asked of the provider, and codes
    skipped as no ISRC, so far (U206, U1130).

    Read off the module only when something loaded it, so the dispatcher
    imports nothing a verb does not need; unloaded means nothing looked up.
    """
    module = sys.modules.get("cratekit.acquire.isrc_cache")
    if module is None:
        return (0, 0, ())
    done = module.process_lookups()
    return (done.remembered, done.asked, done.skipped)


def _with_isrc_lookups(
    envelope: Envelope,
    before: tuple[int, int, tuple[str, ...]],
    said: tuple[int, int] = (0, 0),
    skipped_said: _Spans = (),
) -> Envelope:
    """The envelope with one line added when this run looked any ISRC up (U206).

    A code a lookup never asked, since it cannot be an ISRC, is named on the
    same line (U1130), so a skip is reported rather than lost. ``said`` and
    ``skipped_said`` are what a continuation nested in this run already
    reported, left out here (U1131).
    """
    now = _isrc_lookups()
    remembered = max(0, now[0] - before[0] - said[0])
    asked = max(0, now[1] - before[1] - said[1])
    skipped = _unsaid(now[2], len(before[2]), skipped_said)
    if remembered == 0 and asked == 0 and not skipped:
        return envelope
    lookups = "1 ISRC lookup" if remembered == 1 else f"{remembered} ISRC lookups"
    message = f"{lookups} answered from the cache, {asked} asked of the streaming provider"
    if skipped:
        distinct = tuple(dict.fromkeys(skipped))
        named = ", ".join(repr(code) for code in distinct[:SKIPPED_NAMED])
        more = len(distinct) - SKIPPED_NAMED
        named += f" and {more} more" if more > 0 else ""
        codes = "1 code" if len(skipped) == 1 else f"{len(skipped)} codes"
        message += f", {codes} not asked since they cannot be an ISRC ({named})"
    entry = {"code": ISRC_LOOKUPS, "message": message}
    return dataclasses.replace(envelope, warnings=(*envelope.warnings, entry))


def _unstored() -> int:
    """How many store failures a login in this process has met so far (R-1694).

    Read off the module only when something loaded it, as the ISRC count is.
    """
    module = sys.modules.get("cratekit.acquire.provider_session")
    return 0 if module is None else len(module.unstored())


def _access_lost_count() -> int:
    """How many saves in this process kept a value but not its access list (U1054)."""
    module = sys.modules.get("cratekit.core.secrets")
    return 0 if module is None else len(module.access_not_kept())


def _with_access_lost(envelope: Envelope, before: int, said: _Spans = ()) -> Envelope:
    """The envelope with one line naming each item a save in this run stored
    without its approved interpreters, so a locked item is never silent (U1054).

    Names and Security statuses only, never a value.
    """
    module = sys.modules.get("cratekit.core.secrets")
    if module is None:
        return envelope
    met = _unsaid(module.access_not_kept(), before, said)
    if not met:
        return envelope
    entry = {
        "code": module.ACCESS_NOT_KEPT,
        "message": (
            f"the keychain took the new value but not its list of approved programs "
            f"({', '.join(dict.fromkeys(met))}), so another Cratekit Python may now be "
            f"asked before it reads it; at the Mac, run crate keychain allow with the "
            f"crate beside each other Python"
        ),
    }
    return dataclasses.replace(envelope, warnings=(*envelope.warnings, entry))


def _bound_count() -> int:
    """How many libraries this process has bound to an account so far (U976).

    Read off the module only when something loaded it, as the ISRC count is.
    """
    module = sys.modules.get("cratekit.acquire.account_binding")
    return 0 if module is None else len(module.bound_notes())


def _with_bound(envelope: Envelope, before: int, said: _Spans = ()) -> Envelope:
    """The envelope with one line for each library this run bound to the
    account the stored session signed in as (U976)."""
    module = sys.modules.get("cratekit.acquire.account_binding")
    if module is None:
        return envelope
    bound = _unsaid(module.bound_notes(), before, said)
    if not bound:
        return envelope
    entries = tuple({"code": module.BOUND, "message": message} for message in bound)
    return dataclasses.replace(envelope, warnings=(*envelope.warnings, *entries))


def _with_unstored(envelope: Envelope, before: int, said: _Spans = ()) -> Envelope:
    """The envelope with one line added when this run's login refreshed a
    session the keychain could not take (R-1694).

    The login went on, so the verb's answer stands. The failure's class is
    named, with its Security status when the keychain refused it (U1052),
    never its words, and what to do (U1165). On macOS a refresh the shared
    item holds back is kept in this Python's own copy first, so the line
    means it was kept nowhere.
    """
    module = sys.modules.get("cratekit.acquire.provider_session")
    if module is None:
        return envelope
    met = _unsaid(module.unstored(), before, said)
    if not met:
        return envelope
    entry = {
        "code": module.SESSION_NOT_STORED,
        "message": (
            f"the provider session this run's login refreshed could not be stored "
            f"({', '.join(dict.fromkeys(met))}), so the next run logs in again from "
            f"the stored session; {module.unstored_remedy()}"
        ),
    }
    return dataclasses.replace(envelope, warnings=(*envelope.warnings, entry))


def _unhandled_cause(exc: BaseException) -> Cause:
    """The cause for anything that reached the boundary unconverted.

    The blanket, not the classification, which lives in ``cause.classified``;
    this asks the same access question of the unstructured remainder. Anything
    else is ``internal-error`` with ``report-defect``, a kernel refusal with no
    path included, since there is nothing to grant access to. A provider call
    that met its limit on silence is said as one (U1223).
    """
    silence = no_answer(exc)
    if silence is not None:
        return no_answer_cause(silence, origin=("cli",))
    refusal = access_refusal(exc)
    if refusal is not None:
        return Cause(
            reason=refusal.reason,
            message=f"{type(exc).__name__}: {exc}. {render.access_note(exc)}",
            remediation=Remediation(remedy=refusal.remedy),
            origin=("cli",),
            detail={"path": refusal.path, "access": str(refusal.kind)},
        )
    return Cause(
        reason="internal-error",
        message=f"{type(exc).__name__}: {exc}",
        remediation=Remediation(remedy=Remedy.REPORT_DEFECT),
        origin=("cli",),
    )


def _verb_argv(argv: Sequence[str], entry: Entry) -> tuple[str, ...] | None:
    """The verb's path and every argument after it, out of the whole command line (U168).

    The verb's words start where its path first appears. None when not found.
    """
    path = list(entry.path)
    tokens = list(argv)
    for index in range(len(tokens) - len(path) + 1):
        if tokens[index : index + len(path)] == path:
            return tuple(tokens[index:])
    return None


def dispatch(argv: Sequence[str], *, stderr, progress: Writer | None = None) -> Envelope:
    """Parse and run one command line and answer its envelope, without writing it (U168).

    ``run decide --continue`` calls it to continue a run in this process. A
    command line argparse refuses is a defect, since it was recorded. The
    recorded line keeps no root options, so a caller writing ``progress/1``
    events hands its ``progress`` over and the continued verb writes events
    beside it, under its own name (U963); otherwise the line's own form holds.
    """
    parser = build_parser()
    try:
        args = parser.parse_args(list(argv))
    except SystemExit as exc:
        raise CratekitError(
            Cause(
                reason="internal-error",
                message=(
                    f"the recorded command line {' '.join(argv)!r} no longer parses "
                    f"(status {exc.code!r}), so the run cannot be continued from it"
                ),
                remediation=Remediation(remedy=Remedy.REPORT_DEFECT),
                origin=("cli",),
            )
        ) from None
    entry = getattr(args, "_entry", None)
    if entry is None:
        raise CratekitError(
            Cause(
                reason="internal-error",
                message=f"the recorded command line {' '.join(argv)!r} names no verb",
                remediation=Remediation(remedy=Remedy.REPORT_DEFECT),
                origin=("cli",),
            )
        )
    from cratekit.cli import progress as progress_writer  # noqa: PLC0415 - see PROGRESS_JSON

    if progress is not None and progress.events:
        writer = progress.beside(entry.name)
    else:
        writer = progress_writer.writer_for(
            args.progress_format, stderr, verb=entry.name, as_json=args.output == "json"
        )
    return _dispatched(args, list(argv), entry, progress=writer)


#: The warning a run carries when the call ceiling stopped it but the verb
#: caught the park and answered normally (U193).
CALL_CEILING = provider_gate.CEILING

#: The write surfaces whose verbs may spend the hour's reserve (U278), read
#: off what each verb declares it writes.
RESERVE_WRITES: frozenset[str] = frozenset({"remote", "files"})


def spends_reserve(entry: Entry, args: argparse.Namespace) -> bool:
    """Whether this command may spend the hour's reserve (U278).

    A verb declaring a write to the account or to files, unless it runs a
    report. A verb with its own read mode narrows itself with
    ``provider_gate.reading``.
    """
    if getattr(args, "report", False):
        return False
    return bool(entry.writes & RESERVE_WRITES)


def _gate_settings() -> provider_gate.GateSettings | None:
    """The configured gate numbers, or None when the config cannot be loaded,
    and the gate refuses at its first call instead."""
    try:
        return provider_gate.GateSettings.from_config(config.load())
    except Exception:  # noqa: BLE001 - see the docstring, the gate is the backstop
        return None


def _without(tokens: Sequence[str], flags: tuple[str, ...]) -> list[str]:
    """The tokens with each of ``flags`` taken out, given apart or with ``=``."""
    kept: list[str] = []
    skip = False
    for token in tokens:
        if skip:
            skip = False
            continue
        if token in flags:
            skip = True
            continue
        if token.startswith(tuple(f"{flag}=" for flag in flags)):
            continue
        kept.append(token)
    return kept


def _without_calls(tokens: Sequence[str]) -> list[str]:
    """The tokens without ``--calls`` and ``--calls-per-hour``, so each is given once (U278)."""
    return _without(tokens, ("--calls", "--calls-per-hour"))


def _without_run(tokens: Sequence[str]) -> list[str]:
    """The command line with any ``--run`` taken out (U210)."""
    return _without(tokens, ("--run",))


def continue_command(argv: Sequence[str], entry: Entry, cause: Cause) -> str:
    """The exact command that continues a run the call ceiling stopped (U193).

    A parked job named on the cause is resumed, since running the verb again
    would queue a second one. Otherwise it is this command line with
    ``--calls`` raised, plus ``--run`` for a run the cause names (U210). A
    ``fresh`` cause drops the command line's own ``--run``, so the command
    starts anew or continues the run the cause names instead (U239).
    """
    detail = cause.detail or {}
    higher = str(detail.get("higher") or 2 * int(detail.get("ceiling") or 1))
    # The hour it needs goes beside the ceiling (U278), or a ``--calls`` above
    # the configured hour is refused.
    hour = detail.get("calls_per_hour")
    raised = ["--calls", higher, *(["--calls-per-hour", str(hour)] if hour else [])]
    job_id = detail.get("job_id")
    if job_id:
        return shlex.join(["crate", *raised, "job", "resume", str(job_id)])
    tokens = _without_run(argv) if detail.get("fresh") else list(argv)
    run_id = detail.get("run_id")
    named = any(token == "--run" or token.startswith("--run=") for token in tokens)
    run = ["--run", str(run_id)] if run_id and not named else []
    verb = _verb_argv(tokens, entry)
    if verb is None:
        return shlex.join(["crate", *run, *raised, *_without_calls(tokens)])
    lead = _without_calls(tokens[: len(tokens) - len(verb)])
    return shlex.join(["crate", *lead, *run, *raised, *verb])


def _with_continue(cause: Cause, argv: Sequence[str], entry: Entry) -> Cause:
    """The ceiling's cause with its first step naming the exact command."""
    command = continue_command(argv, entry, cause)
    steps = (
        f"continue with a higher ceiling for one run: {command}",
        *cause.remediation.steps[1:],
    )
    return dataclasses.replace(
        cause,
        remediation=dataclasses.replace(cause.remediation, steps=steps),
        detail={**dict(cause.detail or {}), "continue": command},
    )


def _with_run_continue(cause: Cause, state: gates.RunState) -> Cause:
    """A kept refusal's cause with its first step naming the command that continues the run.

    It replaces the first step, which says to run it again and would lose this
    run's answers.
    """
    command = gates.continue_command(state)
    steps = (
        f"wait a moment for the process to finish exiting, then continue this "
        f"run with its answers: {command}",
        *cause.remediation.steps[1:],
    )
    return dataclasses.replace(
        cause,
        remediation=dataclasses.replace(cause.remediation, steps=steps),
        detail={**dict(cause.detail or {}), "continue": command, "run_id": state.run_id},
    )


#: U1127. The verbs an attended pass drives after ``sync land``, whose start,
#: end and seconds join the pass's timing record: the landing's apply, the
#: visit's check, adopt and clear, the rotation, the pairs, the account's marks
#: and filing, the resort, and what left the account. ``sync land`` keeps its
#: own steps, and a test reads every verb the pass's skill names against this.
PASS_VERBS: frozenset[str] = frozenset({
    "intake.land", "analyze.check", "analyze.adopt", "inbox.analyzed", "inbox.rotate",
    "sync.pair", "sync.mark", "sync.twins", "organize", "route.resort", "sync.removed",
    "swipe.unlist", "swipe.unheart",
})
#: A verb that only hands a run on to the verb that owns it: ``run decide
#: --continue`` continues a landing or a pair run in its own process, so the
#: continued verb is timed as if run on its own.
HANDS_ON: frozenset[str] = frozenset({"run.decide"})


#: Index spans of a process list a nested boundary already reported (U1131).
_Spans = tuple[range, ...]


def _unsaid(items: Sequence[str], before: int, said: _Spans) -> list[str]:
    """The entries from ``before`` on that no nested boundary already reported."""
    return [
        item
        for index, item in enumerate(items)
        if index >= before and not any(index in span for span in said)
    ]


@dataclass(frozen=True, slots=True)
class _Marks:
    """Where each process count a boundary line reads stood, at one moment."""

    spend: provider_gate.Spend
    looked: tuple[int, int, tuple[str, ...]]
    unstored: int
    access_lost: int
    bound: int

    @classmethod
    def taken(cls) -> _Marks:
        return cls(
            spend=_provider_spend(),
            looked=_isrc_lookups(),
            unstored=_unstored(),
            access_lost=_access_lost_count(),
            bound=_bound_count(),
        )


@dataclass
class _Inside:
    """What a continuation nested inside one dispatch already reported (U1131).

    ``run decide --continue`` dispatches the continued verb inside its own
    dispatch, in this process, and both read the same process counts. The
    inner boundary says the continued verb's spend, lookups and keychain lines,
    and its envelope is the decide's answer; the outer one says only what
    happened outside the inner's span, so each is said once and a line is
    never dropped for reading like another. Only a dispatch opened under
    :func:`continuation` reports here: any other verb run inside a verb, whose
    answer the outer may keep or drop, leaves the outer's totals as they were.
    """

    spend: provider_gate.Spend = provider_gate.Spend()
    looked: tuple[int, int] = (0, 0)
    skipped: _Spans = ()
    unstored: _Spans = ()
    access_lost: _Spans = ()
    bound: _Spans = ()
    stop_said: bool = False

    def took(self, before: _Marks, after: _Marks, *, stop_said: bool) -> None:
        """A nested boundary ran from ``before`` to ``after`` and reported it all."""
        spent = after.spend.since(before.spend)
        self.spend = provider_gate.Spend(
            calls=self.spend.calls + spent.calls,
            rate_limited=self.spend.rate_limited + spent.rate_limited,
        )
        self.looked = (
            self.looked[0] + max(0, after.looked[0] - before.looked[0]),
            self.looked[1] + max(0, after.looked[1] - before.looked[1]),
        )
        self.skipped = (*self.skipped, range(len(before.looked[2]), len(after.looked[2])))
        self.unstored = (*self.unstored, range(before.unstored, after.unstored))
        self.access_lost = (*self.access_lost, range(before.access_lost, after.access_lost))
        self.bound = (*self.bound, range(before.bound, after.bound))
        self.stop_said = self.stop_said or stop_said


#: The open dispatch's record of what a continuation inside it reported, or None.
_INSIDE: contextvars.ContextVar[_Inside | None] = contextvars.ContextVar(
    "cratekit_cli_inside", default=None
)

#: Whether the next dispatch is a continuation whose envelope is its caller's answer.
_CONTINUING: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "cratekit_cli_continuing", default=False
)


@contextlib.contextmanager
def continuation():
    """Mark a dispatch made in the body as a continuation (U1131).

    For a caller that answers with the dispatched verb's envelope, warnings
    and all, as ``run decide --continue`` does: that verb's boundary lines are
    then said by it alone, and the caller's own boundary leaves them out.
    """
    token = _CONTINUING.set(True)
    try:
        yield
    finally:
        _CONTINUING.reset(token)


def _with_boundary_lines(envelope: Envelope, before: _Marks, inside: _Inside) -> Envelope:
    """The boundary's process lines, each counting what no nested dispatch said."""
    envelope = _with_provider_spend(envelope, before.spend, inside.spend)
    envelope = _with_isrc_lookups(envelope, before.looked, inside.looked, inside.skipped)
    envelope = _with_unstored(envelope, before.unstored, inside.unstored)
    envelope = _with_access_lost(envelope, before.access_lost, inside.access_lost)
    return _with_bound(envelope, before.bound, inside.bound)


def _dispatched(
    args: argparse.Namespace,
    argv: Sequence[str],
    entry: Entry,
    *,
    progress: Writer | None,
) -> Envelope:
    """Run one parsed verb inside one command's call ceiling scope (U193).

    Opened around every verb, so a new verb is under the ceiling unawares. A
    verb that caught the park and answered normally gets a warning, since its
    report covers reads never made.
    """
    before = _Marks.taken()
    inside = _Inside()
    continued = _CONTINUING.get()
    token = _INSIDE.set(inside)
    # A verb this one runs is a continuation only when it opens one itself.
    not_continuing = _CONTINUING.set(False)
    try:
        with provider_gate.command(
            getattr(args, "calls", None),
            calls_per_hour=getattr(args, "calls_per_hour", None),
            reserve=spends_reserve(entry, args),
        ) as scope, tag_write_log.verb(entry.name), pass_timings.dispatching(
            entry.name, HANDS_ON
        ) as clock:
            # U1103: every tag write the verb makes is logged under its name.
            envelope = _dispatched_in_scope(args, argv, entry, progress=progress)
    finally:
        _CONTINUING.reset(not_continuing)
        _INSIDE.reset(token)
    # After every branch, refusals included, since a failed run spends calls too.
    envelope = _with_boundary_lines(envelope, before, inside)
    outer = _INSIDE.get()
    # U1127: a verb an attended pass drives leaves its time on the pass's record.
    pass_timings.record_verb(
        clock, verb=entry.name, run_id=envelope.run_id, outcome=str(envelope.outcome),
        named=PASS_VERBS,
    )
    stopped = scope.stopped
    reported = envelope.cause is not None and envelope.cause.reason == (
        stopped.reason if stopped is not None else None
    )
    if stopped is not None and not reported and not inside.stop_said:
        if stopped.reason == CALL_CEILING:
            command = continue_command(argv, entry, stopped)
            then = f"Continue with: {command}"
        else:
            # The hour's line is continued by waiting (U278), so the cause's
            # first step is the instruction.
            steps = stopped.remediation.steps
            then = steps[0][:1].upper() + steps[0][1:] if steps else ""
        entry_warning = {
            "code": stopped.reason,
            "message": (
                f"{stopped.message}; what this run reports after that point was not "
                f"read from the provider. {then}"
            ),
        }
        envelope = dataclasses.replace(envelope, warnings=(*envelope.warnings, entry_warning))
    if continued and outer is not None:
        # A nested scope is the outer one (``provider_gate.command``), so this
        # stop is the outer's too, and said here it is said (U1131).
        outer.took(before, _Marks.taken(), stop_said=stopped is not None)
    return envelope


def _dispatched_in_scope(
    args: argparse.Namespace,
    argv: Sequence[str],
    entry: Entry,
    *,
    progress: Writer | None,
) -> Envelope:
    """Run one parsed verb and answer its envelope; every refusal is converted here.

    A refusal is answered under the RUN's verb, as an answer is, since a verb
    may hand its whole run to another (``intake playlist --as-pass``, U1184).
    """
    started = output.timestamp()
    state: gates.RunState | None = None

    try:
        stub = getattr(args, "_stub", None)
        if stub is not None:
            raise CratekitError(_stub_cause(entry, stub))

        supplied = gates.parse_decision_flags(args.decision)
        state = _run_state_for(entry, args)
        # A new run records its command line for ``run decide --continue`` (U168).
        if not args.run:
            state.argv = _verb_argv(argv, entry)
        blocked = gates.blocked_by(state, entry.name)
        if blocked is not None:
            raise CratekitError(blocked)
        # A ``--calls`` the hour cannot hold is refused before the verb runs,
        # never capped in silence (U278).
        if getattr(args, "calls", None) is not None:
            settings = _gate_settings()
            if settings is not None:
                over = provider_gate.over_the_line(settings)
                if over is not None:
                    raise CratekitError(over)

        context = Context(
            entry=entry,
            args=args,
            run=state,
            gate=gates.Gates(state=state, supplied=supplied, backup_ages=_backup_ages(entry)),
            started=started,
            progress=progress,
        )
        if progress is not None:
            progress.run_id = state.run_id
        envelope = args._handler(context)
        # A plain read an app polls keeps no record of a run that answered
        # (R-2353); its envelope still carries the run id.
        if entry.records_run:
            gates.save(state)
    except CratekitError as exc:
        cause = exc.cause
        ceiling_stop = cause.reason == provider_gate.CEILING
        if ceiling_stop:
            cause = _with_continue(cause, argv, entry)
        # The hour's line raised as a park is a park (U278); refused before the
        # verb ran, over ``--calls``, it stays a failure.
        from cratekit.core.jobs import Parked  # noqa: PLC0415 - the engine imports this package

        budget_stop = cause.reason == provider_gate.BUDGET and isinstance(exc, Parked)
        # A parked job is blocked but never resumable (R-290): ``resumable``
        # names the gate run, and a parked job continues through its own verb,
        # even when it parked on a gate code. The call ceiling is a park too
        # (U193), so the run is blocked, not failed.
        parked = isinstance(exc, JobBlocked) or ceiling_stop or budget_stop
        # A refusal that keeps its run (U211): saved with its answers, and the
        # cause names the command that continues it. Only the scan's own
        # refusal, by type, since a job carrying the same reason cannot be
        # continued by running the verb again.
        kept = (
            isinstance(exc, processes.AbsenceUnconfirmed)
            and cause.reason in gates.KEPT_RUN_REASONS
            and not parked
        )
        if kept and state is not None:
            cause = _with_run_continue(cause, state)
        resumable = (cause.code in gates.GATE_CODES or kept) and not parked
        # AN OFFER THE VERB WITHDREW BEFORE REFUSING STAYS WITHDRAWN (U1206), or
        # a window would keep offering an Approve that can only be refused.
        if state is not None and (resumable or state.withdrew):
            gates.save(state)
        if resumable or parked:
            outcome = Outcome.BLOCKED
        elif isinstance(exc, JobCancelled):
            outcome = Outcome.CANCELLED
        else:
            outcome = Outcome.FAILED
        envelope = output.from_cause(
            verb=state.verb if state is not None else entry.name,
            run_id=state.run_id if state is not None else output.new_run_id(),
            started=started,
            cause=cause,
            resumable=resumable,
            outcome=outcome,
        )
        if isinstance(exc, gates.DecisionRequired) and exc.warnings:
            # What the verb said of its own state at the stop (U1145), first.
            envelope = dataclasses.replace(
                envelope, warnings=(*exc.warnings, *envelope.warnings)
            )
        if state is not None and resumable:
            envelope = _with_sibling_runs(envelope, state)
    except config.ConfigError as exc:
        # Converted here, so a verb calling ``config.load()`` refuses with the
        # right code and remedy. Through the classification, because a config
        # this account cannot read is an access problem, not a file to repair.
        envelope = output.from_cause(
            verb=state.verb if state is not None else entry.name,
            run_id=state.run_id if state is not None else output.new_run_id(),
            started=started,
            cause=classified(
                Cause(
                    reason="config-unusable",
                    message=str(exc),
                    remediation=Remediation(remedy=Remedy(str(exc.remedy))),
                    origin=("cli",),
                    detail={"kind": type(exc).__name__},
                ),
                exc,
            ),
        )
    except SystemExit as exc:
        # A verb tried to exit the process; converted so status 2 keeps one meaning.
        envelope = output.from_cause(
            verb=state.verb if state is not None else entry.name,
            run_id=state.run_id if state is not None else output.new_run_id(),
            started=started,
            cause=Cause(
                reason="internal-error",
                message=f"a verb exited the process directly with status {exc.code!r}",
                remediation=Remediation(remedy=Remedy.REPORT_DEFECT),
                origin=("cli",),
            ),
        )
    except Exception as exc:  # noqa: BLE001 - the boundary converts everything
        envelope = output.from_cause(
            verb=state.verb if state is not None else entry.name,
            run_id=state.run_id if state is not None else output.new_run_id(),
            started=started,
            cause=_unhandled_cause(exc),
        )
    return envelope


def main(argv: list[str] | None = None) -> int:
    """Parse, dispatch, and return the process status.

    Returns rather than exits, so a test or the job engine gets an integer.
    """
    return run(sys.argv[1:] if argv is None else argv, stdout=sys.stdout, stderr=sys.stderr)


def run(argv: list[str], *, stdout, stderr) -> int:
    """The dispatcher, with its streams injected so a test drives the real path."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        # argparse owns status 2; --help and --version exit 0 and pass through.
        return int(exc.code or 0)

    entry = getattr(args, "_entry", None)
    if entry is None:
        parser.print_help(file=stdout)
        return int(ExitCode.OK)
    # U1130: the provider client's own records never reach the terminal.
    client_log.quiet()
    logged_before = client_log.mark()

    as_json = args.output == "json"
    from cratekit.cli import progress as progress_writer  # noqa: PLC0415 - see PROGRESS_JSON

    progress = progress_writer.writer_for(
        args.progress_format, stderr, verb=entry.name, as_json=as_json
    )
    envelope = _with_client_log(
        _dispatched(args, argv, entry, progress=progress), logged_before
    )
    if progress is not None:
        progress.end(run_id=envelope.run_id, exit_code=int(envelope.exit_code))
    _emit(envelope, as_json=as_json, stdout=stdout, stderr=stderr)
    return int(envelope.exit_code)


def _with_client_log(envelope: Envelope, before: int) -> Envelope:
    """The envelope with what the provider client logged as an error during the run (U1130).

    The client's records never reach the terminal (``client_log.quiet``); one
    at error level or above is named here so nothing diagnostic is lost, on a
    run that exits OK too, since the client logs an outage it folds into an
    answer a verb reads as not found. A run the client logged no error in is
    unchanged.
    """
    texts, beyond = client_log.kept(before)
    if not texts and not beyond:
        return envelope
    if texts:
        message = "the streaming provider's client logged: " + "; ".join(texts)
        message += f"; and {beyond} more record(s)" if beyond else ""
    else:
        message = f"the streaming provider's client logged {beyond} error record(s), too many to keep"
    entry = {"code": PROVIDER_CLIENT_LOG, "message": message}
    return dataclasses.replace(envelope, warnings=(*envelope.warnings, entry))


if __name__ == "__main__":  # pragma: no cover - exercised by the console script
    raise SystemExit(main())
