"""The macOS Security calls ``core.secrets`` makes itself, beside keyring (U1013).

keyring's macOS backend saves by deleting the item and adding it fresh, so
each save leaves an item whose access list trusts only the program that wrote
it, and its reads always allow macOS to ask. Three Cratekit interpreters read
the same items, so a refresh by one locked the other two out, and the
unattended night sat for hours on a prompt nobody could answer.

This module is the call boundary and nothing more: an item is updated in place
(``SecItemUpdate``), which keeps its access list, added only when absent, its
value handed over as CFData (U1052), and
read with user interaction allowed or not. Each call returns the Security
status, so the policy lives in ``core.secrets`` and a test drives it through a
double of :class:`Security`. It never logs or returns a value except the one
read it was asked for.
"""

from __future__ import annotations

import ctypes
from contextlib import contextmanager
from typing import Any, Iterator, Protocol

#: The Security statuses the policy tells apart; every other is an error.
OK = 0
ITEM_NOT_FOUND = -25300
#: A read or write that would have asked a person, refused because asking
#: was not allowed.
INTERACTION_NOT_ALLOWED = -25308
#: A person answered Deny.
USER_CANCELED = -128
#: errSecParam: a parameter the call cannot take, such as a value saved as a
#: CFString where Security wants CFData (U1052).
PARAM = -50


class Security(Protocol):
    """The three calls on one generic password item, each returning a status."""

    def read(self, service: str, account: str, *, interaction: bool) -> tuple[int, str | None]:
        """The item's value, or None, with the status of the read."""

    def update(self, service: str, account: str, value: str, *, interaction: bool) -> int:
        """Replace the value of an existing item, keeping its access list."""

    def add(self, service: str, account: str, value: str) -> int:
        """Add an item that does not exist yet."""


class MacSecurity:
    """The real calls, through the bindings keyring's macOS backend already makes.

    Built only when that backend is the one resolved, so the framework is
    loaded on a Mac alone. Interaction not allowed is said twice, as the
    query's authentication UI attribute and as the legacy per process switch
    the file based login keychain honours, restored after the call.
    """

    def __init__(self) -> None:
        from keyring.backends.macOS import api  # noqa: PLC0415 - macOS only

        self._api = api
        self._update = api._sec.SecItemUpdate
        self._update.restype = ctypes.c_int32
        self._update.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
        self._data_create = api._found.CFDataCreate
        self._data_create.restype = ctypes.c_void_p
        self._data_create.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long)

    def _data(self, value: str) -> ctypes.c_void_p:
        """The value as CFData holding its UTF 8 bytes, what a saved value must be.

        keyring's query builder turns a ``str`` into a CFString, which
        ``SecItemUpdate`` refuses with errSecParam (U1052), so both saves hand it
        this instead. Wrapped as a pointer, since the builder would turn a bare
        ``int`` address into a CFNumber.
        """
        raw = value.encode("utf-8")
        return ctypes.c_void_p(self._data_create(None, raw, len(raw)))

    def _query(self, service: str, account: str, *, interaction: bool, **more: Any) -> Any:
        api = self._api
        fields: dict[str, Any] = {
            "kSecClass": api.k_("kSecClassGenericPassword"),
            "kSecAttrService": service,
            "kSecAttrAccount": account,
            **more,
        }
        if not interaction:
            fields["kSecUseAuthenticationUI"] = api.k_("kSecUseAuthenticationUIFail")
        return api.create_query(**fields)

    @contextmanager
    def _asking(self, interaction: bool) -> Iterator[None]:
        """Turn the legacy keychain's prompts off for one call, when not allowed."""
        sec = self._api._sec
        setter = getattr(sec, "SecKeychainSetUserInteractionAllowed", None)
        getter = getattr(sec, "SecKeychainGetUserInteractionAllowed", None)
        if interaction or setter is None or getter is None:
            yield
            return
        before = ctypes.c_ubyte(1)
        getter(ctypes.byref(before))
        setter(ctypes.c_ubyte(0))
        try:
            yield
        finally:
            setter(before)

    def read(self, service: str, account: str, *, interaction: bool) -> tuple[int, str | None]:
        api = self._api
        query = self._query(
            service, account, interaction=interaction,
            kSecMatchLimit=api.k_("kSecMatchLimitOne"), kSecReturnData=True,
        )
        data = ctypes.c_void_p()
        with self._asking(interaction):
            status = int(api.SecItemCopyMatching(query, ctypes.byref(data)))
        if status != OK:
            return status, None
        return status, api.cfstr_to_str(data)

    def update(self, service: str, account: str, value: str, *, interaction: bool) -> int:
        api = self._api
        query = self._query(service, account, interaction=interaction)
        change = api.create_query(kSecValueData=self._data(value))
        with self._asking(interaction):
            return int(self._update(query, change))

    def add(self, service: str, account: str, value: str) -> int:
        api = self._api
        query = api.create_query(
            kSecClass=api.k_("kSecClassGenericPassword"),
            kSecAttrService=service,
            kSecAttrAccount=account,
            kSecValueData=self._data(value),
        )
        return int(api.SecItemAdd(query, None))


__all__ = [
    "INTERACTION_NOT_ALLOWED", "ITEM_NOT_FOUND", "OK", "PARAM", "USER_CANCELED", "MacSecurity",
    "Security",
]
