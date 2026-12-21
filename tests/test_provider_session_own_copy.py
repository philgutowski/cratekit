"""U1165: a refreshed provider session is kept between runs with no keychain warning.

U1061 left the shared ``provider-session`` item untouched by a refresh while
another recorded interpreter is on disk, so every run refreshed again and
warned ``provider-session-not-stored (KeychainSaveHeld)``. Each interpreter now
keeps the refresh in an item of its own, read by its writer alone, and reads
it ahead of the shared item while it is a refresh of what the shared item
holds. These drive ``core.secrets`` and ``acquire.provider_session`` through
the Security double of ``test_keychain_approval``, which drops the other
programs on every update and counts every dialog; no test reaches a real
keychain, and every value is made up.
"""

from __future__ import annotations

import hashlib
import json
import logging

import pytest

from cratekit.acquire import provider_session
from cratekit.acquire.adapter import AdapterAuthFailed
from cratekit.core import config, keychain_mac, secrets
from tests import test_keychain_approval as approval
from tests.cli_drive import drive
from tests.test_keychain_approval import FakeSecurity, _index
from tests.test_provider_session_hold import (
    STORED,
    Answer,
    Client,
    Factory,
    HTTPFailure,
    quick_gate,
)
from tests.test_provider_session_unstored import HARVEST, cfg, installed, not_stored  # noqa: F401

#: The double of keyring's bindings, bound here as this module's fixture.
bindings = approval.bindings

SESSION = secrets.Credential.PROVIDER_SESSION
REFRESHED = "FAKE-value-3"
AGAIN = "FAKE-value-4"
TOKENS = ("FAKE-value-1", "FAKE-value-2", REFRESHED, AGAIN)

#: The interpreters: the one running, and another recorded on disk.
ME, OTHER = "night", "installed"


@pytest.fixture
def mac(monkeypatch) -> FakeSecurity:
    """The seam bound to the double, unattended, with another recorded Python on disk."""
    fake = FakeSecurity(ME)
    monkeypatch.setattr(secrets, "_security", lambda: fake)
    monkeypatch.setattr(secrets, "_on_disk", lambda program: True)
    monkeypatch.setattr(secrets, "attended", lambda: False)
    monkeypatch.setattr(secrets, "interpreter", lambda: fake.program)
    fake.hold(SESSION, json.dumps(STORED, sort_keys=True), ME, OTHER)
    _index(SESSION)
    secrets.approve(OTHER)
    return fake


@pytest.fixture
def noted():
    before = len(provider_session.unstored())
    return lambda: provider_session.unstored()[before:]


def use(monkeypatch, factory: Factory) -> Factory:
    monkeypatch.setattr(provider_session, "CLIENT_FACTORY", factory)
    provider_session.forget()
    return factory


def own(mac: FakeSecurity) -> dict | None:
    item = mac.items.get(secrets.own_name(SESSION))
    return None if item is None else item


def shared_untouched(mac: FakeSecurity, value: dict = STORED) -> None:
    item = mac.items[SESSION]
    assert json.loads(item["value"]) == value
    assert item["allowed"] == {ME, OTHER}, "the shared item's access list changed"
    assert not [call for call in mac.calls if call[0] in ("add", "update") and call[1] == SESSION]


def base_of(session: dict) -> str:
    return hashlib.sha256(json.dumps(session, sort_keys=True).encode("utf-8")).hexdigest()


# The own item, in core.secrets


def test_the_own_item_is_named_per_interpreter_and_never_in_the_index(mac):
    mine = secrets.own_name(SESSION)
    mac.program = OTHER
    theirs = secrets.own_name(SESSION)

    assert mine != theirs and mine.startswith(f"{SESSION}@") and theirs.startswith(f"{SESSION}@")
    mac.program = ME
    secrets.set_own(SESSION, "kept")
    assert secrets.recorded() == {SESSION}
    assert secrets.access(interaction=False) == {SESSION: secrets.Access.READABLE}


def test_set_own_adds_an_absent_item_trusting_its_writer_alone_and_asks_nobody(mac):
    secrets.set_own(SESSION, "kept")

    item = mac.items[secrets.own_name(SESSION)]
    assert item == {"value": "kept", "allowed": {ME}}
    assert mac.saved_with == (), "an access object raised the dialogs at sitting 118"
    assert all(call[2] is False for call in mac.calls), mac.calls
    assert mac.dialogs == 0
    assert secrets.get_own(SESSION) == "kept"


def test_set_own_changes_its_own_item_in_place_and_a_same_value_changes_nothing(mac):
    secrets.set_own(SESSION, "kept")
    secrets.set_own(SESSION, "kept again")
    assert mac.items[secrets.own_name(SESSION)]["value"] == "kept again"
    writes = [call for call in mac.calls if call[0] in ("add", "update")]

    secrets.set_own(SESSION, "kept again")

    assert [call for call in mac.calls if call[0] in ("add", "update")] == writes
    assert [call[0] for call in writes] == ["add", "update"]


def test_set_own_on_a_locked_keychain_unattended_refuses_and_raises_no_dialog(mac):
    mac.locked = True

    with pytest.raises(secrets.KeychainApprovalNeeded):
        secrets.set_own(SESSION, "kept")

    assert mac.dialogs == 0
    assert secrets.own_name(SESSION) not in mac.items


def test_set_own_never_changes_an_own_item_it_may_not_read(mac):
    mac.hold(secrets.own_name(SESSION), "theirs", "elsewhere")

    with pytest.raises(secrets.KeychainApprovalNeeded):
        secrets.set_own(SESSION, "kept")

    assert mac.items[secrets.own_name(SESSION)] == {"value": "theirs", "allowed": {"elsewhere"}}


def test_set_own_refused_by_the_keychain_names_its_status(mac):
    mac.add_status = -25293

    with pytest.raises(secrets.CredentialBackendUnavailable) as refused:
        secrets.set_own(SESSION, "kept")

    assert refused.value.status == -25293
    assert "kept" not in str(refused.value)


def test_get_own_answers_none_for_absent_refused_denied_and_failing(mac, monkeypatch):
    assert secrets.get_own(SESSION) is None
    mac.hold(secrets.own_name(SESSION), "theirs", "elsewhere")
    assert secrets.get_own(SESSION) is None
    assert all(call[2] is False for call in mac.calls), "a read of the own item asked"

    def broken(*args, **kwargs):
        raise RuntimeError("the keychain daemon went away")

    monkeypatch.setattr(mac, "read", broken)
    assert secrets.get_own(SESSION) is None


def test_a_first_shared_add_on_a_locked_keychain_unattended_raises_no_dialog(mac):
    """R-2516: the add asks nobody with nobody at a terminal, and is told so."""
    mac.locked = True

    with pytest.raises(secrets.KeychainApprovalNeeded):
        secrets.set("discogs-token", "FAKE-value-6")

    assert mac.dialogs == 0
    assert [call for call in mac.calls if call[0] == "add"] == [("add", "discogs-token", False)]


def test_a_first_shared_add_at_a_terminal_may_still_ask(mac, monkeypatch):
    mac.locked = True
    monkeypatch.setattr(secrets, "attended", lambda: True)

    secrets.set("discogs-token", "FAKE-value-6")

    assert mac.dialogs == 1
    assert mac.items["discogs-token"]["value"] == "FAKE-value-6"


def test_off_macos_there_is_no_own_item(monkeypatch):
    monkeypatch.setattr(secrets, "_security", lambda: None)
    assert secrets.get_own(SESSION) is None
    with pytest.raises(secrets.CredentialBackendUnavailable):
        secrets.set_own(SESSION, "kept")


def test_an_unattended_add_runs_with_the_legacy_switch_off(bindings):
    keychain_mac.MacSecurity().add("cratekit", SESSION, "first", interaction=False)

    (add,) = [call for call in bindings.calls if call[0] == "SecItemAdd"]
    assert add[2] == 0, "the legacy switch was not off during the add"
    assert bindings.allowed == 1, "the switch was not restored"


# The provider session


class Picky(Client):
    """A client the provider refuses for one access token, as a dead session."""

    dead: str | None = None

    def load_oauth_session(self, token_type, access_token, refresh_token=None,
                           expiry_time=None, is_pkce=False) -> bool:
        if access_token == Picky.dead:
            self.logged_in_with = access_token
            raise HTTPFailure(Answer(401))
        return super().load_oauth_session(
            token_type, access_token, refresh_token, expiry_time, is_pkce,
        )


class PickyFactory(Factory):
    def __call__(self) -> Client:
        self.built.append(Picky(**self.client))
        return self.built[-1]


def test_an_unattended_refresh_with_another_python_recorded_is_kept_in_the_own_item(
    mac, monkeypatch, noted,
):
    use(monkeypatch, Factory(refresh_to=REFRESHED))
    lost = len(secrets.access_not_kept())

    client = provider_session.client_session(gate=quick_gate())

    assert client.access_token == REFRESHED
    assert noted() == (), "a kept refresh warns nothing"
    assert secrets.access_not_kept()[lost:] == ()
    kept = json.loads(own(mac)["value"])
    assert kept["session"]["access_token"] == REFRESHED
    assert kept["base"] == base_of(STORED)
    assert own(mac)["allowed"] == {ME}
    shared_untouched(mac)
    assert mac.dialogs == 0


def test_the_next_run_logs_in_from_the_kept_refresh(mac, monkeypatch, noted):
    use(monkeypatch, Factory(refresh_to=REFRESHED))
    provider_session.client_session(gate=quick_gate())

    factory = use(monkeypatch, Factory())
    client = provider_session.client_session(gate=quick_gate())

    assert client is factory.built[0]
    assert client.logged_in_with == REFRESHED
    assert noted() == ()
    shared_untouched(mac)


def test_a_second_refresh_keeps_the_base_of_the_shared_session(mac, monkeypatch, noted):
    use(monkeypatch, Factory(refresh_to=REFRESHED))
    provider_session.client_session(gate=quick_gate())
    use(monkeypatch, Factory(refresh_to=AGAIN))

    provider_session.client_session(gate=quick_gate())

    kept = json.loads(own(mac)["value"])
    assert kept["session"]["access_token"] == AGAIN
    assert kept["base"] == base_of(STORED)
    assert noted() == ()


def test_a_session_recorded_since_makes_the_own_item_stale(mac, monkeypatch):
    use(monkeypatch, Factory(refresh_to=REFRESHED))
    provider_session.client_session(gate=quick_gate())
    recorded = {**STORED, "access_token": "FAKE-value-5"}
    mac.hold(SESSION, json.dumps(recorded, sort_keys=True), ME, OTHER)

    factory = use(monkeypatch, Factory())
    provider_session.client_session(gate=quick_gate())

    assert factory.built[0].logged_in_with == "FAKE-value-5"


@pytest.mark.parametrize(
    "spoil",
    ["refused", "not json", "not a dict", "no session", "no fields", "another base"],
)
def test_an_own_item_that_is_refused_or_unreadable_falls_back_to_the_shared_one(
    mac, monkeypatch, spoil,
):
    own_name = secrets.own_name(SESSION)
    good = {"base": base_of(STORED), "session": {**STORED, "access_token": REFRESHED}}
    value = {
        "refused": json.dumps(good),
        "not json": "{",
        "not a dict": json.dumps([good]),
        "no session": json.dumps({"base": good["base"]}),
        "no fields": json.dumps({"base": good["base"], "session": {"other": 1}}),
        "another base": json.dumps({**good, "base": "0" * 64}),
    }[spoil]
    mac.hold(own_name, value, "elsewhere" if spoil == "refused" else ME)

    factory = use(monkeypatch, Factory())
    provider_session.client_session(gate=quick_gate())

    assert factory.built[0].logged_in_with == STORED["access_token"]
    assert mac.dialogs == 0


def test_an_own_session_the_provider_refuses_falls_back_and_is_replaced(
    mac, monkeypatch, noted,
):
    use(monkeypatch, Factory(refresh_to=REFRESHED))
    provider_session.client_session(gate=quick_gate())
    monkeypatch.setattr(Picky, "dead", REFRESHED)

    factory = use(monkeypatch, PickyFactory())
    client = provider_session.client_session(gate=quick_gate())

    assert [built.logged_in_with for built in factory.built] == [REFRESHED, STORED["access_token"]]
    assert client is factory.built[1]
    kept = json.loads(own(mac)["value"])
    assert kept == {"base": base_of(STORED), "session": STORED}, "the refused copy was kept"
    assert noted() == ()
    shared_untouched(mac)

    again = use(monkeypatch, PickyFactory())
    provider_session.client_session(gate=quick_gate())
    assert len(again.built) == 1, "the refused copy was tried again"


def test_a_shared_session_the_provider_refuses_is_not_tried_twice(mac, monkeypatch):
    monkeypatch.setattr(Picky, "dead", STORED["access_token"])
    factory = use(monkeypatch, PickyFactory())

    with pytest.raises(AdapterAuthFailed):
        provider_session.client_session(gate=quick_gate())

    assert len(factory.built) == 1


def test_a_reuse_reads_the_kept_session_and_logs_in_once(mac, monkeypatch, cfg):  # noqa: F811
    factory = use(monkeypatch, Factory(refresh_to=REFRESHED))

    first = provider_session.session_for(cfg)
    second = provider_session.session_for(cfg)

    assert first is second
    assert len(factory.built) == 1


def test_one_machine_with_one_python_still_changes_the_shared_item(mac, monkeypatch, noted):
    """No other recorded Python on disk: the shared item takes the refresh, as before."""
    monkeypatch.setattr(secrets, "_on_disk", lambda program: program == ME)
    use(monkeypatch, Factory(refresh_to=REFRESHED))

    provider_session.client_session(gate=quick_gate())

    assert json.loads(mac.items[SESSION]["value"])["access_token"] == REFRESHED
    assert own(mac) is None
    assert noted() == ()


def test_a_refresh_kept_nowhere_is_noted_once_with_the_own_items_refusal(mac, monkeypatch, noted):
    mac.add_status = -25293
    use(monkeypatch, Factory(refresh_to=REFRESHED))

    client = provider_session.client_session(gate=quick_gate())

    assert client.access_token == REFRESHED
    assert noted() == ("CredentialBackendUnavailable with Security status -25293",)
    shared_untouched(mac)
    assert own(mac) is None


def test_a_verb_whose_refresh_is_kept_warns_nothing(installed, mac, monkeypatch):  # noqa: F811
    use(monkeypatch, Factory(refresh_to=REFRESHED))

    _, envelope = drive(HARVEST)

    assert not_stored(envelope) == []
    assert all(w.get("code") != secrets.ACCESS_NOT_KEPT for w in envelope.get("warnings", ()))
    shared_untouched(mac)


def test_a_verb_whose_refresh_is_kept_nowhere_warns_once_naming_the_remedy(
    installed, mac, monkeypatch,  # noqa: F811
):
    mac.add_status = -25293
    use(monkeypatch, Factory(refresh_to=REFRESHED))

    _, envelope = drive(HARVEST)

    said = not_stored(envelope)
    assert len(said) == 1, envelope.get("warnings")
    assert "-25293" in said[0]
    assert provider_session.unstored_remedy() in said[0]
    assert secrets.own_name(SESSION) in provider_session.unstored_remedy()
    shown = json.dumps(envelope)
    for token in TOKENS:
        assert token not in shown


def test_no_session_value_reaches_a_log_a_file_or_a_message(
    mac, monkeypatch, tmp_path, caplog,
):
    caplog.set_level(logging.DEBUG)
    use(monkeypatch, Factory(refresh_to=REFRESHED))
    provider_session.client_session(gate=quick_gate())
    mac.add_status = -25293
    mac.items.pop(secrets.own_name(SESSION))
    use(monkeypatch, Factory(refresh_to=AGAIN))
    provider_session.client_session(gate=quick_gate())

    said = " ".join(record.getMessage() for record in caplog.records)
    for token in TOKENS:
        assert token not in said
        assert all(token not in line for line in provider_session.unstored())
    state = config.state_path("keychain_programs").parent
    assert state.exists()
    for path in (*tmp_path.rglob("*"), *state.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            assert not any(token.encode() in data for token in TOKENS), path
