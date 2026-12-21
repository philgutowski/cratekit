"""U1013: a save keeps every program a keychain item allows, and nobody waits on a prompt.

The cloud has no macOS keychain, so these drive ``core.secrets`` against a
double at the Security call boundary that keeps an access list per item, as
macOS does. The Mac proves the real calls at an attended sitting.
"""

from __future__ import annotations

import ctypes
import dataclasses
import json
import sys
import types

import keyring
import pytest

from cratekit.acquire import provider_session
from cratekit.cli import doctor, sync_night
from cratekit.cli.doctor_model import _Inputs
from cratekit.core import keychain_mac, secrets
from cratekit.core.exit_codes import ExitCode, Remedy
from tests import doctor_machines
from tests import test_sync_night as night
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_sync_land import _refused

#: The night suite's library and clock, bound here as this module's fixtures.
plain = night.plain
at_night = night.at_night

#: The real seam chooser, kept before the autouse fixture switches it off.
REAL_SECURITY = secrets._security

SESSION = str(secrets.Credential.PROVIDER_SESSION)
#: A value that must never appear in anything printed, logged or raised.
CANARY = "canary-7f3a-never-printed"


class FakeSecurity:
    """The Security calls on items that each keep a list of allowed programs.

    ``program`` is the interpreter making the calls. A read or save by a
    program not on the list refuses when interaction is not allowed; with it
    allowed, ``answer`` is the person's: Always Allow adds the program.

    Any data change leaves the writer alone on the list, as A251 measured on
    the Mac: with no access object at sitting 116 (U1054), and with one naming
    ``programs`` at sitting 118, where each program also raised a password
    dialog, counted in ``dialogs``, with interaction not allowed (U1061). An
    add naming ``programs`` trusts exactly those. ``access_status``, when set,
    is the keychain refusing an add's access object, and ``add_status`` any
    add. A ``locked`` keychain refuses an add or an update with interaction
    not allowed and otherwise raises its unlock dialog, counted in
    ``dialogs``; its reads are answered as before (U1165).
    """

    def __init__(self, program: str = "night") -> None:
        self.program = program
        self.answer = "always-allow"
        self.items: dict[str, dict] = {}
        self.calls: list[tuple[str, str, bool | None]] = []
        self.status: int | None = None
        self.access_status: int | None = None
        self.add_status: int | None = None
        self.locked = False
        self.dialogs = 0

    def hold(self, name: str, value: str, *allowed: str) -> None:
        self.items[name] = {"value": value, "allowed": set(allowed)}

    def _admit(self, item: dict, interaction: bool) -> int:
        if self.program in item["allowed"]:
            return keychain_mac.OK
        if not interaction:
            return keychain_mac.INTERACTION_NOT_ALLOWED
        if self.answer != "always-allow":
            return keychain_mac.USER_CANCELED
        item["allowed"].add(self.program)
        return keychain_mac.OK

    def read(self, service, account, *, interaction):
        self.calls.append(("read", account, interaction))
        item = self.items.get(account)
        if item is None:
            return keychain_mac.ITEM_NOT_FOUND, None
        status = self._admit(item, interaction)
        return (status, item["value"]) if status == keychain_mac.OK else (status, None)

    def update(self, service, account, value, *, interaction, programs=()):
        self.calls.append(("update", account, interaction))
        self.saved_with = tuple(programs)
        if self.status is not None:
            return self.status
        item = self.items.get(account)
        if item is None:
            return keychain_mac.ITEM_NOT_FOUND
        if self.locked:
            if not interaction:
                return keychain_mac.INTERACTION_NOT_ALLOWED
            self.dialogs += 1
        # The Mac asked for the login password once per program, unattended too.
        self.dialogs += len(programs)
        status = self._admit(item, interaction)
        if status == keychain_mac.OK:
            item["value"] = value
            item["allowed"] = {self.program}
        return status

    def add(self, service, account, value, *, programs=(), interaction=True):
        self.calls.append(("add", account, interaction))
        self.saved_with = tuple(programs)
        # As on the Mac, an access object is refused before the add meets the lock.
        if programs and self.access_status is not None:
            return self.access_status
        if self.locked:
            if not interaction:
                return keychain_mac.INTERACTION_NOT_ALLOWED
            self.dialogs += 1
        if self.add_status is not None:
            return self.add_status
        self.items[account] = {"value": value, "allowed": set(programs) or {self.program}}
        return keychain_mac.OK


@pytest.fixture
def mac(monkeypatch) -> FakeSecurity:
    """The macOS seam bound to the double, run unattended unless a test says otherwise."""
    fake = FakeSecurity()
    monkeypatch.setattr(secrets, "_security", lambda: fake)
    # The interpreters are names, never paths; each is taken as on disk.
    monkeypatch.setattr(secrets, "_on_disk", lambda program: True)
    monkeypatch.setattr(secrets, "interpreter", lambda: fake.program)
    monkeypatch.setattr(secrets, "attended", lambda: False)
    return fake


def _index(*names: str) -> None:
    secrets._index_write(names)


def test_a_retired_key_left_in_the_index_and_keychain_is_never_read_listed_or_removed(mac):
    """U1070: a cyanite-key recorded before the trial was retired stops no approval."""
    mac.hold(SESSION, "live", "night")
    mac.hold("cyanite-key", "old", "elsewhere")
    _index(SESSION, "cyanite-key")

    assert secrets.access(interaction=False) == {SESSION: secrets.Access.READABLE}
    assert secrets.recorded() == {SESSION}
    assert [call[1] for call in mac.calls] == [SESSION]
    assert secrets._index_read() == {SESSION, "cyanite-key"}, "the index is left as it was"
    assert "cyanite-key" in mac.items, "nothing deletes a keychain item"


@pytest.mark.parametrize("retired", ["catalogue-app-id", "catalogue-app-key"])
def test_a_retired_app_credential_left_in_the_index_and_keychain_is_never_read_or_removed(
    mac, retired
):
    """U1071: the app credentials' pair, recorded before the lookups were retired."""
    mac.hold(SESSION, "live", "night")
    mac.hold(retired, "old", "elsewhere")
    _index(SESSION, retired)

    assert secrets.access(interaction=False) == {SESSION: secrets.Access.READABLE}
    assert secrets.recorded() == {SESSION}
    assert [call[1] for call in mac.calls] == [SESSION]
    assert secrets._index_read() == {SESSION, retired}, "the index is left as it was"
    assert retired in mac.items, "nothing deletes a keychain item"


# The save


def test_saving_an_existing_item_others_read_unattended_keeps_every_program_it_allows(mac):
    """U1061: the item is left as it was rather than changed for its writer alone."""
    mac.hold(SESSION, json.dumps({"expiry": "old"}), "night", "installed", "checkout")
    _index(SESSION)
    for program in ("installed", "checkout"):
        secrets.approve(program)

    with pytest.raises(secrets.KeychainSaveHeld):
        secrets.set_json(SESSION, {"expiry": "new"})

    assert mac.items[SESSION]["allowed"] == {"night", "installed", "checkout"}
    assert secrets.get_json(SESSION) == {"expiry": "old"}
    assert all(call[0] not in ("add", "update") for call in mac.calls)


def test_a_first_save_adds_the_item_and_records_its_name(mac):
    secrets.set(SESSION, "first")

    assert mac.items[SESSION] == {"value": "first", "allowed": {"night"}}
    assert [call[0] for call in mac.calls] == ["read", "add", "read"]
    assert secrets.exists(SESSION)


def test_a_save_the_keychain_will_not_make_in_place_is_refused_and_never_deleted(mac):
    mac.hold(SESSION, "old", "night", "installed")
    mac.status = -25299  # errSecDuplicateItem, a status the policy has no answer for

    with pytest.raises(secrets.CredentialBackendUnavailable) as raised:
        secrets.set(SESSION, "new")

    assert "Security status -25299" in str(raised.value)
    assert mac.items[SESSION] == {"value": "old", "allowed": {"night", "installed"}}
    # One update, never an add and never a second try (U1061).
    assert [call[0] for call in mac.calls] == ["read", "update"]


def test_an_unattended_save_this_program_may_not_make_stops_and_changes_nothing(mac):
    mac.hold(SESSION, "old", "installed")

    with pytest.raises(secrets.KeychainApprovalNeeded) as raised:
        secrets.set(SESSION, CANARY)

    assert raised.value.cause.reason == secrets.APPROVAL_NEEDED
    assert raised.value.cause.detail["action"] == "save"
    assert mac.items[SESSION]["value"] == "old"
    assert not secrets.exists(SESSION)


# The read


def test_an_unattended_read_of_an_item_not_allowing_this_program_stops_at_once(mac):
    mac.hold(SESSION, CANARY, "installed")

    with pytest.raises(secrets.KeychainApprovalNeeded) as raised:
        secrets.get(SESSION)

    cause = raised.value.cause
    assert cause.reason == secrets.APPROVAL_NEEDED
    assert int(cause.code) == int(ExitCode.PRECONDITION)
    assert cause.remediation.remedy is Remedy.ALLOW_KEYCHAIN_ACCESS
    assert cause.detail == {
        "credential": SESSION, "interpreter": secrets.interpreter(), "action": "read",
    }
    assert SESSION in cause.message and secrets.interpreter() in cause.message
    assert "keychain allow" in cause.remediation.steps[0]
    assert mac.calls == [("read", SESSION, False)]
    assert "canary" not in repr(cause)


def test_the_unattended_refusal_is_not_turned_into_authenticate_again(mac, monkeypatch):
    """No provider client is made: the read refuses before one could be."""
    mac.hold(SESSION, CANARY, "installed")
    made = []
    monkeypatch.setattr(provider_session, "sweep_orphans", lambda: made.append("swept"))

    with pytest.raises(secrets.KeychainApprovalNeeded):
        with provider_session.materialised_session():
            made.append("opened")

    assert made == []


def test_an_attended_read_lets_macos_ask_and_reads_the_value(mac, monkeypatch):
    monkeypatch.setattr(secrets, "attended", lambda: True)
    mac.hold(SESSION, "value", "installed")

    assert secrets.get(SESSION) == "value"
    # Then this Python's own copy, never asking (U1165).
    assert mac.calls == [("read", SESSION, True), ("read", secrets._own_name(SESSION), False)]


def test_an_absent_item_is_a_missing_credential(mac):
    with pytest.raises(secrets.CredentialMissing):
        secrets.get(SESSION)


def test_an_unknown_read_status_is_the_keychain_unavailable(mac, monkeypatch):
    monkeypatch.setattr(mac, "read", lambda *a, **k: (-25291, None))

    with pytest.raises(secrets.CredentialBackendUnavailable) as raised:
        secrets.get(SESSION)

    assert "Security status -25291" in str(raised.value)
    assert "Nothing was changed" in str(raised.value)


def test_an_attended_read_the_person_denies_says_deny_not_install_a_backend(mac, monkeypatch):
    monkeypatch.setattr(secrets, "attended", lambda: True)
    mac.answer = "deny"
    mac.hold(SESSION, CANARY, "installed")

    with pytest.raises(secrets.CredentialBackendUnavailable) as raised:
        secrets.get(SESSION)

    assert "answered Deny" in str(raised.value) and "canary" not in str(raised.value)


def test_a_seam_that_raises_is_the_typed_keychain_refusal(mac, monkeypatch):
    def _broken(*_a, **_k):
        raise UnicodeDecodeError("utf-8", b"", 0, 1, "bad")

    monkeypatch.setattr(mac, "read", _broken)
    with pytest.raises(secrets.CredentialBackendUnavailable):
        secrets.get(SESSION)
    _index(SESSION)
    assert secrets.access(interaction=False) == {SESSION: secrets.Access.UNREADABLE}


def test_off_the_macos_backend_keyring_is_used_as_before(_isolate_keychain):
    secrets.set(SESSION, "plain")

    assert _isolate_keychain[(secrets.SERVICE, SESSION)] == "plain"
    assert secrets.access(interaction=False) is None


def test_the_seam_is_chosen_only_for_keyrings_macos_backend(monkeypatch):
    from keyring.backends import fail, macOS

    monkeypatch.setattr(keychain_mac, "MacSecurity", lambda: "the seam")
    monkeypatch.setattr(secrets.keyring, "get_keyring", lambda: fail.Keyring())
    assert REAL_SECURITY() is None
    monkeypatch.setattr(secrets.keyring, "get_keyring", lambda: macOS.Keyring())
    assert REAL_SECURITY() == "the seam"


def test_a_seam_that_cannot_load_leaves_keyring_in_charge(monkeypatch):
    from keyring.backends import macOS

    def _no_framework():
        raise OSError("no Security framework")

    monkeypatch.setattr(keychain_mac, "MacSecurity", _no_framework)
    monkeypatch.setattr(secrets.keyring, "get_keyring", lambda: macOS.Keyring())
    assert REAL_SECURITY() is None


# The night


def test_the_nights_line_and_last_carry_the_cause_and_the_allow_command(plain, mac, monkeypatch):
    mac.hold(SESSION, CANARY, "installed")
    with pytest.raises(secrets.KeychainApprovalNeeded) as raised:
        secrets.get(SESSION)
    cause = raised.value.cause
    land = {"checks": [], "summary": {"pass_run": "pass-1"}}
    cause = dataclasses.replace(cause, detail={**cause.detail, "sync_land": land})
    night._standing(monkeypatch, _refused(cause))

    drive(["sync", "night"])

    record = night._status()
    assert record["outcome"] == sync_night.STOPPED
    assert record["reason"] == secrets.APPROVAL_NEEDED
    assert f"stopped, {secrets.APPROVAL_NEEDED}" in record["line"]
    assert record["line"].endswith(f"run {secrets.allow_command()} and answer Always Allow "
                                   f"for each item it asks about")
    last = exited(drive(["sync", "night", "--last"]))
    assert secrets.APPROVAL_NEEDED in last["data"]["summary"]["night"]["line"]
    assert secrets.APPROVAL_NEEDED in night._doctor_row(plain).detail
    assert "canary" not in str(record) and "canary" not in str(last)


# Doctor


def _approval_row(**probes) -> doctor.Finding:
    inputs = _Inputs(None, None, doctor_machines.green(**probes))
    (check,) = [c for c in doctor.CHECKS if c.key == "keychain.approval"]
    return doctor.answer(check, inputs)


def test_doctor_reads_every_item_without_a_prompt_and_says_readable(mac):
    mac.hold(SESSION, CANARY, "night")
    _index(SESSION)

    row = _approval_row(keychain_access=lambda: secrets.access(interaction=False))

    assert row.status is doctor.Status.OK
    assert f"readable: {SESSION}" in row.detail
    assert mac.calls == [("read", SESSION, False)]
    assert "canary" not in row.detail


def test_doctor_fails_an_item_needing_approval_and_names_the_allow_command(mac):
    mac.hold(SESSION, CANARY, "installed")
    mac.hold("discogs-token", "token", "night")
    _index(SESSION, "discogs-token")

    row = _approval_row(keychain_access=lambda: secrets.access(interaction=False))

    assert row.status is doctor.Status.FAIL
    assert row.remedy is Remedy.ALLOW_KEYCHAIN_ACCESS
    assert f"needs approval for this program: {SESSION}" in row.detail
    assert "readable: discogs-token" in row.detail
    assert secrets.allow_command() in row.detail
    assert mac.items[SESSION]["allowed"] == {"installed"}


def test_doctor_on_another_backend_asserts_nothing(_isolate_keychain):
    row = _approval_row(keychain_access=lambda: None)

    assert row.status is doctor.Status.INFO and row.detail.startswith("not asserted")


def test_doctor_with_nothing_recorded_is_ok(mac):
    row = _approval_row(keychain_access=lambda: secrets.access(interaction=False))

    assert row.status is doctor.Status.OK and "no credential is recorded" in row.detail


def test_doctor_names_an_item_recorded_here_and_absent_from_the_keychain(mac):
    _index(SESSION)

    row = _approval_row(keychain_access=lambda: secrets.access(interaction=False))

    assert row.status is doctor.Status.INFO
    assert f"absent from the keychain: {SESSION}" in row.detail


# The allow command


def test_allow_on_an_empty_index_says_there_is_nothing_to_allow(mac, monkeypatch):
    monkeypatch.setattr(secrets, "attended", lambda: True)

    envelope = exited(drive(["keychain", "allow"]))

    assert envelope["data"]["checks"] == []
    assert "nothing to allow" in envelope["data"]["summary"]["said"]
    assert mac.calls == []


def test_allow_at_a_terminal_asks_for_every_item_and_prints_no_value(mac, monkeypatch):
    monkeypatch.setattr(secrets, "attended", lambda: True)
    mac.hold(SESSION, CANARY, "installed")
    mac.hold("discogs-token", CANARY, "night")
    _index(SESSION, "discogs-token")

    envelope = exited(drive(["keychain", "allow"]))

    rows = {row["key"]: row for row in envelope["data"]["checks"]}
    assert rows[f"keychain.{SESSION}"]["status"] == "ok"
    assert rows["keychain.discogs-token"]["detail"] == "readable"
    assert mac.items[SESSION]["allowed"] == {"installed", "night"}
    assert envelope["data"]["summary"]["asked"] is True
    assert "canary" not in str(envelope)
    # Once allowed, the unattended read goes through with no prompt.
    monkeypatch.setattr(secrets, "attended", lambda: False)
    assert secrets.get(SESSION) == CANARY


def test_allow_says_a_denied_item(mac, monkeypatch):
    monkeypatch.setattr(secrets, "attended", lambda: True)
    mac.answer = "deny"
    mac.hold(SESSION, CANARY, "installed")
    _index(SESSION)

    envelope = exited(drive(["keychain", "allow"]))

    (row,) = envelope["data"]["checks"]
    assert row["status"] == "fail" and row["detail"] == "denied"


def test_allow_with_nobody_at_a_terminal_asks_nobody(mac):
    mac.hold(SESSION, CANARY, "installed")
    _index(SESSION)

    envelope = exited(drive(["keychain", "allow"]))

    (row,) = envelope["data"]["checks"]
    assert row["detail"] == "needs-approval"
    assert envelope["data"]["summary"]["asked"] is False
    assert mac.calls == [("read", SESSION, False)]


# A job


def _library(tmp_path, monkeypatch):
    from cratekit.core import config
    from tests.test_config import valid_data

    root = tmp_path / "library"
    (root / "Music").mkdir(parents=True)
    (root / "db").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    cfg = config.from_dict(
        valid_data(root, profile={"name": "slim"}, acquisition={"pacing_delay_s": 0.0})
    )
    config.save(cfg)
    config.reset_cache()
    return cfg


def test_a_download_job_parks_on_the_refusal_so_one_resume_after_allow_redoes_it(
    mac, tmp_path, monkeypatch
):
    """Review round one: a per item worker failed every item for good on it."""
    from cratekit.cli import registry
    from cratekit.core import jobs

    cfg = _library(tmp_path, monkeypatch)
    mac.hold(SESSION, CANARY, "installed")
    _index(SESSION)
    key = registry.entry("acquire.download").handler_key
    with jobs.open_store() as store:
        job = jobs.enqueue(
            store, handler_key=key, payload={"tracks": {}}, cfg=cfg, item_ids=("101", "102"),
        )

    code, envelope = drive(["acquire", "download", "--job", job.job_id])

    assert envelope["cause"]["reason"] == secrets.APPROVAL_NEEDED, envelope
    with jobs.open_store() as store:
        assert jobs.get(store, job.job_id).state is jobs.JobState.BLOCKED
        assert {item.state for item in jobs.items(store, job.job_id)} == {jobs.ItemState.PENDING}
    assert mac.calls == [("read", SESSION, False)]
    assert "canary" not in str(envelope)


# The real calls, against a stand in for keyring's bindings


class _Framework:
    """The Security entry points ``MacSecurity`` calls, recording each, plus the legacy switch.

    It keeps the CoreFoundation types apart as the real calls do (U1052): a
    saved value must be CFData, and a CFString value is refused with errSecParam,
    as ``SecItemUpdate`` refused every save at sitting 115.
    """

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.allowed = 1
        #: CFData by address, as ``CFDataCreate`` made it.
        self.data: dict[int, bytes] = {}
        #: The one item's value, as the bytes Security holds.
        self.held: bytes | None = None
        #: The one item's trusted programs, as the last access object named them
        #: (U1054); None when no save named any.
        self.trusts: tuple[str, ...] | None = None
        #: Trusted applications, arrays and access objects by address (U1054).
        self.apps: dict[int, str] = {}
        self.arrays: dict[int, tuple[int, ...]] = {}
        self.accesses: dict[int, tuple[str, ...]] = {}
        #: A status the next ``SecTrustedApplicationCreateFromPath`` answers, or
        #: ``SecAccessCreate`` when ``access_refuses`` is set.
        self.trust_refuses: int | None = None
        self.access_refuses: int | None = None

        outer = self

        class _Fn:
            """A foreign function: ``restype`` and ``argtypes`` are settable."""

            def __init__(self, name, body):
                self.name = name
                self.body = body

            def __call__(self, *args):
                outer.calls.append((self.name, *args))
                return self.body(*args)

        def _update(query, change):
            value = change.get("kSecValueData")
            if not outer.is_data(value):
                return keychain_mac.PARAM
            if outer.held is None:
                return keychain_mac.ITEM_NOT_FOUND
            access = outer.access_in(change)
            if access is False:
                return keychain_mac.PARAM
            outer.held = outer.data[value.value]
            outer.trusts = access
            return keychain_mac.OK

        def _trusted(path, pointer):
            if outer.trust_refuses is not None:
                return outer.trust_refuses
            address = 0x5000 + len(outer.apps)
            outer.apps[address] = path.decode("utf-8")
            pointer._obj.value = address
            return keychain_mac.OK

        def _array_create(allocator, values, count, callbacks):
            address = 0x6000 + len(outer.arrays)
            outer.arrays[address] = tuple(values[index] for index in range(count))
            return address

        def _access_create(label, array, pointer):
            if outer.access_refuses is not None:
                return outer.access_refuses
            address = 0x7000 + len(outer.accesses)
            outer.accesses[address] = tuple(outer.apps[app] for app in outer.arrays[array])
            pointer._obj.value = address
            return keychain_mac.OK

        def _data_create(allocator, raw, length):
            address = 0x1000 + len(outer.data)
            outer.data[address] = bytes(raw[:length])
            return address  # restype c_void_p hands Python a bare int

        self.SecItemUpdate = _Fn("SecItemUpdate", _update)
        self._found = types.SimpleNamespace(
            CFDataCreate=_Fn("CFDataCreate", _data_create),
            CFArrayCreate=_Fn("CFArrayCreate", _array_create),
            kCFTypeArrayCallBacks="kCFTypeArrayCallBacks",
        )
        self.SecTrustedApplicationCreateFromPath = _Fn(
            "SecTrustedApplicationCreateFromPath", _trusted,
        )
        self.SecAccessCreate = _Fn("SecAccessCreate", _access_create)

        def _set(value):
            outer.calls.append(("set-interaction", value.value))
            outer.allowed = value.value

        def _get(pointer):
            outer.calls.append(("get-interaction",))

        self.SecKeychainSetUserInteractionAllowed = _set
        self.SecKeychainGetUserInteractionAllowed = _get

    def is_data(self, value) -> bool:
        """Whether a query value is a pointer to CFData this framework made."""
        return isinstance(value, ctypes.c_void_p) and value.value in self.data

    def access_in(self, fields):
        """The programs a query's access object names, None for none, False for a bad one."""
        if "kSecAttrAccess" not in fields:
            return None
        access = fields["kSecAttrAccess"]
        if not isinstance(access, ctypes.c_void_p) or access.value not in self.accesses:
            return False
        return self.accesses[access.value]


def _as_cf(value):
    """keyring's ``create_cf``: a str becomes CFString, an int CFNumber, a pointer stays."""
    if isinstance(value, str):
        return ("CFString", value)
    if isinstance(value, int) and not isinstance(value, bool):
        return ("CFNumber", value)
    return value


@pytest.fixture
def bindings(monkeypatch):
    framework = _Framework()
    api = types.ModuleType("keyring.backends.macOS.api")
    api.create_cf = _as_cf
    api._sec = framework
    api._found = framework._found
    api.k_ = lambda name: name
    api.create_query = lambda **fields: {key: _as_cf(value) for key, value in fields.items()}

    def _copy(query, pointer):
        framework.calls.append(("SecItemCopyMatching", query, framework.allowed))
        if framework.held is None:
            return keychain_mac.ITEM_NOT_FOUND
        address = 0x9000
        framework.data[address] = framework.held
        pointer._obj.value = address
        return keychain_mac.OK

    def _add(query, result):
        framework.calls.append(("SecItemAdd", query, framework.allowed))
        value = query.get("kSecValueData")
        if not framework.is_data(value):
            return keychain_mac.PARAM
        access = framework.access_in(query)
        if access is False:
            return keychain_mac.PARAM
        framework.held = framework.data[value.value]
        framework.trusts = access
        return keychain_mac.OK

    api.SecItemCopyMatching = _copy
    api.SecItemAdd = _add
    api.SecItemDelete = lambda query: framework.calls.append(("SecItemDelete", query))
    api.cfstr_to_str = lambda data: framework.data[data.value].decode("utf-8")
    monkeypatch.setitem(sys.modules, "keyring.backends.macOS.api", api)
    import keyring.backends.macOS as package

    monkeypatch.setattr(package, "api", api, raising=False)
    return framework


def test_an_unattended_read_asks_no_prompt_both_ways_and_restores_the_switch(bindings):
    keychain_mac.MacSecurity().read("cratekit", SESSION, interaction=False)

    (copy,) = [call for call in bindings.calls if call[0] == "SecItemCopyMatching"]
    assert copy[1]["kSecUseAuthenticationUI"] == ("CFString", "kSecUseAuthenticationUIFail")
    assert copy[2] == 0, "the legacy switch was not off during the read"
    assert bindings.allowed == 1


def test_an_attended_read_leaves_macos_free_to_ask(bindings):
    keychain_mac.MacSecurity().read("cratekit", SESSION, interaction=True)

    (copy,) = [call for call in bindings.calls if call[0] == "SecItemCopyMatching"]
    assert "kSecUseAuthenticationUI" not in copy[1]
    assert not any(call[0] == "set-interaction" for call in bindings.calls)


def test_the_real_update_changes_the_value_in_place_and_never_deletes(bindings):
    bindings.held = b"old"
    status = keychain_mac.MacSecurity().update("cratekit", SESSION, "new", interaction=False)

    assert status == keychain_mac.OK
    names = [call[0] for call in bindings.calls]
    assert "SecItemUpdate" in names
    assert "SecItemDelete" not in names and "SecItemAdd" not in names
    (update,) = [call for call in bindings.calls if call[0] == "SecItemUpdate"]
    assert update[1]["kSecAttrAccount"] == ("CFString", SESSION)
    assert update[1]["kSecUseAuthenticationUI"] == ("CFString", "kSecUseAuthenticationUIFail")
    assert set(update[2]) == {"kSecValueData"}
    assert bindings.is_data(update[2]["kSecValueData"]), "the new value was not handed over as data"
    assert bindings.held == b"new"


def test_the_real_add_adds_the_value_as_data(bindings):
    status = keychain_mac.MacSecurity().add("cratekit", SESSION, "first")

    assert status == keychain_mac.OK
    (add,) = [call for call in bindings.calls if call[0] == "SecItemAdd"]
    assert bindings.is_data(add[1]["kSecValueData"]), "the first value was not handed over as data"
    assert [call[0] for call in bindings.calls if call[0].startswith("SecItem")] == ["SecItemAdd"]
    assert bindings.held == b"first"


def test_the_double_refuses_a_string_value_as_securitys_update_and_add_do(bindings):
    """U1052: the type the real call rejected at sitting 115 is rejected here too."""
    import keyring.backends.macOS.api as api

    bindings.held = b"old"
    update = bindings.SecItemUpdate
    assert update(api.create_query(kSecClass="x"), api.create_query(kSecValueData="new")) == (
        keychain_mac.PARAM
    )
    assert api.SecItemAdd(api.create_query(kSecValueData="new"), None) == keychain_mac.PARAM
    address = bindings._found.CFDataCreate(None, b"raw", 3)
    assert api.SecItemAdd(api.create_query(kSecValueData=address), None) == keychain_mac.PARAM, (
        "a bare address became a CFNumber, as keyring's query builder makes it"
    )
    assert bindings.held == b"old"


def test_a_value_beyond_ascii_round_trips_through_add_update_and_read(bindings):
    real = keychain_mac.MacSecurity()
    first, second = "café ✓ first", "naïve 日本 second"

    assert real.add("cratekit", SESSION, first) == keychain_mac.OK
    assert real.read("cratekit", SESSION, interaction=False) == (keychain_mac.OK, first)
    assert real.update("cratekit", SESSION, second, interaction=False) == keychain_mac.OK
    assert real.read("cratekit", SESSION, interaction=False) == (keychain_mac.OK, second)
    assert bindings.held == second.encode("utf-8")


def test_a_save_through_the_real_calls_updates_in_place_and_reads_back(bindings, monkeypatch):
    """The policy over the real calls: a second save updates, never adds or deletes."""
    monkeypatch.setattr(secrets, "_security", REAL_SECURITY)
    monkeypatch.setattr(secrets, "attended", lambda: False)
    from keyring.backends import macOS

    monkeypatch.setattr(keyring, "get_keyring", lambda: macOS.Keyring())

    secrets.set(SESSION, "first ✓")
    secrets.set(SESSION, "second ✓")

    names = [call[0] for call in bindings.calls if call[0].startswith("SecItem")]
    assert names.count("SecItemAdd") == 1 and "SecItemDelete" not in names
    assert names[-2:] == ["SecItemUpdate", "SecItemCopyMatching"]
    assert secrets.get(SESSION) == "second ✓"


def test_a_refused_save_warns_with_its_security_status(mac, monkeypatch):
    """U1052: the warning names the status, so the next sighting is read from the record."""
    mac.hold(SESSION, "old", "night")
    mac.status = keychain_mac.PARAM

    with pytest.raises(secrets.CredentialBackendUnavailable) as raised:
        secrets.set(SESSION, "new")

    assert raised.value.status == keychain_mac.PARAM
    label = provider_session.failure_label(raised.value)
    assert label == "CredentialBackendUnavailable with Security status -50"
    assert provider_session.failure_label(OSError("disk")) == "OSError"
    assert mac.items[SESSION]["value"] == "old"
    assert [call[0] for call in mac.calls] == ["read", "update"]


# The small pieces


def test_attended_asks_the_controlling_terminal_test(monkeypatch):
    from cratekit.core import terminal

    real = secrets.__dict__["attended"]
    monkeypatch.setattr(terminal, "has_controlling_terminal", lambda: False)
    assert real() is False
    monkeypatch.setattr(terminal, "has_controlling_terminal", lambda: True)
    assert real() is True


def test_the_allow_command_names_the_crate_beside_this_interpreter():
    import os
    import sys

    expected = os.path.join(os.path.dirname(sys.executable), "crate")
    assert secrets.allow_command() == f"{expected} keychain allow"


def test_doctors_shipped_probe_reads_with_no_prompt_allowed(monkeypatch):
    from cratekit.cli.doctor_model import Probes

    seen = []
    monkeypatch.setattr(secrets, "access", lambda *, interaction: seen.append(interaction))
    Probes().keychain_access()
    assert seen == [False]


def test_doctor_fails_a_denied_item(mac):
    _index(SESSION)

    row = _approval_row(keychain_access=lambda: {SESSION: secrets.Access.DENIED})

    assert row.status is doctor.Status.FAIL and f"denied to this program: {SESSION}" in row.detail


def test_any_job_worker_parks_on_the_refusal_not_only_the_download(mac, tmp_path, monkeypatch):
    """Review round two: the tag sweep's worker failed every file for good on it."""
    from cratekit.core import jobs

    calls = []

    def _handle(job, item):
        calls.append(item.item_id)
        secrets.get("discogs-token")

    cfg = _library(tmp_path, monkeypatch)
    mac.hold("discogs-token", CANARY, "installed")
    with jobs.open_store() as store:
        job = jobs.enqueue(
            store, handler_key="tag.folder", payload={}, cfg=cfg, item_ids=("a", "b"),
        )
        result = jobs.drive(store, job.job_id, _handle, root=tmp_path)
        assert result.job.state is jobs.JobState.BLOCKED
        assert result.job.cause.reason == secrets.APPROVAL_NEEDED
        assert {item.state for item in jobs.items(store, job.job_id)} == {jobs.ItemState.PENDING}
    assert calls == ["a"]


def test_a_save_whose_seam_raises_is_the_typed_keychain_refusal(mac, monkeypatch):
    def _broken(*_a, **_k):
        raise OSError("the framework went away")

    monkeypatch.setattr(mac, "read", _broken)
    monkeypatch.setattr(mac, "update", _broken)
    with pytest.raises(secrets.CredentialBackendUnavailable):
        secrets.set(SESSION, "new")
    assert not secrets.exists(SESSION)
