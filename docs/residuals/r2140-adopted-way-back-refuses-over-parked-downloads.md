---
title: The adopted binding's way back refuses over the download its own mismatch parked
found: at the review of #1130, R-2140, 2026-11-30.
issue: no
---

**The mechanism.** Over an adopted binding taken under the wrong login, a
download (and since R-2138, a hearts sweep, an export or a label import) parks
on `provider-account-mismatch`, whose step sends the person to
`crate account rebind`. The rebind now refuses over that blocked
`acquire.download` job as open account work, and its first step, resume, parks
again on the same mismatch. The person must cancel the download, and the rebind
then retires it for good, so those downloads are queued again by hand.

**Measured cost.** Driven at review round one with the real mismatch cause set
on a blocked download by hand: the rebind exited 30 naming the job. The
download handler parking it, and the resume parking again, were read, not
driven. The step in `account_binding`'s mismatch message does not say a parked
download must be cancelled first.

**Closes when:** the rebind over an adopted binding treats work parked on the
binding's own mismatch as the way back's to release (or the mismatch's step
names the cancel), decided as product behaviour, with a test.
