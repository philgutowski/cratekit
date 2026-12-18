# Mutation table: u1138-composites

Measured by `scripts/mutate.py` on 2026-12-18 02:13 UTC, branch `cloud/1563-rehearse-visit-verbs` at `48a75bf49`. Pass kind: light.

Baseline: green, 27476 collected. pytest invocations for this batch: 6.

Full baseline: measured by this driver (--measure-baseline was passed).

Subset baselines: 2, each measured by this driver.

Known failures: 174 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 27476 against 27476. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `C1_equal_search_and_write_code` | `src/cratekit/intake/rehearsal_scoped.py` | user | 4 file(s) | 180 | 1 | killed |
| `C2_adopt_adds_only_and_proven` | `src/cratekit/analysis/head_adopt_cli.py` | user | 1 file(s) | 118 | 2 | killed |

## Row definitions

### `C1_equal_search_and_write_code`

verdict: composite of M03 and M01, an equal digest of other write code taken as equal and its write code lines dropped, so an upgrade between the rehearsal and the apply is not rehearsed again

- File: `src/cratekit/intake/rehearsal_scoped.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_rehearsal_scoped.py`, `tests/test_inbox_analyzed.py`, `tests/test_analyze_adopt.py`, `tests/test_resort_scope.py`
- Collected: 180 against a baseline of 180
- Kills: 1 (killed)
- Killed:
  - `tests/test_rehearsal_scoped.py::test_the_same_digest_of_other_write_code_reads_differs`

Old text:

```
        one for one in every
        if one.get("digest") == digest and one.get("fingerprint") == needed.fingerprint
    ]
    found = max(equal or every, key=newest, default=None)
    base: dict[str, Any] = {
        "verdict": VERDICT_NONE, "rehearsal_run": None, "rehearsal_digest": None,
        "plan_digest": digest, "at": None, "lines": [], "more_lines": 0,
    }
    if found is None:
        return base
    lines: list[str] = []
    if found.get("digest") != digest:
        lines = rehearsal.differing(found.get("plan") or [], plan) or [
            f"- {DIGEST_FIELD} = {json.dumps(found.get('digest'))}",
            f"+ {DIGEST_FIELD} = {json.dumps(digest)}",
        ]
    if found.get("fingerprint") != needed.fingerprint:
        # A REHEARSAL OF OTHER WRITE CODE IS NO REHEARSAL OF THIS (U1092).
        lines += [
            f"- {rehearsal_verbs.WRITE_CODE_FIELD} = {json.dumps(found.get('fingerprint'))}",
            f"+ {rehearsal_verbs.WRITE_CODE_FIELD} = {json.dumps(needed.fingerprint)}",
        ]
```

New text:

```
        one for one in every
        if one.get("digest") == digest
    ]
    found = max(equal or every, key=newest, default=None)
    base: dict[str, Any] = {
        "verdict": VERDICT_NONE, "rehearsal_run": None, "rehearsal_digest": None,
        "plan_digest": digest, "at": None, "lines": [], "more_lines": 0,
    }
    if found is None:
        return base
    lines: list[str] = []
    if found.get("digest") != digest:
        lines = rehearsal.differing(found.get("plan") or [], plan) or [
            f"- {DIGEST_FIELD} = {json.dumps(found.get('digest'))}",
            f"+ {DIGEST_FIELD} = {json.dumps(digest)}",
        ]
    if False:
        # A REHEARSAL OF OTHER WRITE CODE IS NO REHEARSAL OF THIS (U1092).
        lines += [
            f"- {rehearsal_verbs.WRITE_CODE_FIELD} = {json.dumps(found.get('fingerprint'))}",
            f"+ {rehearsal_verbs.WRITE_CODE_FIELD} = {json.dumps(needed.fingerprint)}",
        ]
```

### `C2_adopt_adds_only_and_proven`

analyze adopt: composite of M13 and the adopt's write code net narrowed to the landing's, so a proven verb reads an adds only plan and applies it with no rehearsal

- File: `src/cratekit/analysis/head_adopt_cli.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_analyze_adopt.py`
- Collected: 118 against a baseline of 118
- Kills: 2 (killed)
- Killed:
  - `tests/test_analyze_adopt.py::test_a_rehearsal_of_other_rows_is_refused_at_the_live_gate_naming_the_command`
  - `tests/test_analyze_adopt.py::test_an_apply_with_no_rehearsal_is_refused_and_writes_nothing`

Old text:

```
VERB = rehearsal_verbs.Verb(
    name="analyze adopt", rehearse="crate analyze adopt --rehearse",
    sources=(*rehearsal_verbs.WRITE_SOURCES, "analysis"),
)

#: What the majority refusal says cannot be done until a prefix rule exists.
_BLOCKED = "no landed row's file can be read to carry rekordbox's key and tempo"

_ORIGIN = ("analysis", "head_adopt_cli")


def build(parser, entry) -> None:
    """Declare the verb: a pass, a landing's session or the whole library may name the
    rows, never two of them."""
    del entry
    named_scope = parser.add_mutually_exclusive_group()
    named_scope.add_argument(
        "--pass",
        dest="pass_name",
        default=None,
        help="adopt rekordbox's key and tempo on the rows the closed landings of this pass filed",
    )
    named_scope.add_argument(
        "--session",
        dest="session_id",
        default=None,
        help="adopt rekordbox's key and tempo on the rows one closed landing filed",
    )
    named_scope.add_argument(
        "--library",
        action="store_true",
        default=False,
        help=(
            "adopt rekordbox's key and tempo on every analysed row of the collection, "
            "for a
... truncated ...
```

New text:

```
VERB = rehearsal_verbs.Verb(
    name="analyze adopt", rehearse="crate analyze adopt --rehearse",
    sources=rehearsal_verbs.WRITE_SOURCES,
)

#: What the majority refusal says cannot be done until a prefix rule exists.
_BLOCKED = "no landed row's file can be read to carry rekordbox's key and tempo"

_ORIGIN = ("analysis", "head_adopt_cli")


def build(parser, entry) -> None:
    """Declare the verb: a pass, a landing's session or the whole library may name the
    rows, never two of them."""
    del entry
    named_scope = parser.add_mutually_exclusive_group()
    named_scope.add_argument(
        "--pass",
        dest="pass_name",
        default=None,
        help="adopt rekordbox's key and tempo on the rows the closed landings of this pass filed",
    )
    named_scope.add_argument(
        "--session",
        dest="session_id",
        default=None,
        help="adopt rekordbox's key and tempo on the rows one closed landing filed",
    )
    named_scope.add_argument(
        "--library",
        action="store_true",
        default=False,
        help=(
            "adopt rekordbox's key and tempo on every analysed row of the collection, "
            "for a title audit of
... truncated ...
```

