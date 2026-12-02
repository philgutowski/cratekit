"""Read every recorded Cratekit credential once, with the interpreter that runs this.

Run it with each interpreter a sitting will use, while Phillip is at the Mac, so
any keychain prompt it would meet comes now and is answered Always Allow, never
in the middle of a run or at the night's hour. It prints item names and whether
each read, never a value. Run it from a folder outside the checkout (the
temporary folder) so the interpreter imports its own installed Cratekit.

When every item reads, it records this interpreter as approved (U1054), as
``crate keychain allow`` does, so each later save names it on the item's
access list and a refresh by another interpreter does not lock it out.
"""

import sys

from cratekit.core import secrets

every_read = True
for name in sorted(secrets.recorded()):
    try:
        value = secrets.get(name)
    except secrets.CredentialMissing:
        # Recorded here and absent from the keychain: nothing to be refused,
        # as the keychain allow verb counts it.
        print(name, "absent", flush=True)
    except Exception as exc:  # noqa: BLE001 - a name and a type only, never the value
        every_read = False
        print(name, "error", type(exc).__name__, flush=True)
    else:
        print(name, "ok" if value else "empty", flush=True)
# An installed copy older than U1054 has no record to write.
if every_read and hasattr(secrets, "approve"):
    secrets.approve(secrets.interpreter())
    print("approved", secrets.interpreter(), flush=True)
print("done", sys.executable, flush=True)
