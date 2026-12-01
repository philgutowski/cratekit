"""Doctor's checks of the keychain, the credentials, the binaries and the adapter contract."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from cratekit import acquire
from cratekit.acquire import adapter as adapter_contract
from cratekit.acquire import catalogue_api
from cratekit.cli.doctor_model import Finding, Status, _Inputs, _unchecked
from cratekit.core import (
    binaries,
    secrets,
)
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import Remedy
from cratekit.tagging import searchers


def _check_keychain(inputs: _Inputs) -> Finding:
    key, title = "keychain.reachable", "OS keychain"
    if inputs.probes.keychain_available():
        return Finding(
            key=key,
            title=title,
            status=Status.OK,
            detail="a keychain backend that can store a credential is available",
        )
    # The environment fallback this message names is honoured: a headless
    # machine that opted in and set every variable is a documented setup.
    needed = _required_credentials(inputs)
    supplied = [name for name in needed if inputs.probes.environment_credential(name)]
    if needed and len(supplied) == len(needed):
        return Finding(
            key=key,
            title=title,
            status=Status.INFO,
            detail=(
                f"no keychain backend resolves here and every credential this "
                f"profile needs is supplied by the opted-in environment fallback "
                f"({', '.join(needed)}). Nothing can be RECORDED until a backend "
                f"is installed, which is what {secrets.ENV_ALLOW_ENV_CREDENTIALS} "
                f"is for"
            ),
        )
    outstanding = [name for name in needed if name not in supplied]
    return Finding(
        key=key,
        title=title,
        status=Status.FAIL,
        detail=(
            "no keychain backend resolves on this machine. Credentials are never "
            "written to a plain file, so this installation cannot hold one until a "
            "backend is installed or the environment fallback is opted into by name"
            + (
                f". The fallback is supplying {', '.join(supplied)} and not "
                f"{', '.join(outstanding)}"
                if supplied
                else ""
            )
        ),
        remedy=Remedy.INSTALL_KEYCHAIN_BACKEND,
    )


#: The key of the per program keychain check (U1013).
APPROVAL_CHECK = "keychain.approval"

#: Each answer in words, in the order a finding lists them.
_ACCESS_WORDS: Mapping[secrets.Access, str] = MappingProxyType(
    {
        secrets.Access.NEEDS_APPROVAL: "needs approval for this program",
        secrets.Access.DENIED: "denied to this program",
        secrets.Access.UNREADABLE: "could not be read",
        secrets.Access.ABSENT: "recorded here and absent from the keychain",
        secrets.Access.READABLE: "readable",
    }
)


def _check_keychain_approval(inputs: _Inputs) -> Finding:
    """Whether this program reads each recorded item with no prompt (U1013).

    Each item is read with interaction not allowed, so the check never raises
    a prompt and never shows a value. An item macOS would ask about fails,
    since an unattended run stops on it; the remedy is the allow command.
    """
    key, title = APPROVAL_CHECK, "keychain items this program may read"
    answers = inputs.probes.keychain_access()
    if answers is None:
        return Finding(
            key=key, title=title, status=Status.INFO,
            detail=(
                "not asserted: this keychain backend keeps no list of the programs "
                "allowed to read an item, so no read here waits on a prompt"
            ),
        )
    program = secrets.interpreter()
    if not answers:
        return Finding(
            key=key, title=title, status=Status.OK,
            detail=f"no credential is recorded, so {program} has nothing to be allowed",
        )
    parts = []
    for access, words in _ACCESS_WORDS.items():
        names = sorted(name for name, answer in answers.items() if answer is access)
        if names:
            parts.append(f"{words}: {', '.join(names)}")
    detail = f"read by {program} with no prompt allowed; " + "; ".join(parts)
    waiting = (secrets.Access.NEEDS_APPROVAL, secrets.Access.DENIED)
    if any(answer in waiting for answer in answers.values()):
        return Finding(
            key=key, title=title, status=Status.FAIL,
            detail=(
                f"{detail}. An unattended run stops on such an item; at the Mac, "
                f"run {secrets.allow_command()} and answer Always Allow"
            ),
            remedy=Remedy.ALLOW_KEYCHAIN_ACCESS,
        )
    if all(answer is secrets.Access.READABLE for answer in answers.values()):
        return Finding(key=key, title=title, status=Status.OK, detail=detail)
    return Finding(key=key, title=title, status=Status.INFO, detail=detail)


#: Which stored credentials each check key asks about, declared because the
#: grouping is a decision (recognition needs both values). A test asserts every
#: ``secrets.Credential`` appears exactly once, so none goes unchecked (P3, P4).
CREDENTIALS_BY_CHECK: Mapping[str, tuple[secrets.Credential, ...]] = MappingProxyType(
    {
        # Declared by no verb, so it reports and never fails; the verbs that
        # spend it are in ``_SPENT_WHEN_ASKED`` (U176).
        "credential.bandcamp": (secrets.Credential.BANDCAMP_SESSION,),
        # Never fails: without it catalogue lookups go to the account (U205).
        "credential.catalogue": catalogue_api.CREDENTIALS,
        # Only the Cyanite trial script spends it, so it never fails (U245).
        "credential.cyanite": (secrets.Credential.CYANITE_KEY,),
        # Never fails: without it the tagging verbs skip Discogs (U244).
        "credential.discogs": (secrets.Credential.DISCOGS_TOKEN,),
        "credential.provider": (secrets.Credential.PROVIDER_SESSION,),
        "credential.recognition": (
            secrets.Credential.IDENTIFY_KEY,
            secrets.Credential.IDENTIFY_SIGNING_KEY,
        ),
    }
)


#: The remediation for each credential group, kept apart because a session is
#: obtained by authorising and a key by copying it from an account page.
_CREDENTIAL_REMEDY: Mapping[str, Remedy] = MappingProxyType(
    {
        "credential.bandcamp": Remedy.AUTHENTICATE_PROVIDER,
        "credential.catalogue": Remedy.SET_CREDENTIAL,
        "credential.cyanite": Remedy.SET_CREDENTIAL,
        "credential.discogs": Remedy.SET_CREDENTIAL,
        "credential.provider": Remedy.AUTHENTICATE_PROVIDER,
        "credential.recognition": Remedy.SET_CREDENTIAL,
    }
)


#: Credentials no verb declares and the verbs that spend one when asked, named
#: in the finding since "no verb needs it" would be false.
_SPENT_WHEN_ASKED: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {"credential.bandcamp": ("acquire bandcamp", "acquire bandcamp-fetch")}
)


#: Credentials only a trial script spends, and that script, named in the
#: finding so the credential's purpose is clear (U245).
_SPENT_BY_TRIAL: Mapping[str, str] = MappingProxyType(
    {"credential.cyanite": "the Cyanite trial, scripts/cyanite_trial.py"}
)


#: Credentials no verb needs and the verbs that spend one when present (U244).
#: Never a failure; setup offers it whenever one of those verbs is on.
OFFERED_WHEN_SPENT: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {"credential.discogs": ("tag.folder", "tag.retag", "tag.suggest")}
)


def _required_credentials(inputs: _Inputs) -> tuple[str, ...]:
    """Every credential name some verb this profile switches on will spend.

    Derived as the per credential checks derive it, so the two cannot disagree.
    """
    return tuple(
        str(name)
        for check, names in sorted(CREDENTIALS_BY_CHECK.items())
        if inputs.required(check)
        for name in names
    )


def _gate_counts(inputs: _Inputs) -> str:
    """What the provider gate has counted under each identity, as one clause.

    An unreadable state file is said, never shown as nothing spent.
    """
    spent = inputs.probes.provider_spend()
    if spent is None:
        return (
            "the provider gate's state file could not be read, so how many calls "
            "each identity made is not known"
        )
    limited = (
        f", of which {spent.account_rate_limited} and {spent.app_rate_limited} were "
        f"answered with a rate limit"
        if spent.rate_limited
        else ""
    )
    return (
        f"the provider gate has counted {spent.account_calls} calls on the account and "
        f"{spent.app_calls} under Cratekit's app credentials{limited}"
    )


def _check_catalogue(key: str, inputs: _Inputs) -> Finding:
    """Where catalogue lookups go, and what each identity has spent (U205).

    Never a failure, since without the app every lookup goes to the account.
    One value of two is not set up, since one alone cannot ask for a token.
    """
    names = CREDENTIALS_BY_CHECK[key]
    title = "credentials for the catalogue app"
    missing = [str(n) for n in names if not inputs.probes.credential_recorded(str(n))]
    counts = _gate_counts(inputs)
    if not missing:
        return Finding(
            key=key,
            title=title,
            status=Status.OK,
            detail=(
                # Doctor never reads a value, so this says recorded, not usable.
                f"recorded in this installation: {', '.join(str(n) for n in names)}. "
                f"ISRC lookups and track reads go under Cratekit's app credentials "
                f"whenever the keychain gives both values, and a run that finds one "
                f"missing says so and asks the account; the label crawl and every "
                f"read or write of the account's own things stay on the account "
                f"session; {counts}"
            ),
        )
    return Finding(
        key=key,
        title=title,
        status=Status.INFO,
        detail=(
            f"not recorded ({', '.join(missing)}), so catalogue lookups go to the "
            f"account session, beside its playlists, hearts and downloads"
            + (
                ", since one value without the other cannot ask for a token"
                if len(missing) < len(names)
                else ""
            )
            + f"; {counts}. To move them: {catalogue_api.LOGIN_STEPS}"
        ),
    )


#: The key of the account binding's check (U976).
BINDING_CHECK = "account.binding"


def _check_account_binding(inputs: _Inputs) -> Finding:
    """The streaming account this library is bound to, and whether the stored
    session last signed in as it (U976).

    No provider call: the session's account is the one the last account open
    saw, cleared when a session is recorded again. An unbound library is a
    note, since its first account open binds it; a recorded account the stored
    session did not sign in as fails, since every account verb refuses there.
    """
    # Imported here, so doctor's help loads only what the doctor itself imports.
    from cratekit.acquire import account_binding  # noqa: PLC0415

    key, title = BINDING_CHECK, "the library's streaming account"
    if inputs.cfg is None:
        return _unchecked(key, title)
    place = account_binding.where(inputs.cfg)
    if not account_binding.library_present(place):
        # Not "unbound": a record on a library that is not there reads as absent.
        return Finding(
            key=key, title=title, status=Status.INFO,
            detail=(
                f"not asserted: this library's music folder {place.music} is not there, "
                f"so whether it is bound to a streaming account was not read. The volume "
                f"is reported by its own checks"
            ),
        )
    try:
        recorded = account_binding.read(place.record)
    except CratekitError as exc:
        return Finding(
            key=key, title=title, status=Status.FAIL, detail=exc.cause.message,
            remedy=exc.cause.remediation.remedy or Remedy.REPORT_DEFECT,
        )
    account, known = account_binding.seen()
    if recorded is None:
        said = (
            f"; the stored session last signed in as the {account_binding.PROVIDER} "
            f"account {account}, which the first account verb will bind"
            if known and account is not None
            else ""
        )
        return Finding(
            key=key, title=title, status=Status.INFO,
            detail=(
                f"not yet bound to a streaming account; the first verb that opens the "
                f"account binds it to the account the stored session signs in as{said}"
            ),
        )
    bound = f"bound to the {recorded.provider} account {recorded.account}"
    if not known:
        return Finding(
            key=key, title=title, status=Status.INFO,
            detail=(
                f"{bound}; the stored session has not signed in since it was recorded, "
                f"so the next account verb checks it"
            ),
        )
    if account == recorded.account and recorded.provider == account_binding.PROVIDER:
        return Finding(
            key=key, title=title, status=Status.OK,
            detail=f"{bound}, the account the stored session last signed in as",
        )
    other = (
        f"the account {account}" if account is not None else "a session that did not say which"
    )
    return Finding(
        key=key, title=title, status=Status.FAIL,
        detail=(
            f"{bound}, and the stored session last signed in as {other}, so every verb "
            f"that opens the account refuses; {account_binding.LOGIN_STEP}"
        ),
        remedy=Remedy.REAUTHENTICATE_PROVIDER,
    )


def _check_credential(key: str, inputs: _Inputs) -> Finding:
    if key == "credential.catalogue":
        return _check_catalogue(key, inputs)
    names = CREDENTIALS_BY_CHECK[key]
    title = f"credentials for {key.split('.', 1)[1]}"
    missing = [str(n) for n in names if not inputs.probes.credential_recorded(str(n))]
    if not missing:
        return Finding(
            key=key,
            title=title,
            status=Status.OK,
            detail=f"recorded: {', '.join(str(n) for n in names)}",
        )
    if not inputs.required(key) and key in OFFERED_WHEN_SPENT:
        verbs = ", ".join("crate " + verb.replace(".", " ") for verb in OFFERED_WHEN_SPENT[key])
        return Finding(
            key=key,
            title=title,
            status=Status.INFO,
            detail=(
                f"not recorded ({', '.join(missing)}); {verbs} "
                f"ask Discogs only with it, and without it record Discogs as not "
                f"asked and leave those files askable. To record it: "
                f"{searchers.DISCOGS_LOGIN_STEPS}"
            ),
        )
    if not inputs.required(key) and key in _SPENT_BY_TRIAL:
        return Finding(
            key=key,
            title=title,
            status=Status.INFO,
            detail=(
                f"not recorded ({', '.join(missing)}); no verb uses it, only "
                f"{_SPENT_BY_TRIAL[key]}, which refuses without it naming crate login"
            ),
        )
    if not inputs.required(key):
        spenders = _SPENT_WHEN_ASKED.get(key)
        return Finding(
            key=key,
            title=title,
            status=Status.INFO,
            detail=(
                f"not recorded ({', '.join(missing)}); only "
                f"{' and '.join(f'crate {verb}' for verb in spenders)} use it, and "
                f"each refuses without it naming crate login"
                if spenders
                else f"not recorded ({', '.join(missing)}), and no verb this profile "
                f"switches on needs it"
            ),
        )
    return Finding(
        key=key,
        title=title,
        status=Status.FAIL,
        detail=(
            f"not recorded ({', '.join(missing)}), and this profile switches on a "
            f"verb that spends it. Recording it before the run is the difference "
            f"between a refusal now and a refusal after the first paid call"
        ),
        remedy=_CREDENTIAL_REMEDY[key],
    )


#: Every external binary this product shells out to, derived from the binaries
#: module's tables so a binary added there is probed here at once (P3).
BINARY_NAMES: tuple[str, ...] = (
    *binaries.INSTALLABLE_BINARIES,
    *sorted(binaries.PLATFORM_BINARIES),
)


def _check_binary(key: str, inputs: _Inputs) -> Finding:
    name = key.split(".", 1)[1]
    title = f"external binary {name}"
    found = inputs.probes.find_binary(name)
    if found:
        return Finding(key=key, title=title, status=Status.OK, detail=found)
    override = binaries.env_var(name)
    broken = inputs.probes.binary_override_problem(name)
    if broken is not None:
        # A set override that is not an executable is its own failure, since
        # ``find`` never falls through to PATH while it is set.
        return Finding(
            key=key,
            title=title,
            status=Status.FAIL if inputs.required(key) else Status.INFO,
            detail=(
                f"{override} is set to {broken!r}, which is not an executable "
                f"file. Nothing falls through to PATH while it is set, because "
                f"silently running a different binary than the one you named is "
                f"worse than finding none"
            ),
            remedy=Remedy.FIX_BINARY_OVERRIDE,
        )
    if name in binaries.PLATFORM_BINARIES:
        return Finding(
            key=key,
            title=title,
            status=Status.FAIL if inputs.required(key) else Status.INFO,
            detail=(
                f"{name} is provided by the operating system and was not found. "
                f"There is nothing to install; its absence means this is not the "
                f"platform it ships with"
            ),
            remedy=Remedy.UNSUPPORTED_PLATFORM if inputs.required(key) else None,
        )
    hint = binaries.install_hint(name)
    source = (
        f"{hint.manager} package {', '.join(hint.packages)}"
        if hint is not None
        else "no packaged source is known for this platform"
    )
    if not inputs.required(key):
        return Finding(
            key=key,
            title=title,
            status=Status.INFO,
            detail=(
                f"not found, and no verb this profile switches on declares it "
                f"({source}; override with {override})"
            ),
        )
    return Finding(
        key=key,
        title=title,
        status=Status.FAIL,
        detail=(
            f"not found on PATH or in the launcher fallback directories, and this "
            f"profile switches on verbs that shell out to it, "
            f"{', '.join(inputs.requiring(key))} ({source}; override with {override})"
        ),
        remedy=(
            Remedy.INSTALL_BINARY if hint is not None
            else Remedy.INSTALL_BINARY_SOURCE_UNKNOWN
        ),
    )


def contract_members(protocol: type = adapter_contract.AcquisitionAdapter) -> tuple[str, ...]:
    """The public members the acquisition protocol declares, derived from it.

    Derived so an adapter is measured against the whole contract, including a
    member added later (P4).
    """
    annotated = set(protocol.__annotations__)
    methods = {
        name
        for name, value in vars(protocol).items()
        if not name.startswith("_") and callable(value)
    }
    return tuple(sorted(annotated | methods))


def _check_adapter(inputs: _Inputs) -> Finding:
    key, title = "adapter.contract", "acquisition adapter"
    if inputs.cfg is None:
        return _unchecked(key, title)
    name = inputs.cfg.acquisition.adapter
    try:
        loaded = acquire.load(name)
    except adapter_contract.UnknownAdapter as exc:
        return Finding(
            key=key,
            title=title,
            status=Status.FAIL,
            detail=str(exc),
            remedy=Remedy.CHOOSE_KNOWN_ADAPTER,
        )
    except ImportError as exc:
        return Finding(
            key=key,
            title=title,
            status=Status.FAIL,
            detail=(
                f"the adapter {name!r} is registered and its tool is not installed "
                f"here: {exc}. R9's whole point is that acquisition survives one "
                f"tool breaking, and the alternatives are "
                f"{', '.join(acquire.alternatives_to(name)) or 'none'}"
            ),
            remedy=Remedy.INSTALL_ADAPTER,
        )
    required = contract_members()
    absent = [member for member in required if not hasattr(loaded, member)]
    if absent:
        return Finding(
            key=key,
            title=title,
            status=Status.FAIL,
            detail=(
                f"the adapter {name!r} resolves to {loaded.__qualname__}, which does "
                f"not satisfy the acquisition contract: missing {', '.join(absent)}"
            ),
            remedy=Remedy.SWITCH_ADAPTER,
        )
    # Read directly, since the membership check proved it is there; a default
    # would misreport a missing name as a mismatch.
    declared = loaded.name
    if declared != name:
        return Finding(
            key=key,
            title=title,
            status=Status.FAIL,
            detail=(
                f"acquisition.adapter names {name!r} and the resolved class calls "
                f"itself {declared!r}. The name is the identifier configuration "
                f"records and every result is reported under, so the two "
                f"disagreeing means a run reports work against an adapter nobody "
                f"selected"
            ),
            remedy=Remedy.SWITCH_ADAPTER,
        )
    return Finding(
        key=key,
        title=title,
        status=Status.OK,
        detail=(
            f"{name!r} resolves to {loaded.__qualname__} and satisfies the "
            f"contract ({', '.join(required)})"
        ),
    )
