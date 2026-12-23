---
title: A genre `tag suggest --catalogue` offers from Discogs does not say it was the release's genre and not a style.
found: at the review of #1756, U1210, 2026-12-23.
issue: no
---

**The mechanism.** A file's `tag folder` record says under `word_kind` whether Discogs' word was the release's style or, for a release with none, its lone genre Hip Hop or Jazz. The suggestions keep each catalogue's answer as a source and a word alone (`_asked_from` in `src/cratekit/tagging/suggest.py`), so the kind is dropped there, and `tag backlog` and `tag campaign` read the same answer. `tag retag` has never recorded a source's word.

**Measured cost.** Driven through the lookup with a fake: Hip Hop with no style comes back as the genre Hip-Hop from the word Hip Hop, with nothing naming it a genre. A missing detail, never a false statement. The `tag backlog` and `tag campaign` halves were read and not driven.

**Closes when:** those answers carry the kind, kept out of the plan's digest as the answers' words are. Ledger only.
