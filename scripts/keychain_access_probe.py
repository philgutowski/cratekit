#!/usr/bin/env python3
"""Measure what macOS does to a keychain item's access list on a data change (U1054).

    python3 scripts/keychain_access_probe.py PROGRAM [PROGRAM ...]

Run at the Mac, naming two or more programs (the Cratekit interpreters, for
example). It never touches the login keychain: it makes a throwaway keychain
in a new temporary directory with a random password, and on it one item with
a made up value trusting every named program. Then it prints the item's
trusted applications three times, read from ``security dump-keychain -a``:

1. after the add, trusting every named program;
2. after a plain update of the value (``add-generic-password -U``), which is
   what an in place save without an access object does;
3. after an update that names every program again (``-U`` with ``-T`` for
   each), the security tool's nearest to the save U1054 makes, which hands
   ``SecItemUpdate`` an access object from a Python interpreter; that call
   itself is read live at the sitting (A251).

The record carries the three lists, so the save is chosen against what macOS
does rather than what its documentation implies. The keychain is deleted at
the end. No real credential is read, printed or stored.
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
FIRST, SECOND, THIRD = "probe-value-one", "probe-value-two", "probe-value-three"

_APPLICATION = re.compile(r'^\s*\d+:\s+(.+?)\s*(?:\(OK\))?\s*$')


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


def _security(*args: str) -> str:
    done = subprocess.run(
        ["/usr/bin/security", *args], capture_output=True, text=True, check=True,
    )
    return done.stdout


def _add(keychain: str, value: str, programs: list[str], *, update: bool) -> None:
    args = ["add-generic-password", "-s", SERVICE, "-a", ACCOUNT, "-w", value]
    if update:
        args.append("-U")
    for program in programs:
        args += ["-T", program]
    _security(*args, keychain)


def probe(programs: list[str]) -> dict[str, list[str]]:
    """The item's trusted applications after each step, on a throwaway keychain."""
    with tempfile.TemporaryDirectory(prefix="cratekit-access-probe-") as folder:
        keychain = os.path.join(folder, "probe.keychain-db")
        # Random and thrown away with the keychain, never a real one.
        unlock = token_hex(16)
        _security("create-keychain", "-p", unlock, keychain)
        try:
            _security("unlock-keychain", "-p", unlock, keychain)
            steps: dict[str, list[str]] = {}
            _add(keychain, FIRST, programs, update=False)
            steps["after the add"] = trusted(_security("dump-keychain", "-a", keychain))
            _add(keychain, SECOND, [], update=True)
            steps["after a plain update"] = trusted(_security("dump-keychain", "-a", keychain))
            _add(keychain, THIRD, programs, update=True)
            steps["after an update naming every program"] = trusted(
                _security("dump-keychain", "-a", keychain)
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
    for step, applications in probe(args.programs).items():
        print(f"{step}:")
        for application in applications or ["(none)"]:
            print(f"  {application}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
