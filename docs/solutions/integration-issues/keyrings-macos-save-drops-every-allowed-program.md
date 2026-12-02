---
title: "keyring's macOS save deletes and adds the item, so each save drops every other program allowed to read it"
date: 2026-12-01
category: integration-issues
module: "src/cratekit/core/secrets.py, src/cratekit/core/keychain_mac.py"
problem_type: integration_issue
component: credentials
severity: high
root_cause: third_party_behaviour
tags: [keychain, keyring, macos, unattended, night]
applies_when:
  - "More than one Python interpreter reads the same macOS keychain items"
  - "A credential is saved again, such as a provider session whose token refreshed"
  - "A run with nobody at the Mac reads the keychain"
symptoms:
  - "An unattended run sits for hours, then finishes the moment a person approves a SecurityAgent prompt"
  - "An item's modify date matches the minute the prompt was answered"
related_components:
  - "acquire"
  - "sync"
---

# keyring's macOS save drops every allowed program

## Problem

On 2026-11-30 the scheduled night pass started at 03:17 local and sat on a
SecurityAgent prompt until about six prompts were approved five hours later.
macOS keeps an access list per keychain item, one entry per program, and
Cratekit runs under three interpreters (the installed copy, the checkout, the
night's own). keyring's macOS backend saves by deleting the item and adding it
fresh (`keyring/backends/macOS/api.py`, `set_generic_password`), so each save
leaves an item that trusts only the interpreter that wrote it. The provider
session is saved whenever its token refreshes, so whichever interpreter
refreshed last locked out the other two, and keyring's reads always let macOS
ask, so a run nobody watched waited on the prompt indefinitely.

## Solution

U1013 makes the Security calls itself when keyring resolves its macOS backend
(`core/keychain_mac.py`): a save is `SecItemUpdate`, which keeps the access
list, and `SecItemAdd` only for an item that does not exist; a run with no
controlling terminal reads with the authentication UI attribute set to fail
and the legacy interaction switch off, so a read that would prompt answers
`errSecInteractionNotAllowed` at once and becomes `keychain-approval-needed`.
`crate keychain allow`, run by the interpreter that needs it, raises every
prompt at once at the start of a sitting.

U1052 then found every in place save refused with Security status -50
(`errSecParam`) on the Mac: keyring's `create_query` turns a Python `str` into
a CFString, and `SecItemUpdate` takes a value only as CFData. Both saves now
hand the value over as CFData holding its UTF 8 bytes, made with
`CFDataCreate` and wrapped as a `c_void_p`, since `create_query` would turn a
bare `int` address into a CFNumber.

U1054 then measured at sitting 116 that an in place `SecItemUpdate` of the
value alone also left the item trusting only the program that wrote it: the
night's and the installed copy's interpreters could no longer read it without
a prompt. `crate keychain allow` now records each interpreter it approved
(`keychain_programs`, paths only), and every save hands `kSecAttrAccess`, an
access object made with `SecAccessCreate` over
`SecTrustedApplicationCreateFromPath` for each approved interpreter on disk
and this one. A refused access object saves the value plainly and warns
`keychain-access-not-kept` by name. `scripts/keychain_access_probe.py`
measures the list across an update on a throwaway keychain.

## Prevention

- An in place update does not keep the access list on its own: a save names
  every approved interpreter in an access object, and the Security double
  drops the others on a plain data change, as the Mac does.
- Never save a keychain credential through `keyring.set_password` on macOS
  where more than one program reads it; go through `core.secrets.set`.
- A job that meets `keychain-approval-needed` must park, not fail its items:
  the job engine (`jobs_drive.drive`) parks any worker's item on that reason,
  so a resume after the allow redoes them.
- A Deny is `CredentialBackendUnavailable`, never `CredentialMissing`, since
  every credential caller reads missing as "not recorded".
- A value saved through the Security calls is CFData, never a `str`; the
  double of keyring's bindings refuses any other value with -50, as the real
  call refused a CFString at sitting 115 (its answer to a CFNumber is
  unmeasured), so the cloud suite catches the type.
- A refused save names its Security status in the warning, not the class
  alone, so a sighting is read from the record.
- A test of a keychain path binds a double at the Security boundary; the
  autouse keychain fixture switches the seam off, so no test reaches a real
  Mac keychain.
