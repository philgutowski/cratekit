"""Read every recorded Cratekit credential once, with the interpreter that runs this.

Run it with each interpreter a sitting will use, while Phillip is at the Mac, so
any keychain prompt it would meet comes now and is answered Always Allow, never
in the middle of a run or at the night's hour. It prints item names and whether
each read, never a value. Run it from a folder outside the checkout (the
temporary folder) so the interpreter imports its own installed Cratekit.
"""

import sys

from cratekit.core import secrets

for name in sorted(secrets.recorded()):
    try:
        value = secrets.get(name)
    except Exception as exc:  # noqa: BLE001 - a name and a type only, never the value
        print(name, "error", type(exc).__name__, flush=True)
    else:
        print(name, "ok" if value else "empty", flush=True)
print("done", sys.executable, flush=True)
