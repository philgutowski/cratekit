# Auth, security, reliability and external integrations: deep dive

Read only review of commit `2e6a81278f50d96cbfc9ad34b21ce3b0594d7d41`. Paths run from the repository root and line numbers are at
that commit. **The owner** is the person whose library this is. **A builder** is an autonomous cloud session that takes a card
from the board and merges its own work. **The provider** is the streaming service the account lives on. Every finding is rated
against the real threat model: one Mac, one person and a few friends, a loopback service reached over a private network, and a
public repository.

**The short version.** The product itself is careful. The phone service, the secrets, the approvals and the file handling are
well built and tested. The weak parts sit around it: the lane that builds and releases the product trusts public text and an
unprotected branch, one provider call can wait for ever, and one normal day's work on the account already needs more calls than
an hour allows.

## What is there today

```mermaid
flowchart LR
  subgraph Phone["Paired phone"]
    P["Web app, token in local storage"]
  end
  subgraph Mac["The owner's Mac"]
    T["Private network front, HTTPS"]
    S["Loopback service, port 8473"]
    A["Answers store, hashed tokens"]
    C["crate verbs and gates"]
    G["Provider gate, one lock per machine"]
    K["macOS keychain"]
    L[("Library database and files")]
    D["launchd night pass"]
  end
  subgraph Net["Outside services"]
    X["Provider API"]
    W["Shop, catalogue and set pages"]
    R["Recognition service"]
    B["Backup remote"]
  end
  subgraph Build["Public repository"]
    I["Issues and comments"]
    Q["Builder sessions"]
    M["main and version tags"]
  end
  P -- "bearer token" --> T --> S
  S --> A
  S -- "approval bound to a digest" --> C
  D --> C
  C --> K
  C --> L
  C --> G --> X
  C --> W
  C --> R
  C --> B
  I -- "brief and protocol" --> Q -- "merges its own pull request" --> M
  M -- "install from a tag" --> C
```

Four trust boundaries matter.

1. **Phone to Mac.** A pairing code is exchanged once for a bearer token. The service listens on loopback only. A private network
   front adds HTTPS and decides which devices can reach it.
2. **Mac to the provider.** Every API call of the default client passes one gate that paces, counts and stops calls for the whole
   machine.
3. **Mac to everything else.** Shop pages, a recognition service, Bandcamp, command line tools and a backup remote, each with its
   own client.
4. **Public repository to Mac.** Issues and comments steer the builders, builders merge to `main`, and every installation comes
   from a version tag. This boundary is the newest and the least guarded.

### Every outbound client

Paths in this table are under `src/cratekit/`.

| Client | Time limit | Retry and pacing | On 429, 5xx or no network | On a hang | On a cut or changed answer |
|---|---|---|---|---|---|
| Provider API, `core/provider_gate.py`, `acquire/listing.py` | **none** | One call a second, budgets per hour, night and command. Reads retry 5 times, most writes once, creates and removals never | Breaker after six 429s in a row, then a 15 minute cooldown that outlives the process | **Waits for ever, holding the lock** (SEC-2) | Short listings and unknown shapes are refused by name |
| Provider media, `_vendor/downloader/download.py` | 45 s | 5 connection retries, outside the gate by design | A failed segment fails the track, except the last or only one | Bounded | **Accepted when cut** (SEC-4) |
| Shop, catalogue and set pages, `tagging/searchers.py:153-224` | 15 s | 429 waits 30 s, then 60 s, three attempts | Any other status reads as unreachable at once, and says so | Bounded | Unknown layout is its own answer, never "no result" |
| Recognition, `intake/acrcloud.py` | 30 s | Per run and monthly budgets | Stops after 5 unanswered in a row | Bounded, but its local helper process is not | Unreadable counts as unanswered |
| Bandcamp, `acquire/bandcamp.py` | 60 s | None | Refused by name, with no address in the text | Bounded per read | An unreadable archive is refused |
| Search and set downloads, `acquire/fallback.py`, `intake/fetch.py` | 180 s, 900 s, 3,600 s | The tool's own | The tool's exit code | Killed at the limit | Left to the tool |
| Backup, `modules/tools/backup.py:1009-1017` | **none** | The tool's own | The tool's exit code | Runs until somebody stops it (SEC-9) | Left to the tool |
| Release check, network front, remote list | 5 to 10 s | None | Reads as unknown | Bounded | Reads as unknown |

So there is one good policy for web pages, one good policy for the provider with a hole in it, and no rule that a new client must
have either. TLS verification is never turned off in shipped code.

## What is sound

**The phone service** (short file names are under `src/cratekit/swipe/`)

- It listens on loopback and no flag can move it (`src/cratekit/swipe/service.py:80-82`, `:633-634`, test at
  `tests/test_swipe_service.py:618`).
- Authentication sits in one place, ahead of every route except pairing and the static files (`service.py:289-296`). A contract
  test walks every guarded route and expects a 401 (`tests/test_swipe_service.py:610-613`).
- Tokens hold 256 random bits, only a hash is stored, and the comparison is constant time over every phone, revoked ones included
  (`src/cratekit/swipe/phones.py:178-182`, `:187-198`).
- The pairing code has eight digits, lives five minutes and dies after five wrong tries (`phones.py:36-40`, `:158-175`). The
  service also stops after ten wrong codes in ten minutes (`service.py:95-97`).
- One phone cannot speak for another: a batch naming a different phone is refused whole (`service.py:437-439`), and history and
  waiting counts are read for the token's phone only (`:447-487`).
- Rights are checked when the act happens, not when the page loaded. `approve.py:135-176` reads revocation, the plan's digest and
  the removal cap again under one lock. `landing.py:210-261` does the same for a landing, which is off for every phone until the
  Mac turns it on.
- Files are served only when they resolve to a direct child of their folder (`service.py:201-224`, `:560-574`). The page has a
  strict content policy (`src/cratekit/swipe/web/index.html:10`), and request addresses are kept out of the log because they can
  name a track (`service.py:623-624`).

**Secrets**

- Credentials live in the keychain. There is no silent fallback to a file, and the environment is read only when the user opts in
  by name (`src/cratekit/core/secrets.py:21-24`, `:56-59`).
- The provider session exists as a file only during one drive, owner readable only, removed in a `finally`, and leftovers of a
  killed process are swept (`src/cratekit/acquire/provider_session.py:98-122`, `:210-226`).
- Child processes get an environment with credentials stripped (`src/cratekit/core/binaries.py:215-232`).
- Folders and files are made owner only whatever the umask is (`src/cratekit/core/config.py:857-881`).

**Unattended writes.** Applying on its own is off as shipped (`src/cratekit/core/config_schema.py:620-623`). When it is on, the
answer is bound to the digest the run offered, the backup ages are read every time (`src/cratekit/swipe/auto_apply.py:237-255`),
and removed files go to the Trash with a record that `crate restore` reads.

**Input handling.** I found no shell use, no unpickling and no `eval` of outside data. There is no XML parser in authored code,
so entity expansion does not apply. SQL built from pieces uses constants and bound values. Archive members keep only their base
name, so none can land outside (`src/cratekit/acquire/bandcamp.py:401-434`). The Bandcamp session goes to an allow list of hosts
(`:58-59`, `:170-176`), and on loopback its cookie did not follow a redirect to another host. Remote art is decoded in full with
Pillow's own size guard left on (`src/cratekit/core/art.py:115-134`).

**Supply chain, the good half.** The vendored tree is confined, patched by a script with anchored patches, and keeps its licence.
The release workflow is started by hand, bound to the commit that was judged, gives write rights to one job only, and passes
inputs through the environment (`.github/workflows/release.yml:58-65`, `:96-103`, `:119-131`). The hooks are local, so they pull
no third party code.

**Trade-offs that are fine as they are.** There are no users or roles beyond the phones, which is the right size for one
household. The service runs on Python's own threaded server, which is enough while it stays off the open internet. Any program
running as the owner can already read what the service holds, so hardening against that would buy nothing. Media downloads bypass
the gate, since they go to a content host and not to the account's API.

## Findings

### SEC-1. The build lane decides who wrote a comment from the comment's text

- **Severity:** CRITICAL on this review's scale, because a person with no access to the repository can use it today. I found no
  sign that anyone has.
- **Status:** NEW. R-1038, R-1039 and R-1279 record the same reader mixing up builders and the owner. None considers a stranger,
  and I found no decision that accepts it.
- **Evidence:**
  - `scripts/board.py:1427-1481` decides the state of a card from the text of its comments. GitHub's answer names each author and
    the author's tie to the repository, and neither field is read anywhere in the file.
  - The written protocol and two skills read comments the same way: `docs/METHOD.md:367-372`, `docs/decisions-page.md:46-47`,
    `.claude/skills/cloud-unit/SKILL.md` and `.claude/skills/attended-orchestrator/SKILL.md`.
  - Measured offline, with made up comments passed to the real functions: the author makes no difference to the result. What each
    kind of comment can do was given to the owner and is left out here.
  - Measured over REST, counts only: the repository is public and no interaction limit is set, so anyone may comment. The owner's
    account posted all of the last 300 comments, so a filter on the author would have dropped none of them.
  - The cause is a change of setting. The protocol was built on 2026-10-27 in a private repository (commit `31d1dd0e4`). It
    became public on 2026-11-02 (`docs/restart/u172.md:72-74`), and I found no record that anybody reviewed what that changes.
  - What stands in the way today is a session's own judgement, which its harness tells to treat such text as untrusted, and a
    reviewer agent whose definition says nothing about hostile input. I did not test whether a builder would follow planted text.
- **Why it matters as the code grows:** This queue is how the product is built, at a pace of 1,725 commits in the last 14 days.
  More cards and more builders mean more sessions reading public text with nobody watching. Each of them can write to `main`
  (SEC-3).
- **Recommended fix:**
  1. In `load_comments`, keep only comments whose `author_association` is `OWNER`, and print how many were set aside. Test it in
     `tests/test_board_cloud.py` with the same text under two authors. **This step comes first.**
  2. Give the skills and agents one command, for example `board.py comments N`, in place of their own `gh api` lines, so the rule
     has one home.
  3. Limit comments to collaborators in the repository's settings. GitHub's limit expires, so it backs up the filter and does not
     replace it.
  4. Later, give builders an identity of their own. The marker in the text then stops being an identity at all, which also closes
     R-1039 and R-1279.
- **Effort:** S for steps 1 to 3, M for step 4.
- **Risk of ignoring it:** a stranger's words reach a session that can change the code every installation runs.

### SEC-2. A provider call has no time limit, and it holds the machine's only provider lock while it waits

- **Severity:** HIGH, for what it stops rather than for how often. I found no record that it has happened.
- **Status:** NEW.
- **Evidence:**
  - `src/cratekit/core/provider_gate.py:1146` sends the request inside the lock taken at line 1092. The wrapper passes the
    client's arguments on and adds no limit (1184 to 1185):
    ```python
    def gated(method: Any, url: Any, *args: Any, **kwargs: Any) -> Any:
        return self.call(lambda: original(method, url, *args, **kwargs), identity=identity)
    ```
    The word "timeout" does not occur anywhere in the installed client library (0.8.11).
  - The module says a lock wait "parks rather than hangs" (16 to 18). That is true of whoever waits, and tested
    (`tests/test_provider_gate.py:534`). It is not true of the call that holds the lock.
  - Proven on loopback with the real client behind the real gate, against a listener that accepts and never answers. After 60
    seconds the call was still waiting and the lock was still held.
  - The code around it already assumes limits exist. `src/cratekit/acquire/listing.py:115-116` retries because "the client raises
    rate limits, timeouts and server errors". The account adapter plans for writes that time out
    (`src/cratekit/modules/outbound/tidal_account.py:35-38`, `:1246`, `:1407`). With no limit set, a silent provider never
    becomes the timeout they plan for.
  - The lesson is written down next door, in `src/cratekit/tagging/searchers.py:123-124`: "A request with no timeout blocks for
    ever, which looks exactly like work."
  - What follows a hang: every other process that needs the account waits two minutes and then parks, told to wait for the holder
    (`provider_gate.py:865-876`, `:897`). The pass keeps the staging lock, which by design no timeout can tell from a slow pass
    (`src/cratekit/core/staging_lock.py:17-20`). The app sets no limit on a pass
    (`app/Sources/CrateEngine/PassRunner.swift:15-17`). The night writes its record only when it ends, so nothing tells the owner
    (SEC-9).
- **Why it matters as the code grows:** 80 files in 11 packages already depend on the account behind this gate (counted by
  import). Every new unattended job adds a chance to meet a silent connection and one more thing that stops with it.
- **Recommended fix:** set a default in `gated`, `kwargs.setdefault("timeout", (10, 60))`, with both numbers in `[provider]`. One
  place covers every client, because a test already pins client construction to two sites (`tests/test_provider_gate.py:717-725`)
  and both attach the gate. Listings then retry by themselves. Creates and removals are already never sent twice. Add a loopback
  test with a listener that never answers, and drive one add that times out through the real client. As a second step, write the
  call's start time beside the process id in the lock file (line 879), so a refusal can say how long the holder has been out.
- **Effort:** S.
- **Risk of ignoring it:** one dead connection, for example after the Mac sleeps, stops downloads, the nightly pass and every
  account feature until a person notices and kills the process.

### SEC-3. `main` and the version tags are unprotected, and `crate doctor` recommends the highest tag it sees

- **Severity:** HIGH.
- **Status:** NEW as a risk. `docs/restart/u1181.md:8` noted the missing protection on 2026-12-22 as something the release
  workflow could rely on. I found no record that weighed it.
- **Evidence:**
  - Read over REST: `main` is `protected: false`, there are no rulesets, and immutable releases, secret scanning, push protection
    and dependency security updates are all off.
  - Installs come from tags (`README.md:43`, `:56`). `src/cratekit/cli/doctor_model.py:400-416` lists every tag with
    `git ls-remote --tags`. `src/cratekit/cli/doctor_state.py:765-775` and `:795-803` take the highest `vX.Y.Z` and print the
    command that installs it. Nothing checks that a release was published for the tag, that the tag is on `main`, or that it is
    signed. The tag I read, `v0.25.0`, is not signed.
  - Builders act under the owner's account: it opened all of the last 100 pull requests. The release steps push `main` and a tag
    from an ordinary session (`scripts/release.py:573-575`), so the right to publish is not kept apart from the right to build.
  - `.github/workflows/ci.yml:20-24` sets no `permissions:`. The other four workflows do.
  - Counter evidence: the documented path is careful. `scripts/release.py:13-20` refuses a dirty or moved `main`, and the skills
    forbid a force push. It is the only path written down, and not the only one open.
- **Why it matters as the code grows:** One tag reaches every installation through `doctor`, and the upgrade runs as the user,
  beside the keychain and the library. The more builders and friends there are, the more places a mistake can start from and the
  more it reaches.
- **Recommended fix, in this order:**
  1. Settings only, today: forbid deletion and force pushes on `main`, and forbid moving or deleting `v*` tags. Turn on immutable
     releases, secret scanning and push protection. Nothing in the repository force pushes `main`, so this should break nothing.
     Dry run the release workflow afterwards.
  2. Add `permissions: contents: read` to `ci.yml`.
  3. Have `doctor` read published releases in place of tags, and refuse one whose commit is not on `main`.
  4. Require CI on `main`. One change has to come first: 175 commits went straight to `main` in the last 14 days, 172 to number
     residuals and 3 to cut releases. Number a residual inside its merge, or let one named actor pass.
  5. Give builders an identity that cannot create `v*` tags (SEC-1, step 4).
- **Effort:** S for steps 1 to 3, M for steps 4 and 5.
- **Risk of ignoring it:** one confused or misled session can rewrite `main`, or offer every user a version nobody reviewed.

### SEC-4. A download that is cut short can be accepted as the whole track

- **Severity:** MEDIUM. No library data is lost, but a damaged file is filed as good.
- **Status:** NEW. R-1561 (`docs/ledger/R-1336-R-1574.md:4636`) names this code in passing and says the case "was not driven". It
  is driven here.
- **Evidence:**
  - `src/cratekit/_vendor/downloader/download.py:294` forgives a failed address when it is the last one:
    ```python
    if not result_dl_segment.result and (result_dl_segment.url is not urls[-1]):
    ```
    A track served as one file has one address, which is also the last.
  - The true size is already read, at lines 229 to 234, for the progress bar only.
  - The landing check reads the header and no further: `codec_of` and `landed_file` in `src/cratekit/acquire/vendored.py:594-615`
    and `:656-701`, reached by every landing through `checked_landing` (`src/cratekit/acquire/cli.py:472-492`). Its docstring
    expects a truncated file to be unreadable. A file cut after its header reads well.
  - The right check exists and is used elsewhere. `pcm_digest` refuses a file that decodes shorter than its header declares
    (`src/cratekit/analysis/decode.py:344-349`), and only `src/cratekit/intake/one_recording.py:234` calls it.
  - Proven on loopback with a made up 60 second lossless file under the strict policy. Cut once near the end, it was accepted and
    decodes to 45.0 s. Cut twice, at 60 and 50 percent, it was accepted and decodes to 14.9 s.
- **Why it matters as the code grows:** more tracks and more unattended downloads mean more cut connections, and nobody listens
  to each file. The loss is found on a deck.
- **Recommended fix:** in `checked_landing`, compare the decoded length with the declared one for lossless files, reusing the
  rule at `decode.py:344-349`, and treat a short file as a failure to try again. This covers every adapter, at the price of one
  decode per landing. Then compare the size at the source as a numbered patch to the vendored tree. Keep the cuts above as tests.
- **Effort:** S.
- **Risk of ignoring it:** a few tracks end early, tagged, analysed and filed as whole.

### SEC-5. One normal day already uses more than an hour's allowance, because cost follows the number of playlists and not the number of changes

- **Severity:** HIGH.
- **Status:** KNOWN AND ACCEPTED in its parts, NEW as a whole. R-1242 accepts reading each pair twice. R-2817, R-2826 and R-2828
  raised one budget after another. No entry adds them up.
- **Evidence, from the last two recorded sittings in `docs/cutover.md`:**

  | Step | Calls | What changed |
  |---|---|---|
  | Pairs, first run, 240 pairs (`:4357`) | 1,010 to plan, 978 to check | 15 tracks added to one playlist |
  | Pairs, second run (`:4366`) | 67 to plan, 978 to check | 6 tracks added to the same one |
  | Account mirror (`:4371`) | 1,025 to plan, 1,069 to write | 29 tracks added, one playlist made |
  | Removed tracks, the day before (`:4318`) | 2,736 | 775 playlists read, nothing offered |

  - The pairs and the mirror alone came to 5,127 calls on one day. With the removed track check, a full round is 7,863. The live
    limit is 5,000 an hour, of which reads may use 3,750 (`docs/cutover.md:4206`). The shipped default is 1,500
    (`src/cratekit/core/config_schema.py:514`).
  - An earlier pass took 3 hours 24 minutes. "About two hours of it was waiting on the hour's call limit"
    (`docs/cutover.md:4214`).
  - The check before a write reads every pair again, whichever side is written (`src/cratekit/sync/pair_check.py:254-255`, loop
    at 308 to 316). The mirror reads each recorded playlist on every run (`src/cratekit/organize/account_mirror.py:802-804`).
  - A shared store of held reads exists, `src/cratekit/sync/removed_kept.py`, and it works: the second pair run planned with 67
    calls in place of 1,010. Three verbs use it. The mirror does not, and the check does not.
  - Why this is harder than it looks: the provider can change a track inside a playlist and leave the playlist's count and time
    stamp as they were (`src/cratekit/sync/pair_held.py:25-31`), so a held read can look current when it is not. The check has
    caught this twice on the live account (`docs/cutover.md:4075`, `:4124`). It should get smaller, not go away.
- **Why it matters as the code grows:** the cost is about four calls a pair for each reading. With ten times the playlists, the
  same work is about 78,000 calls, more than 15 hours at the live limit. Every new account feature draws on the same hour.
  Raising the limit raises the one risk the gate exists to avoid: the rate limit trip of 2026-11-12 followed about 7,800 calls in
  twenty minutes (`docs/restart/u278.md:1-8`).
- **Recommended fix:** one account snapshot that every engine reads and no engine owns.
  1. (S) Do not read a pair again before the write when it has nothing to write on either side, and a fresh listing of the
     account still shows the count and stamp its plan was made under. That listing serves 50 playlists a call
     (`src/cratekit/acquire/listing.py:55`), so about 16 calls for 775 playlists. Pairs that do write are still read afresh. Keep
     R-1242's exception for pairs that are new or unmarked.
  2. (M) Move the held reads out of `sync` to sit beside `acquire/listing.py`, and have the mirror read through them.
  3. (S) Add a test that counts calls on a fake account of 240 playlists with one changed, and fails above a stated bound. This
     is the guard that ties cost to change from then on.
- **Effort:** M. Step 1 alone is S and should save most of the 978 calls of each check.
- **Risk of ignoring it:** passes that take an evening, a night pass that cannot finish, and steady pressure to raise the limit
  until the provider blocks the account.

### SEC-6. The provider is one unofficial door, and the spare key has never been tried

- **Severity:** MEDIUM. Acquisition would stop. Nothing would be lost.
- **Status:** KNOWN AND OPEN (R-2196, R-2197, R-2199, R-2201). Growth changes the sums.
- **Evidence:**
  - `docs/adapters.md:12-13`: when a provider change breaks the vendored downloader, "the recovery is switching to another
    adapter, not patching it".
  - That adapter has only run against a stand in, never the installed package (R-2196). The gate neither counts nor paces its
    calls (R-2197, `src/cratekit/acquire/streamrip.py:209-212`). An expired session is refused in place of being refreshed
    (R-2199). Its files land without tags (R-2201). All four are open, in `docs/ledger/R-2021-R-2281.md` at lines 3617, 3648,
    3689 and 3730.
  - Both adapters use the same provider, so the seam protects against a broken tool and not a closed door.
  - The good half: only four authored files import the client library itself, and 17 more import a wrapper of it. Counted by
    import, 80 files in 11 packages reach the provider in all, most of them through typed interfaces.
  - A changed answer is named when met (`src/cratekit/acquire/listing.py:103-105`). I found nothing that looks for one before a
    real run does.
  - If the door closed, downloads, label sweeps, account hearts, paired playlists, the mirror and the removed track check would
    stop. The library, tagging from shop pages, analysis, exports, the phone and all rekordbox work would go on.
- **Why it matters as the code grows:** the busiest source files of the last 14 days are all on the account side, so the part
  that would stop is the part that changes most.
- **Recommended fix:** run the second adapter once, attended, on the installed package into a scratch folder, and close R-2197
  before relying on it. Add a weekly read only shape check, one small call for each shape the product depends on, and let
  `doctor` say when each last passed. Hold the four importing files at four with a test.
- **Effort:** M.
- **Risk of ignoring it:** the day the provider changes, the recovery turns out to be a project and not a switch.

### SEC-7. Nothing limits how many tracks an unattended run may remove

- **Severity:** MEDIUM.
- **Status:** NEW. `CLAUDE.md` records the owner's decision for this verb and its safeguards. A count is not among them, and I
  found no entry that weighed one.
- **Evidence:**
  - `src/cratekit/swipe/auto_apply.py:233-258` (`_drive`) checks the exit code and the gate's name, then answers whatever digest
    the run offered. It never looks at how much the plan holds.
  - `src/cratekit/swipe/plan.py:285-318` offers every waiting dislike that passes its rules, with no ceiling. A search of
    `swipe`, `deletion` and `sync/removed.py` for a limit found none.
  - The safeguards are real: off as shipped, folders whose tracks are never removed, a rehearsal on a copy every time, Trash in
    place of deletion, a restore record, backups under five days old. But the rehearsal proves only that the plan does what it
    says. It does not ask whether the plan is reasonable.
- **Why it matters as the code grows:** more phones and more sources of dislikes feed one automatic removal. A bug or a lost
  phone then shows up as a large and perfectly rehearsed plan.
- **Recommended fix:** add a setting, for example 25 removals. Above it, leave the run at its gate. The state (`AT_GATE`, line
  251) and the phone's Approve button already exist. Test with one more dislike than the limit.
- **Effort:** S.
- **Risk of ignoring it:** a long evening of restoring tracks, with playlists to check by hand.

### SEC-8. What was tested is not what a friend installs

- **Severity:** MEDIUM.
- **Status:** KNOWN AND ACCEPTED (`docs/DEVELOPING.md:22`: "No lockfile: the bounds are the lock"). Worth another look now that
  other people install it.
- **Evidence:**
  - 6 of 19 core dependencies have no upper bound (`pyproject.toml:40-43`, `:50-51`), and none of the analysis and vocals extras
    has one (`:121-127`).
  - One of the six, `keyring`, is used through a private module (`src/cratekit/core/keychain_mac.py:82`), which a new release may
    move without notice.
  - The nightly battery restores a cached environment keyed on `pyproject.toml` (`.github/workflows/macos-battery.yml:47-54`), so
    it tests the versions of the day that file last changed. A new install gets today's.
  - The cost has been paid once. Two machines ran different versions of one dependency, a test read differently on each, and that
    "stopped a release cut" (R-2624, `docs/ledger/R-2603-R-2898.md:342`). U1174 then bounded that dependency and one more, and
    `doctor` now names an installation outside the bounds.
- **Why it matters as the code grows:** each dependency and each installation multiplies the pairs of versions nobody has run.
- **Recommended fix:** keep the bounds for development. At each release, save the battery's exact versions as a constraints file
  on the release, and have the README and `doctor` install with it. Run the battery once a week with a fresh environment to see
  breakage early.
- **Effort:** S.
- **Risk of ignoring it:** a working release stops installing, or stops reading the keychain, on a day nobody changed anything.

### SEC-9. No rule says an outside call must end, and a night that hangs says nothing

- **Severity:** MEDIUM. This is the pattern SEC-2 is one case of.
- **Status:** NEW. R-2119 covers one case, the backup listing.
- **Evidence:**
  - 4 of 17 `subprocess.run` calls have no time limit: `src/cratekit/intake/acrcloud.py:176`,
    `src/cratekit/intake/rehearsal.py:113`, `src/cratekit/modules/tools/backup.py:1014` and
    `src/cratekit/modules/tools/mastering.py:264`. Some of these run long on purpose, and nothing says which.
  - `doctor` gives the last night the same quiet status in every state and never compares its age with the schedule
    (`src/cratekit/cli/doctor_state.py:959-990`). A night that stopped does raise a notice in the app
    (`app/Sources/CrateEngine/SyncSaid.swift:366-386`). A night that hangs writes nothing, so yesterday's line stays.
  - The menu's list of running jobs carries no start time (`src/cratekit/cli/status_glance.py:154-163`), and the two launchd logs
    only ever grow (`src/cratekit/core/state_files.py:420-430`).
- **Why it matters as the code grows:** each integration repeats the choice from memory, and each unattended job adds one more
  thing whose silence looks like success.
- **Recommended fix:** a guard test in the style the repository already uses. It walks the source for child processes and network
  calls, and asks for a time limit or a line on a short list saying why there is none. Write the night's record when it starts as
  well as when it ends, and let `doctor` warn when the schedule is on and the record is more than a day old.
- **Effort:** S.
- **Risk of ignoring it:** the owner learns that nights stopped running from the music that is missing.

### SEC-10. A phone's token never ends by itself, and a few small doors are open

- **Severity:** LOW.
- **Status:** NEW, except the page's missing time limits (R-2248, R-2347).
- **Evidence:**
  - A token lasts until somebody revokes it (`src/cratekit/swipe/phones.py:187-198`). A phone that only reads leaves no trace,
    because "last heard from" counts answers and dealt cards (`:222-237`).
  - The Mac trusts whatever listens on the port: `probe` accepts any 200 answer (`src/cratekit/cli/swipe_login.py:105-114`).
  - `Host` and `Origin` are not checked. Everything but pairing still needs a token, so the effect is a nuisance.
  - A request without a token opens the store before it is refused (`src/cratekit/swipe/service.py:308-316`), and threads have no
    ceiling (`:627-631`). I measured a median of 0.35 ms an open, fine on a private network.
  - Only the guide says never to publish the service on the open internet (`docs/GUIDE.md:4478-4479`).
- **Why it matters as the code grows:** phones gained the right to approve removals and landings within a month. Each new right
  makes a forgotten phone worth more.
- **Recommended fix:** keep and show a last seen day for each phone, and expire one unseen for some months. Have `probe` ask a
  guarded route without a token and expect the service's own refusal. Refuse a `Host` that is neither loopback nor the network
  front's own name. Let `doctor` read the front's state and warn when it is public.
- **Effort:** S for all of it.
- **Risk of ignoring it:** a phone sold or lost keeps its rights until somebody remembers it.

### SEC-11. Personal detail reaches the public repository, and the scan cannot see it

- **Severity:** MEDIUM, because what is published cannot be taken back.
- **Status:** NEW. R-2025 and R-2026 record limits of the scan's name matching. Neither covers this.
- **Evidence:**
  - The rule is clear: "no personal data" (`docs/METHOD.md:500-501`). The scan passes today, because it looks for credentials,
    paths and names it was told about.
  - Where most commits are made it is told about none. In a cloud session only declared names count
    (`scripts/scan_repo.py:213-216`), and nothing in the repository's scripts, skills or workflows declares any.
  - It reads the current tree and never the history (`:675-694`).
  - `docs/cutover.md` is a dated record of one person's library and account: 136 sittings in 945,655 bytes. Further detail is
    given to the owner directly.
  - What is not there matters as much: I found no email address, the scan finds no credential, and network names are
    placeholders.
  - The people a favourite can belong to are constants in code (`src/cratekit/favorites/people.py:20-26`), so the product fits
    one household and cannot be set up for another.
  - `README.md:26` still asks for "access to the private GitHub repository".
- **Why it matters as the code grows:** every sitting adds to the diary, and every feature built on the constants makes them
  harder to move.
- **Recommended fix:** move the sitting record to a private repository or the owner's own disk, and keep only what a unit needs
  in the public tree. Move people from code to configuration, with neutral names in tests. Give cloud sessions the declared names
  through their environment, never through a file in the repository. Correct the README.
- **Effort:** S for the scan and the README, M for people and the sitting record.
- **Risk of ignoring it:** a public and searchable diary of a private library, which grows by itself.

### SEC-12. The credential scrubber is a list of known names, and older files may still hold a session identifier

- **Severity:** LOW.
- **Status:** KNOWN AND OPEN (R-3157, R-3158, `docs/ledger/R-2899-R-3162.md:4904`, `:4916`).
- **Evidence:** `without_credentials` cuts an address whose query names a credential it knows
  (`src/cratekit/core/cause.py:1349-1376`), and every refusal passes through it (1426, 1460). A credential spelled another way
  passes. The leak was real: R-3149 found the identifier in ten live log entries and closed that case. R-3158 lists four more
  kinds of file that older builds wrote, which nobody has yet read.
- **Why it matters as the code grows:** each new client brings its own spelling.
- **Recommended fix:** take the opposite default and cut the whole query from any address in an error, with a short list of what
  may stay. Then let one attended pass rewrite those older files, counting and never printing.
- **Effort:** S.
- **Risk of ignoring it:** a session identifier in a pasted error or a shared log.

## What breaks first at scale

1. **The provider's hourly allowance (SEC-5).** It is already the limit. Twice the playlists means hours of waiting each day, and
   ten times does not fit in a night.
2. **Trust in the build lane (SEC-1, SEC-3).** The exposure grows with the number of builders and cards, not with the number of
   users.
3. **Silent stops (SEC-2, SEC-9).** Every unattended job added is one more that can hang without a word.
4. **Dependence on one provider (SEC-6).** Each account feature widens what one outside change can stop.
5. **Installations (SEC-8).** The gap between what was tested and what gets installed grows with every person who installs and
   every week since the last change.
6. **Quality of unattended work (SEC-4, SEC-7).** Rare faults become regular ones when the counts grow and nobody is looking.

The phone service is not on this list. Nothing I read there gives way at several times today's phones.

**What to do first.** SEC-1 steps 1 and 3, SEC-2, and SEC-3 steps 1 and 2 are each small. Together they close the serious part of
this domain. SEC-5 step 1 comes next. SEC-5 step 2 is the only structural change here, and it is worth making before another
feature reads the account.

## Not checked

- I ran no test, no `crate` command and no provider call. I drove single functions from scratch scripts, on loopback or on made
  up data. Nothing ran on macOS, so keychain, launchd and app behaviour are read from code.
- Whether a builder would act on planted text (SEC-1), and whether the builders' own platform limits what they may push (SEC-3).
- The repository's default workflow permission, its collaborators and its vulnerability alerts. GitHub refused those reads.
- Whether a sleeping Mac really leaves a connection silent (SEC-2). I proved the wait, not the cause. That launchd will not start
  a second night while one hangs is general knowledge, not a test.
- Cuts inside tracks served in many segments (SEC-4), read in code only. The git history for old secrets. I found no record of
  such a scan before the repository became public, and one is worth running once.
- Known vulnerabilities in the installed dependencies, which needs a network lookup. The figures for ten times the data are
  arithmetic from today's counts, not a load test.
