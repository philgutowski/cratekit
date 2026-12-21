---
title: "keyring's macOS save deletes and adds the item, so each save drops every other program allowed to read it"
date: 2026-12-01
category: integration-issues
module: "src/cratekit/core/secrets.py, src/cratekit/core/keychain_mac.py, src/cratekit/acquire/provider_session.py"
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
(`core/keychain_mac.py`): a save is `SecItemUpdate`, never a delete and an
add, and `SecItemAdd` only for an item that does not exist; a run with no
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

U1061 then measured at sitting 118 that the access object did not hold
either: the save raised one login password dialog per program, with
interaction not allowed and only Allow offered (a request to change the
item's access), and after three Allows the other interpreters still could
not read it. No in place change has been seen to keep the others, so an
update never carries an access object, and a save reads first with
interaction not allowed: the value already held changes nothing; an absent
item is added naming every approved interpreter still on disk; an existing
item another one may read is left untouched by a refresh and by any save
with nobody at a terminal (`KeychainSaveHeld`, so a refreshed provider
session is reported not stored and the next run refreshes again, as runs did
for days while U1052's -50 refused every save), and changed in place with
`keychain-access-not-kept` naming it only when a person records a value at a
terminal. The probe no longer changes an access, which
asked for its throwaway keychain's password; it prints what each program's
read answers after a value change, beside the decrypt and partition lists.

U1165 then kept the refresh U1061 held back: `secrets.set(...,
refresh=True)` keeps it in an item of the interpreter's own,
`provider-session@` and a digest of the interpreter's path, added with no
access object (so trusting its writer alone) and changed in place, every
call with interaction not allowed, and never named in the presence index, so
`crate keychain allow` and doctor never read it. It holds the digest of the
shared value it refreshed beside the value, and `secrets.get` answers it
only while that digest is the shared item's, so a `crate login` since makes
it stale; an own item that is unreadable or refused reads as the shared
value. A provider refusal of it at an account verb's login falls back to the
shared item and replaces it; a download has no such fallback. An own item
the keychain will not let its Python read or change is never changed, and
its refusal, and the warning, name the item to delete in Keychain Access.
The base is the shared value the run refreshed from, never the one at write
time: a `crate login` landing while a run is open would otherwise stamp the
run's stale refresh as a refresh of the login, answered over it (round two
of the review). An unattended add now runs under the
legacy interaction switch off, so no first add raises the unlock dialog with
nobody there.

## Prevention

- No in place update keeps the other programs, with an access object or
  without, and an access object on an update raises a dialog even
  unattended: never change an item another approved interpreter reads
  without a person there, and the Security double drops the others on every
  update and counts the dialogs, as the Mac does (U1061).
- A value only one interpreter reads goes in an item only that interpreter
  writes (the own copy behind `secrets.set` and `get`), never in the shared item, and is never listed
  in the presence index, or every allow and doctor run reads, and prompts
  for, another Python's item (U1165).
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
