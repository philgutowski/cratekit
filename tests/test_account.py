"""The suite's ordinary account under root (U1006): the kernel enforces mode bits for real."""

from __future__ import annotations

import os

import pytest

from tests import _account


def test_a_sealed_file_refuses_this_test_as_it_refuses_an_ordinary_account(tmp_path):
    """The autouse fixture holds every test, so a ``0o000`` file refuses it on Linux root too."""
    sealed = tmp_path / "sealed"
    sealed.write_text("x")
    sealed.chmod(0o000)
    try:
        with pytest.raises(PermissionError):
            sealed.read_text()
        assert not os.access(sealed, os.R_OK, effective_ids=True)
    finally:
        sealed.chmod(0o600)
    assert sealed.read_text() == "x"


def test_the_helper_takes_the_two_overrides_and_puts_back_exactly_what_it_took():
    """Inside a nested block the overrides are gone; after it the set is as it was."""
    if not _account.applies():
        # Off Linux root the helper is a no op, and the seal test above is the proof.
        with _account.ordinary_account():
            pass
        return
    before = _account.effective()
    overrides = (1 << _account.CAP_DAC_OVERRIDE) | (1 << _account.CAP_DAC_READ_SEARCH)
    assert before & overrides == 0, "the autouse fixture already holds this test"
    with _account.ordinary_account():
        assert _account.effective() & overrides == 0
    assert _account.effective() == before


def test_leaving_the_block_gives_root_its_overrides_back(tmp_path):
    """Outside every block, root reads a sealed file again: the helper restores, not leaks."""
    if not _account.applies():
        return
    header = _account._Header(_account._VERSION_3, 0)
    data = (_account._Data * 2)()
    _account._call("capget", header, data)
    held = data[0].effective
    data[0].effective = held | data[0].permitted
    _account._call("capset", header, data)
    try:
        sealed = tmp_path / "sealed"
        sealed.write_text("x")
        sealed.chmod(0o000)
        assert sealed.read_text() == "x", "root with its overrides reads a 0o000 file"
        with _account.ordinary_account():
            with pytest.raises(PermissionError):
                sealed.read_text()
        assert sealed.read_text() == "x"
    finally:
        restore = (_account._Data * 2)()
        _account._call("capget", header, restore)
        restore[0].effective = held
        _account._call("capset", header, restore)
