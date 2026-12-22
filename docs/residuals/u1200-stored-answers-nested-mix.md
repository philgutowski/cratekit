---
title: An answer already given about a file whose mix name holds brackets of its own is asked again or stalls after U1200
found: at the review of #1704, U1200, 2026-12-22.
issue: no
---

**The mechanism.** A candidate's identifier and a question's identity are made from the title split, which now reads `Tide Line (Orla (Sund) Remix)` as `Tide Line` and `Orla (Sund) Remix`. A row that spells the mix inside its title asks a new question. A row whose version is its own field asks the same question, but an accepted answer names the file by its old identifier, which `current_option` does not carry forward. A pass frozen by an older build keeps the old split too, so landing it on this one leaves the file out of the account playlist that asked for it.

**Measured cost.** Driven at the review on made up tracks: two accepted answers went from `verdict-accepted` to `candidate-gone` with the warning `verdict-unapplicable`, which `review clear` settles; a rejection held; the frozen pass put the file in the batch playlist and named it in the warning. Nothing is lost or written wrongly, and each happens once. Whether the live store holds such an answer was not measured.

**Closes when:** a stored answer of this shape is found live and carried forward, or none is after a few passes. Ledger only.
