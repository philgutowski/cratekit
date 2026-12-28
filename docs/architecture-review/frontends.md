# Front ends: deep dive

Read at commit `2e6a81278`. Short names used below: `web/` is `src/cratekit/swipe/web/`, a bare Swift file name is a file in
`app/Sources/CrateEngine/`, and `CratekitBar/` is `app/Sources/CratekitBar/`.

**Score: 3 of 5.** The parts that guard data are well made. The parts that a new screen, a new panel or a new kind of answer must
touch are kept by hand, and the most recent additions already show it.

## What is there today

There are three interfaces over one engine.

| Interface | Size | How it is built |
|---|---|---|
| Phone page | 3,597 lines of JavaScript in 9 files, `app.css` 726, `index.html` 219 | plain ES modules, no build step, installed on the phone's home screen, works offline |
| Menu bar app | 9,154 lines of Swift: `CrateEngine` 7,759 in 31 files, `CratekitBar` 1,395 in 7 files | SwiftPM, no Xcode project, runs `crate --output json` as a process |
| Terminal | `cli/render.py` 1,095 lines, `cli/output.py` 699 | five declared payload shapes, a fixed list of text renderers |

```mermaid
flowchart LR
  subgraph PP["Phone page"]
    A["app.js: every screen, 18 module variables"] --> Q["queue.js: cards in memory"]
    Q --> P[("pack.js: clips, IndexedDB")]
    A --> O[("outbox.js: answers, localStorage and IndexedDB")]
    A --> T[("stats.js: tally, localStorage")]
    W["sw.js: page files, one cache"] -.-> A
  end
  O --> S["swipe/service.py, loopback"]
  P --> S
  A -->|"status, approval, landing, shares"| S
  subgraph MB["Menu bar app"]
    V["CratekitBar: views and eight models"] --> E["CrateEngine: reading, rules, words"]
  end
  E -->|"process per call"| C["crate"]
  S --> C
```

**The phone page.** `web/app.js` is 1,619 lines and 88 functions. It holds all five screens and their event wiring. Module state is 18
`let` variables (lines 56 to 60, 255, 308, 352, 415, 568, 930, 1134 to 1138, 1274, 1338, 1365, 1374 and 1521) plus the three objects
`pack`, `outbox` and `queue` (64 to 69). A screen is shown by setting one attribute (`show`, 89 to 91) and CSS does the rest
(`web/app.css:233-245`). Lists are redrawn whole with `replaceChildren`, the deck by targeted writes to fixed elements.

**The menu bar app.** The engine decodes one status document, decides what the menu says and runs verbs. It reads status every 60
seconds and each time the menu opens (`CratekitBar/CratekitBarApp.swift:107-119`). Views use system controls.

**The last screens and panels added, with their cost.**

| Addition | Files | Lines added | Note |
|---|---|---|---|
| Phone, Stats sheet (U1048, `9eb424388`) | 7 | 646 | missed two screen lists, see UI-2 |
| Phone, landing card (U1187, `1644e54e0`) | 19 | 1,014 | 293 of them one new Python module |
| Menu bar, schedule panel (U1074, `c0183ead7`) | 18 | 1,236 | 4 Swift sources |
| Menu bar, Back up now (U1081, `e05dd8e7e`) | 22 | 1,631 | 11 Swift sources, for one button and three small changes beside it |

## What is sound

These hold up and should be kept as they are.

- **An answer is hard to lose on one page.** Each has its own id, is written to two stores, and leaves only when the Mac names that id
  as recorded (`web/outbox.js:74-93`, `:159-189`, `web/pack.js:47`). A crash between the send and the delete sends it again, and the
  Mac says it already has it. When neither store takes an answer the deck stops and says so (`web/app.js:267-276`). I drove a start
  with `localStorage` refusing 14 times, and all three answers were there each time.
- **Clips and answers are apart.** They are separate databases, and the pack leaves a margin for the answers (`web/pack.js:34-37`).
- **No server text reaches the page as HTML.** The only `innerHTML` is a constant (`web/stats.js:176`), and the content policy allows
  no inline script (`web/index.html:10`, `src/cratekit/swipe/service.py:113`).
- **Memory is handled with care.** Object addresses of clips and covers are released, with a guard against late replies
  (`web/queue.js:39`, `:77`, `:162-166`). There is one audio element.
- **A real split in Swift.** Reading, rules and words are in the engine with 336 tests and 47 fixtures written by the real verbs. A
  version it does not know is refused by name (`Glance.swift:6`).
- **Approvals are bound to what was shown.** The app and the phone answer a gate with the digest their counts came from
  (`GateSession.swift:271-301`, `web/app.js:1304-1306`).
- **Processes are run safely.** Absolute path, small environment, no shell, a time limit, then stop and kill (`CrateRunner.swift:9`,
  `:126-133`). Status reads never pile up (`StatusRefresher.swift:43-57`). A sync pass has no limit on purpose
  (`PassRunner.swift:10-17`).
- **No framework and no build step** is the right choice for a page this size that must open offline under a strict policy.
- **The Swift workflow is green where it counts.** Of 612 runs from 2026-11-25 to 2026-12-27, all 60 on `main` passed. The median was
  107 seconds.

## Findings

### UI-1. A release reaches the phone one file at a time, so the page can open blank and stay blank offline

- **Severity:** HIGH.
- **Status:** KNOWN AND OPEN in part. R-2358 knows that an old file can meet a new one and names the energy buttons. R-2276 knows the
  three second wait is untested. The blank page, and that it lasts while offline, are NEW. API-3 covers the missing build identity.
- **Evidence.**
  - The worker answers each file on its own. It waits three seconds (`web/sw.js:9`, `:40`), then uses the cached copy of that one file
    (`:41`), and writes every fetched file singly into the live cache (`:32-35`). Nothing ties the files of one release together.
  - The first screen is shown by the last line of the script (`web/app.js:1619`). The page starts as `data-screen="boot"`
    (`web/index.html:21`), which shows nothing. Any earlier error leaves it blank. No file in `web/` listens for page errors.
  - I served real past versions of the page, taken from git, through the real worker in Chromium.

    | Release | Only the first file takes over 3 seconds | Connection drops after the page, the style and `app.js` | Opened offline after that drop |
    |---|---|---|---|
    | U1187 (latest) | **blank** | works | works |
    | U1068 | **blank** | **blank** | **blank**, twice in a row |
    | U1079 | works | **blank** | **blank**, twice in a row |

    The next fast visit cures each one. No answer is lost, since the stores are not touched. For U1187 the error is
    `Cannot read properties of null (reading 'addEventListener')`, from the wiring of the new button (`web/app.js:1592`).
  - A script over the history found 31 releases that changed the page's files. In 13 of them, one stale or one fresh file is enough to
    stop the script before the first screen. The cache name, moved by hand (`web/sw.js:7`), did not move in 10 of the 31, U1187 among
    them. The tests only hold it as a lower bound (`tests/test_swipe_web.py:506`, `:531`, `:555`, `:570`).
- **Why it matters as the code grows.** Every new module and every new element adds a pair that can disagree. Splitting `app.js`,
  which UI-2 asks for, makes this worse, so this fix comes first. The page exists to work away from the Mac, and that is when a bad
  mix cannot heal.
- **Recommended fix.** Install the page as one set.
  1. Let the service build the cache name from a hash of the page's files when it serves `sw.js`. It already reads the folder at each
     request (`src/cratekit/swipe/service.py:560-574`). Delete the hand kept number and what eleven tests say of it.
  2. Let the worker answer from its own cache only, and never write one file into it. A new release arrives whole through `install`,
     which already uses `addAll`, or not at all, and is used from the next start.
  3. Put a plain sentence and a reload button in `index.html` that show when the boot state lasts, and add a small error listener that
     reveals them. Send the page's hash with the status call, so the Mac can name an old page.
  - Verify with one scenario that serves an old and a new page through both cases in the table. The price is that a release shows on
    the second open and not the first, which should be written down as the choice.
- **Effort:** M, two to three days.
- **Risk of ignoring it:** after some release, a phone away from the Mac shows an empty page until it is back in reach, and nobody at
  the Mac can see that it happened.

### UI-2. One file holds every screen, and the last screen added broke the deck

- **Severity:** HIGH for the structure. The two live defects are small on their own.
- **Status:** NEW. No ledger entry names either defect.
- **Evidence.**
  - Which screens sit over the deck is written by hand in five places: the guard in `renderDeck` (`web/app.js:265-266`),
    `DECK_SCREENS` (`:380`), `openSheet` (`:541-549`), the selectors in `web/app.css:233-245`, and the sections of `web/index.html`.
    The Stats sheet, added on 2026-12-02, is missing from the first two. The style sheet does know it (`web/app.css:241`).
  - **Driven, first defect.** Start the deck, open Stats while it loads, wait for all 40 clips, close Stats. The deck shows "Loading
    the next tracks" for good, the card is hidden and the buttons are off. Two minutes later it is the same. Opening History or the
    source sheet at the same moment works. The cause is that `renderDeck` returns early on Stats, and closing a sheet only sets the
    attribute (`web/app.js:551-553`). Opening History, pausing and playing, putting the app away and back, choosing the same source and losing
    the network and regaining it did not help. Changing the order of the deck or reloading the page did.
  - **Driven, second defect.** With Stats open, put the app away and come back, then close Stats. The clip stays silent while the
    button says it is playing. `resume` refuses because Stats is not in `DECK_SCREENS` (`web/app.js:386`). History and the source sheet play.
  - Kinds of state are mixed. `heldStatus` (server), `packing` (offline) and `shownApproval` (view) are neighbours in one scope, and
    `offered` is written in five places by three functions (`web/app.js:1430`, `:1440`, `:1476`, `:1492`, `:1500`). The hidden element
    `#mac-status` (`web/app.css:399`) serves as storage: `renderMacStats` reads its text and flags back as data (`web/app.js:1156-1164`).
  - 49 of the 88 commits to `web/`, merges left out, changed `app.js`.
- **Why it matters as the code grows.** Each new screen must be remembered in five places, and forgetting one fails silently. Both
  defects have been on `main` for 26 days, and none of the 125 browser scenarios covers either.
- **Recommended fix.** Do it after UI-1.
  1. Today: add `stats` to both lists and write the two scenarios. This takes an hour or two.
  2. One table, `SCREENS`, with a name, whether it covers the deck, and what runs on entering and leaving. `show()` reads it, sets a
     second attribute such as `data-over-deck`, and always redraws the deck on return. The CSS then needs one rule for all sheets.
  3. Move screens out one by one into flat files such as `screen-stats.js`. They must be flat, since the service serves no
     subfolders (`src/cratekit/swipe/service.py:101`, `:572`). Start with the Mac's status, approval and landing (lines 1020 to 1594),
     a third of the file.
  4. One small store with three named parts, server, offline and view, changed only through functions, with one redraw per frame. This
     is about a hundred lines and needs no library.
- **Effort:** S for step 1, M for the rest.
- **Risk of ignoring it:** a sixth and seventh screen repeat the same defects, and `app.js` becomes the file every phone change meets in.

### UI-3. Kinds, limits and words are kept by hand in three languages

- **Severity:** MEDIUM.
- **Status:** NEW. API-4 covers energy answers left out of the waiting count, and API-2 the sentences the app parses back.
- **Evidence.**
  - Fourteen lists say which kinds of answer exist or are applied. Energy, the last kind added, reached nine.

    | Has energy | Lacks energy |
    |---|---|
    | `swipe/auto_apply.py:115-120`, `swipe/approve.py:66` | `swipe/status.py:84-87`, `:115-119` |
    | `web/app.js:46-49`, `:826`, `:1311-1319`, `web/stats.js:22` | `web/app.js:1114-1124` |
    | `GateScreen.swift:120-126`, `GateSummary.swift:98-116`, `:119-127` | `Glance.swift:198-205`, `StatusReading.swift:492-496` |

  - **Driven, a false sentence.** I put three applied vocals answers in a throwaway store. The last apply reads
    `{"removed": 0, "favourited": 0, "genres": 0}`, and the same for energy. `StatusReading.swift:497` turns three zeros into "nothing
    changed", so after a run that set only vocals or energy the menu bar says that nothing changed. The phone says "Applied" with no
    count.
  - The limit of five days for a backup is one constant in Python (`src/cratekit/core/session_ack.py:81`) and a second one in Swift
    (`SyncPass.swift:9`), used at five places there (`SyncPass.swift:71`, `MenuSummary.swift:399` and `:519`, `GateSession.swift:372`,
    `BackupRun.swift:246`). Only a comment ties them. I found no test that compares them. The status document sends each age without
    the limit. It says that a backup is due only as the one most urgent word for everything, which a waiting gate or a running job
    hides (`src/cratekit/cli/status_glance.py:341-351`), so the app must decide again.
  - The reasons answers wait are worded in `web/app.js:1028-1049` and again in `StatusReading.swift:506-521`.
  - Tests in Python that read Swift source with patterns do hold several other lists, and that works. They run only in the Python
    suite, not in the Swift job.
- **Why it matters as the code grows.** A sixth kind means fourteen edits in three languages, and the compiler helps with none of them.
- **Recommended fix.**
  1. Make `last_apply` a map from kind to count, and let each reader print a kind it has no word for by its own name.
  2. Let the status document say `due` for each backup age, so the app stops deciding.
  3. Generate one JavaScript and one Swift file from Python with the kinds, reasons, blockers and limits, check them in, and fail a
     test when they differ. The contracts note proposes the same generator, so build it once.
- **Effort:** S for steps 1 and 2, M for step 3.
- **Risk of ignoring it:** more true actions reported as nothing, which teaches the owner to distrust the menu.

### UI-4. Two open pages overwrite each other's answers

- **Severity:** MEDIUM. It needs two tabs on one storage. The installed app on an iPhone has its own storage and one window.
- **Status:** NEW for answers. R-2487 knows two tabs for the automatic approval only.
- **Evidence.** Every save writes the whole list to both stores (`web/outbox.js:159-189`), and the stores are read back only at the
  start (`merge`, `:193-226`). There is no lock and no `storage` listener in `web/`. **Driven** with two pages open and offline: the
  first gave three answers, then the second gave two. Both stores then held only the second page's two. After a restart online, the
  Mac received those two. The first page's counter still said 3.
- **Why it matters as the code grows.** Anything added to the page that writes a whole list has the same fault, and a tablet or
  desktop use makes two pages normal.
- **Recommended fix.** Store one record per answer, keyed by its id, so a save adds or removes one record. Take a browser lock at
  start, and let a second page say that the app is open elsewhere. Verify with a two page scenario.
- **Effort:** S to M.
- **Risk of ignoring it:** answers vanish with no message. What is lost is an opinion given, never a file.

### UI-5. The work of one swipe grows with everything the phone holds

- **Severity:** MEDIUM.
- **Status:** NEW. API-9 covers the size of the playlists reply.
- **Evidence.**
  - Marking one answered track walks every row of the pack in a write transaction (`answered`, `web/pack.js:316-321`, through
    `update`, `:225-241`), though the row's key is known. The page offers packs up to 5,000 (`web/pack.js:27`). Measured in Chromium,
    median of several runs:

    | Pack | One answer today | The same by key | Today, processor slowed four times |
    |---|---|---|---|
    | 100 | 8 ms | 1 ms | 22 ms |
    | 1,000 | 43 ms | 1 ms | 92 ms |
    | 5,000 | 199 ms | 1 ms | 527 ms |

    Fetching the next cards waits behind that transaction. Asked at the same moment on a pack of 5,000, it took 212 ms, against 4 ms
    alone.
  - Each answer also rewrites the whole list of unsent answers (5,000 unsent is 2,069,444 characters) and the whole tally (up to
    617,094 characters, `web/stats.js:61-91`).
  - These share one `localStorage` limit, commonly about five million characters, with the playlist tree. A tree of 1,000 playlists
    with 100 tracks each takes 1,303,981. With 500 each it does not fit, and `keepTree` hides the failure
    (`web/app.js:699-701`). **Driven:** Fill now then says "Ready offline", and once offline the source sheet shows no playlist at all.
- **Counter evidence.** Cards are loaded ahead, so nobody feels this at the sizes of today. The figures are from a desktop processor.
- **Recommended fix.** Read and write the one row by its key. Move the tree into IndexedDB and say when it could not be kept. Keep the
  tally as one record per day.
- **Effort:** S.
- **Risk of ignoring it:** large packs feel slow when swiping fast, and "Ready offline" hides that the playlists are missing.

### UI-6. Lists and settings on the phone have no room to grow

- **Severity:** MEDIUM.
- **Status:** NEW. The pack controls under History are KNOWN AND ACCEPTED for now (R-2473).
- **Evidence.**
  - No list can be searched. The source sheet builds every playlist at once with a listener each (`web/app.js:615-668`).
  - History shows every unsent answer and the last 50 from the Mac (`:908-926`). The service stops at 200 and offers no next page
    (`src/cratekit/swipe/service.py:89`, `:93`, `:447-459`). An older answer cannot be seen on the phone.
  - Settings have no home. The order of the deck is in the source sheet (`web/index.html:117-122`), the offline size in History
    (`:134-147`), and approving automatically in Stats (`:181-183`), where the landing approval was also put (`:189-192`).
  - Drawing is fine: 1,000 playlists took 52 ms and 5,000 history rows 491 ms on this machine.
- **Why it matters as the code grows.** Each new option goes to whichever sheet has space, and people already look in the wrong one.
- **Recommended fix.** A settings sheet, made with the table of UI-2. A filter field over the playlists. A `before` parameter for
  history, which the contract allows since it only ever adds.
- **Effort:** M.
- **Risk of ignoring it:** the page gets harder to use with every feature, and moving a control later costs more.

### UI-7. The menu bar app coordinates its work in the part that has no tests

- **Severity:** MEDIUM.
- **Status:** NEW. The missing settings window is KNOWN AND OPEN (R-2476).
- **Evidence.**
  - The test target depends on the engine alone (`app/Package.swift:21-23`). `CratekitBar`, 1,395 lines, has no test.
  - It is more than views. `StatusModel.refresh()` sets the order in which the app may start applying answers or a backup by itself,
    and a comment there explains why the order matters (`CratekitBar/CratekitBarApp.swift:124-134`).
  - Eight models are passed by hand to two views (`:46`, `:63`) and declared again in each (`:236-243`,
    `CratekitBar/CratekitWindow.swift:57-64`).
  - The two views repeat rules. The Sync button's condition is at `CratekitBar/CratekitBarApp.swift:263` and
    `CratekitBar/CratekitWindow.swift:146`. The held review is at
    `CratekitBar/CratekitBarApp.swift:250-252` and `CratekitBar/CratekitWindow.swift:174-176`. The function `act` exists twice
    (`CratekitBar/CratekitBarApp.swift:310-329`, `CratekitBar/CratekitWindow.swift:182-198`), and the copies already differ in whether they bring the app to the front.
  - "May this start now" is answered in five places in the engine: `SyncPass.swift:30-78`, `BackupRun.swift:86-114`,
    `SwipeReview.swift:82-88`, `SwipeWatch.swift:84` with `:96-99`, and `MenuSummary.swift:325-363`. `MenuSummary.swift:585` repeats
    the order of the first in a comment, so that the words match. Back up now had to teach itself to most of them, which is why it
    touched 11 Swift source files.
  - Work is slow because most sessions compile by pushing. One issue took 34 workflow runs with 24 failures, and 63 runs on five
    branches named for mutants had 60 failures, as intended there. A solution file says the engine builds on Linux, which the testing
    note covers.
- **Why it matters as the code grows.** Each new long action must be added to every existing rule about the others. Four actions give
  six pairs, eight give 28.
- **Recommended fix.**
  1. One type in the engine that knows what is running and answers `canStart(action)` with a reason in words. All five places, and
     both buttons, ask it.
  2. Move the eight models' decisions into one `AppModel` in the engine, tested with fake runners, and give the views one object
     through the environment.
  3. One small view model per panel, holding only what that panel draws.
- **Effort:** S for step 1, L for all.
- **Risk of ignoring it:** a new action starts beside one it should wait for. The engine's own locks still protect the data, so the
  cost is a confusing refusal and slow work.

### UI-8. The browser scenarios are not steady enough to be a gate yet

- **Severity:** MEDIUM.
- **Status:** KNOWN AND OPEN. R-2246 and DX-10 cover that no workflow runs them. R-2451 recorded one failure without its name. The two
  names and causes are NEW.
- **Evidence.**
  - I ran all 125 twice at this commit. The first run passed 123 in 569 seconds while the machine was busy. The second passed 124 in
    411 seconds. Both used about 125 seconds of processor time.
  - `db_cleared_counts_again` failed in both runs and in 5 of 15 runs alone. Four of the seven failures read `localStorage` straight
    after a reload (`tests/browser/swipe_app.cjs:4395-4396`), before the start has joined the two stores. I repeated that start 14
    times. Once the count was 0 at first, and it was 3 within three seconds every time. So the scenario is wrong and no answer is
    lost. The other three came from its helper, whose own connection the clearing closed (`:463-473`).
  - `phone_approval` failed once in the busy run and passed alone eight times out of eight. It makes the fake say that nothing waits
    and then taps Approve (`:1602-1606`). A status read in between hides the button. That cause is my reading and was not driven.
  - The static half, `tests/test_swipe_web.py`, holds the source text more than the behaviour. Examples are an exact style rule
    (`tests/test_swipe_web.py:567`), a line of script (`:503`) and how often a call appears (`:238`).
- **Why it matters as the code grows.** A gate that fails at random is switched off. The text checks also make UI-2's split expensive,
  since moving a line fails them.
- **Recommended fix.** Repair the two scenarios by waiting for the state they need. Then add the job DX-10 describes. As each screen
  moves out, replace its text checks with a scenario, and split the 4,528 line file by screen.
- **Effort:** S for the repair, M with the job.
- **Risk of ignoring it:** phone changes stay unchecked, or the gate is ignored once it exists.

### UI-9. Weak contrast on Approve, fixed text size, and sheets that are not dialogs

- **Severity:** LOW. It is cheap to fix now and costs more with each screen.
- **Status:** NEW.
- **Evidence.**
  - White on the accent colour has a contrast of 2.93 to 1 in light mode and 2.14 to 1 in dark mode, computed from the tokens by the
    WCAG formula, which asks for 4.5 at this size. It is used on Approve (`web/app.css:722-725`), the button that approves removals,
    and on the 11 pixel counter (`:219-220`). Secondary text on cards is fine, at 6.4 to 1 or better.
  - Text is sized in pixels from `web/app.css:69` on. Of 46 font declarations one uses a relative unit, so the phone's text size
    setting has little effect.
  - The sheets have no `role="dialog"` (`web/index.html:113`, `:131`, `:155`, `:163`), and the deck under them stays in reach of a
    screen reader (`web/app.css:237-241`).
  - The chosen state is said in two ways. The vocals and energy buttons use a class and a small word such as "you"
    (`web/app.js:214-219`, `:232-238`), while the order and size buttons use `aria-pressed` (`:599`, `:936`).
  - Reduced motion covers the card and the start disc, not the rising sheets (`web/app.css:625-628`, `:507`).
  - Colours are tokens with a dark set (`web/app.css:3-48`). Sizes are not: 18 text sizes and 23 spacing values are written out.
  - The menu bar app gets nearly all of this free from system fonts and controls.
- **Recommended fix.** A darker accent for filled buttons. A short scale of text and spacing tokens in `rem`. Make a sheet a dialog and
  the deck `inert` in the one place UI-2 creates.
- **Effort:** S.
- **Risk of ignoring it:** every new screen copies the same values.

### UI-10. The terminal shows nothing of most plans

- **Severity:** LOW.
- **Status:** NEW as a count. Single cases are known in the ledger.
- **Evidence.** `render()` is a fixed list (`src/cratekit/cli/render.py:843-888`). The items or totals of a plan are printed only for
  two named shapes (`:746`, `:774`). I gave a sample plan to the renderer for each of the 68 verbs that declare one: 67 printed
  neither items nor totals, and `setbuild` prints its report only when `--from-sets` asks for it. Both match verbs print nothing
  either. Gate screens are generic and do show their facts (`:966-1005`), so a person approving a write is not blind.
- **Why it matters as the code grows.** A person who tries a new verb by hand sees a run id, and must ask for JSON.
- **Recommended fix.** One general summary: the totals, then the first ten items, then where the whole plan is.
- **Effort:** S.
- **Risk of ignoring it:** low, since most use is through agents and the two apps.

**Pointed to only, since other notes hold them:** sentences parsed back by the app (API-2), build identity (API-3), energy answers not
counted (API-4), the approval request held open (API-6), one error code for everything (API-7), the size of the playlists reply
(API-9), scenarios outside CI (DX-10). Calls from the page have no time limit, which is KNOWN AND OPEN (R-2347, `web/api.js:72-121`).

## The target, in the order to build it

1. **One set per release** (UI-1), with a message when the page cannot start.
2. **Repair Stats and the two scenarios** (UI-2 step 1, UI-8), then the browser job in CI (DX-10).
3. **The screen table, a file per screen and one small store** (UI-2), then the settings sheet and the filter (UI-6).
4. **One generated file of kinds, reasons and limits per language** (UI-3), shared with the contracts work.
5. **One `canStart` rule, then one tested `AppModel`** in the Swift engine (UI-7).
6. Storage by record (UI-4, UI-5) can go in at any time.

What not to do:

- **No framework and no bundler.** The page is 3,597 lines. What fails is the list of screens and the delivery, and a framework fixes
  neither. It would add a build step, packages to trust and a larger set of files to keep offline.
- **No loading of screens on demand** while files of two releases can meet. It would add more of the pairs of UI-1.
- **No rewrite of the Swift app and no Xcode project.** The engine split is right. The coordination only has to move across it.
- **No picture tests of the Swift views.** Test the model that feeds them.
- **No shared interface code between phone and Mac.** Share the generated words and limits only.

## What breaks first at scale

1. **Delivery to the phone.** More files per release means more pairs that can disagree, and 13 of 31 past releases already had one.
2. **The next phone screen.** It must be listed by hand in five places, and the last one was not.
3. **The next kind of answer.** Fourteen lists in three languages, with nine of 14 reached last time.
4. **The next long action in the menu bar app.** It must be taught to every rule about the others, partly in untested code.
5. **A library ten times larger on the phone.** The playlist tree stops fitting in storage first, then marking an answer gets slow.
6. **The phone's checks.** The scenarios take about seven minutes in a row and grow with each screen, so they need to run in parallel.

## Not checked

- **No real phone, Mac or Tailscale link.** Everything on the phone page was driven in Chromium against the repository's fake Mac.
  Safari's storage limit, its worker and its behaviour on a slow link are not measured. How often a first file takes over three
  seconds in real use is not known.
- **No Swift was compiled or run.** There is no toolchain here. All Swift claims are from reading, and the sentence in UI-3 joins a
  driven Python result to the Swift line that prints it.
- **The cause of the single `phone_approval` failure** is reasoned and was not reproduced.
- **The 13 of 31 count** is from a script that compares names between files. Three releases were driven, and all three agreed with it.
- **The cost of the status call each minute** was timed only on an empty installation, at 0.20 to 0.30 seconds. A real library will
  differ.
- **How many use the page**, and the size of the real playlist tree, are not known to me. The large trees are made up.
