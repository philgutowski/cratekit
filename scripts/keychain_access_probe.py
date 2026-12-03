#!/usr/bin/env python3
"""Measure what a value change leaves on a keychain item, with no dialog (U1054, U1061).

    python3 scripts/keychain_access_probe.py PROGRAM [PROGRAM ...]

Run at the Mac, naming two or more Python interpreters (the Cratekit ones).
It never touches the login keychain: it makes a throwaway keychain in a new
temporary directory with a random password, and on it one item with a made up
value trusting every named program, added by the ``security`` tool (Cratekit
adds with ``SecItemAdd``, so the partition list may differ). Then it changes
the value from the first program with interaction not allowed, through the
legacy ``SecKeychainItemModifyAttributesAndData`` (Cratekit calls
``SecItemUpdate``), and after each step prints three lists:

1. the programs the item's access lets decrypt it (``dump-keychain -a``);
2. its partition list, the per item restriction macOS also applies;
3. what a read by each named program answers with interaction not allowed,
   which is what the save actually leaves.

It never asks anybody. Every ``security`` call that needs the keychain's
password is handed it, each program's calls unlock the keychain with it and
turn interaction off, so a read or change that would need a person answers
``would ask`` instead, and any call still waiting after
:data:`WAIT_SECONDS` is stopped and the probe refuses. The update carrying an
access object that U1054 made is not run: at sitting 118 it raised a dialog
asking for the keychain's password, which no call can be handed (U1061).
The keychain is deleted at the end. No real credential is read, printed or
stored.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from secrets import token_hex

#: Made up values, never a real credential.
SERVICE = "cratekit-access-probe"
ACCOUNT = "throwaway"
FIRST, SECOND = "probe-value-one", "probe-value-two"

#: How long any one call may run before it is taken to be waiting on a dialog.
WAIT_SECONDS = 30

#: What a read by a program answered, by its Security status.
ANSWERS = {"0": "readable", "-25308": "would ask", "-25300": "absent", "-128": "denied"}

_APPLICATION = re.compile(r'^\s*\d+:\s+(.+?)\s*(?:\(OK\))?\s*$')

#: Run by each named program: unlock with the password read from stdin, turn
#: interaction off, then read the item or change its value in place. Prints
#: the Security status alone.
HELPER = r"""
import ctypes, sys
sec = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/Security.framework/Security")
p, v, u32, c = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32, ctypes.POINTER
sec.SecKeychainOpen.argtypes = (v, c(p))
sec.SecKeychainUnlock.argtypes = (p, u32, v, ctypes.c_ubyte)
sec.SecKeychainSetUserInteractionAllowed.argtypes = (ctypes.c_ubyte,)
sec.SecKeychainFindGenericPassword.argtypes = (p, u32, v, u32, v, c(u32), c(p), c(p))
sec.SecKeychainItemModifyAttributesAndData.argtypes = (p, p, u32, v)
path, service, account, action, value = (s.encode() for s in sys.argv[1:6])
password = sys.stdin.readline().strip().encode()
keychain = p()
status = sec.SecKeychainOpen(path, ctypes.byref(keychain))
if status == 0:
    status = sec.SecKeychainUnlock(keychain, len(password), password, 1)
if status == 0:
    sec.SecKeychainSetUserInteractionAllowed(0)
    length, data, item = u32(), p(), p()
    status = sec.SecKeychainFindGenericPassword(
        keychain, len(service), service, len(account), account,
        ctypes.byref(length), ctypes.byref(data), ctypes.byref(item))
if status == 0 and action == b"update":
    status = sec.SecKeychainItemModifyAttributesAndData(item, None, len(value), value)
print(status)
"""


class Refused(Exception):
    """A call that would have waited on a person, or failed; the probe stops."""


def trusted(dump: str) -> list[str]:
    """The programs ``security dump-keychain -a`` lists as allowed to read the item.

    Only an access entry whose authorizations include ``decrypt`` counts, since
    every item also carries an ``encrypt`` entry open to any program. Each
    entry lists its programs under ``applications``, one numbered line each;
    ``applications: <null>`` (any program) is said as ``<any>``.
    """
    found: list[str] = []
    decrypts = False
    within = False
    for line in dump.splitlines():
        stripped = line.strip()
        if re.match(r"entry \d+:", stripped):
            decrypts = within = False
            continue
        if stripped.startswith("authorizations"):
            decrypts = "decrypt" in stripped.split(":", 1)[-1].split()
            continue
        if stripped.startswith("applications"):
            rest = stripped.split(":", 1)[1].strip() if ":" in stripped else ""
            within = decrypts and not rest.startswith("<null>")
            if decrypts and rest.startswith("<null>"):
                found.append("<any>")
            continue
        if within:
            matched = _APPLICATION.match(line)
            if matched is None:
                within = False
                continue
            found.append(matched.group(1))
    return sorted(dict.fromkeys(found))


def partitions(dump: str) -> list[str]:
    """The partition ids of the entry authorizing ``partition_id``, as listed.

    The entry's description is a property list, written as hex; each
    ``<string>`` in it is one id. A description that is not hex is given as is.
    """
    found: list[str] = []
    within = False
    for line in dump.splitlines():
        stripped = line.strip()
        if re.match(r"entry \d+:", stripped):
            within = False
        elif stripped.startswith("authorizations"):
            within = "partition_id" in stripped.split(":", 1)[-1].split()
        elif within and stripped.startswith("description:"):
            text = stripped.split(":", 1)[1].strip()
            try:
                text = bytes.fromhex(text).decode("utf-8", "replace")
            except ValueError:
                found.append(text)
                continue
            found.extend(re.findall(r"<string>(.*?)</string>", text))
    return sorted(dict.fromkeys(found))


def _run(args: list[str], stdin: str = "") -> str:
    try:
        done = subprocess.run(
            args, input=stdin, capture_output=True, text=True, timeout=WAIT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        raise Refused(f"{args[0]} waited {WAIT_SECONDS}s, as on a dialog, and was stopped") from exc
    if done.returncode != 0:
        raise Refused(f"{args[0]} {args[1] if len(args) > 1 else ''} failed: {done.stderr.strip()}")
    return done.stdout


def _security(*args: str) -> str:
    return _run(["/usr/bin/security", *args])


def _as(program: str, keychain: str, unlock: str, action: str, value: str = "") -> str:
    """What ``program`` answers reading the item, or changing it to ``value``."""
    out = _run([program, "-I", "-c", HELPER, keychain, SERVICE, ACCOUNT, action, value], unlock + "\n")
    status = out.strip().splitlines()[-1] if out.strip() else "no answer"
    return ANSWERS.get(status, f"status {status}")


def _state(keychain: str, unlock: str, programs: list[str]) -> dict[str, list[str]]:
    dump = _security("dump-keychain", "-a", keychain)
    return {
        "may decrypt": trusted(dump),
        "partitions": partitions(dump),
        "reads": [f"{program}: {_as(program, keychain, unlock, 'read')}" for program in programs],
    }


def probe(programs: list[str]) -> dict[str, dict[str, list[str]]]:
    """The item's three lists after the add and after the first program changes it."""
    with tempfile.TemporaryDirectory(prefix="cratekit-access-probe-") as folder:
        keychain = os.path.join(folder, "probe.keychain-db")
        # Random and thrown away with the keychain, never a real one.
        unlock = token_hex(16)
        _security("create-keychain", "-p", unlock, keychain)
        try:
            _security("unlock-keychain", "-p", unlock, keychain)
            _security("set-keychain-settings", keychain)  # no lock while the probe runs
            add = ["add-generic-password", "-s", SERVICE, "-a", ACCOUNT, "-w", FIRST]
            for program in programs:
                add += ["-T", program]
            _security(*add, keychain)
            steps = {"after the add": _state(keychain, unlock, programs)}
            changed = _as(programs[0], keychain, unlock, "update", SECOND)
            steps[f"after a value change by {programs[0]} ({changed})"] = _state(
                keychain, unlock, programs,
            )
            return steps
        finally:
            _security("delete-keychain", keychain)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("programs", nargs="+", help="each program to trust")
    args = parser.parse_args(argv)
    if sys.platform != "darwin":
        print("the probe reads macOS keychain access lists; run it at the Mac", file=sys.stderr)
        return 2
    try:
        steps = probe(args.programs)
    except Refused as exc:
        print(f"refused and stopped, with nothing answered: {exc}", file=sys.stderr)
        return 1
    for step, lists in steps.items():
        print(f"{step}:")
        for heading, entries in lists.items():
            print(f"  {heading}:")
            for entry in entries or ["(none)"]:
                print(f"    {entry}")
    print("not run: an update carrying an access object, which asks for the keychain's password")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
