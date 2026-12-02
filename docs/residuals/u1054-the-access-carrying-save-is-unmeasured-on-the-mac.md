---
title: The access carrying keychain save is unmeasured on the Mac, and a refused access warns on every save
found: at the build and the review of #1330, U1054, 2026-12-02.
issue: no
---

**The mechanism.** U1054 saves a keychain item with `SecItemUpdate` (or
`SecItemAdd`) carrying `kSecAttrAccess`, an access object made with
`SecAccessCreate` over `SecTrustedApplicationCreateFromPath` for every
approved interpreter on disk. The cloud has no Security framework, so three
things are unmeasured: whether `SecItemUpdate` takes `kSecAttrAccess` at all,
whether changing an item's access list needs the owner's authorization (a
prompt, or `errSecInteractionNotAllowed` with nobody there), and whether the
key partition list still asks. The policy chosen conservatively: an access
carrying save the keychain refuses, `errSecInteractionNotAllowed` included,
falls back to the plain save with interaction still not allowed, so the
refreshed value is stored and the run warns `keychain-access-not-kept` by
name, rather than losing a refresh token the provider may already have
rotated. A Deny is never asked a second time.
`scripts/keychain_access_probe.py` measures the access list across an update
with the `security` tool on a throwaway keychain, the nearest the tool comes;
it does not call `SecItemUpdate` from a Python interpreter.

**Measured cost.** Not driven. If macOS refuses the access change on every
unattended save, every night that refreshes the session warns
`keychain-access-not-kept` and the other interpreters need `crate keychain
allow` again, as before U1054, but named rather than silent.

**Closes when:** A251 (#1249) steps 2 and 3 read on a copy carrying U1054: a
refresh from one interpreter shows no `keychain-access-not-kept`, and `crate
doctor` from the other two reads every item readable with no prompt; the
probe's three lists are written in that sitting's record. Ledger only, since
A251 is already open for it.
