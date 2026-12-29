---
name: release
description: Cut a Cratekit release when Phillip asks for one, in any session. Plans what landed since the last tag, judges the semantic version bump, cuts the tag and the GitHub release with its notes, and reports the version. Use when Phillip says cut a release, ship a version, tag a release, or publish a release.
---

# Release

Phillip and the DJs the tool is shared with install tagged releases only,
never raw `main` (U159). A release is cut when Phillip asks, never on a
schedule and never on a session's own initiative. The releases section of
`docs/METHOD-local.md` is the rule; this is the procedure.

**Two routes cut it, and Phillip's word starts either.** The Mac's own git and
`gh` credentials permit `scripts/release.py cut --bump <kind> --mac-battery`
in a local session. The release workflow, `.github/workflows/release.yml`
(U1181), runs the battery and the same cut on a GitHub macOS runner, so no
sitting is needed (step 4b). A cloud session cannot
cut in its own container: its git proxy refuses a tag push and the REST git
tags path, and the releases API refuses "this session type", all measured on
2026-10-28. Asked for a release, it runs steps 1 and 3, then dispatches the
workflow, or hands the cut to an attended card if the dispatch is refused.

**Who may dispatch it.** On its own a session dispatches only a dry run,
`cut` false, which publishes nothing. It dispatches a cut only when Phillip
asked for that release in his own words, on the decisions page or a card;
otherwise he dispatches it himself from the Actions page.

## 1. Be on a clean, current main

    git fetch origin main
    git checkout main && git merge --ff-only origin/main
    git status --short          # must print nothing

## 2. The battery on this commit

On a cloud container:

    .venv/bin/python scripts/cloud_battery.py baseline    # only if compare finds none it can read on this machine
    .venv/bin/python scripts/cloud_battery.py compare

`compare` records its verdict for the commit it measured, and `cut` reads it.
On a Mac, skip this and pass `--mac-battery` to `cut`, which runs the full
battery itself. A red battery is a stop: no release goes out over it.

## 3. Plan and judge the bump

    .venv/bin/python scripts/release.py plan

It lists the pull requests merged since the last `vX.Y.Z` tag, then the merges
made without one, each with the bump its title asks for, and proposes the
largest. It reads every commit in the range, not only the first parent line,
so a unit merged on `origin/main` while a local session's commit waited is
counted, and a local `Merge branch 'main' of ...` is never itself listed
(U215). `plan --since vA.B.C --tip vX.Y.Z` reruns a past range, and `--notes`
prints only that range's release body, ready to replace a published one. Read the list rather than taking the proposal on trust: **major** when
a change breaks an existing library or config, **minor** when it adds a verb
or changes behaviour, **patch** when it only repairs. While the version is
below 1.0.0, a breaking change is a minor bump with the break said first in
the notes, never a jump to 1.0.0; that number is Phillip's to choose.

## 4. Cut, on the Mac

    .venv/bin/python scripts/release.py cut --bump minor

It refuses off `main`, on a dirty tree, behind or ahead of `origin/main`, and
without a clean battery on the commit, and when the README has no install line
naming a release tag. Otherwise it writes the version into three files,
`pyproject.toml`, `src/cratekit/__init__.py` and the README's install lines
(U1182), reads all three back, commits them alone as `release: vX.Y.Z`,
makes the annotated tag, pushes `main` and the tag, and publishes the GitHub
release with the notes over REST. `main` and the tag go in one atomic push,
so either both land or neither does. If that push is refused because `main`
moved, delete the local tag (`git tag -d vX.Y.Z`), reset `main` to
`origin/main`, and start again at step 1; never force push. If only the
GitHub release is refused, the tag is out and a second `cut` finds nothing
landed: run the one `gh api` command `cut` printed, which publishes the notes
it kept. A shallow clone is refused; `git fetch --unshallow --tags origin`
first.

## 4b. Or cut through the release workflow

Judge the bump on `main`'s tip (steps 1 and 3), then dispatch with the commit
that plan read, `HEAD` of the checkout it ran in and never `origin/main`,
which `plan` itself fetches, so it may already hold a landing nobody judged.
This is a dry run, the default:

    SHA=$(git rev-parse HEAD)
    gh api -X POST repos/<owner>/<repo>/actions/workflows/release.yml/dispatches \
      -f ref=main -f 'inputs[bump]=minor' -f "inputs[sha]=$SHA" -f 'inputs[cut]=false'

Its first job refuses a run on another branch, or a `sha` that is not the
commit the run started on, and writes the plan into the run summary. The
nightly battery then runs on that commit, in two parts at once of up to 90
minutes (U1222), and a red one ends the run. With `inputs[cut]=true`, and only
over a green battery, the last job runs `cut --expect SHA --battery-line FILE`
on a fresh checkout of `main`: it refuses if `main` moved since the bump was
judged, and reads the standing battery line this same run measured. A cut needs
no dry run before it, since it runs the whole battery itself. A landing while
it runs makes it refuse, so dispatch it when no card is about to merge.
Dispatch nothing when the plan says nothing landed, since the cut would refuse
after the whole battery. Runs go one at a time and only the newest waits: a
second dispatch waiting behind a run replaces the first, so never dispatch a
dry run while a cut waits.

The run summary carries the plan, the battery's line and, after a cut, the
line `released vX.Y.Z: URL`; a cloud session reads the same words in the job
logs (`actions/runs/<id>/jobs`, then `actions/jobs/<id>/logs`). A push made by
the workflow's token starts no other workflow, so neither CI nor the board
sync runs on the release commit. If the summary says the tag is pushed but the
GitHub release was refused, the notes file it names went with the runner: on
the Mac, write them again with `plan --since <last tag> --tip vX.Y.Z --notes`
and publish that file with the `gh api` command it printed.

## 5. Report

Tell Phillip the version, the tag, the release URL `cut` printed, and the
notes. If a card asked for the release, comment on it under the heading
`Release` with the same three facts, and after a workflow cut with the
battery's line, which the next local session records in `docs/cutover.md` as
the release workflow's (METHOD-local's standing battery). `crate doctor` on an installed copy reads
the new tag and prints the upgrade command, which is how the release reaches
the people using it.
