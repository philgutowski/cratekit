---
title: "Sift draws the playlist tree it kept when the phone is off the tailnet, and a sent skip holds a throwaway out of the deck for a week"
date: 2026-12-03
category: workflow-issues
module: "src/cratekit/swipe/web/app.js, src/cratekit/swipe/deck.py, src/cratekit/swipe/auto_apply.py"
problem_type: workflow_issue
component: development_workflow
severity: medium
root_cause: environment_constraint
resolution_type: workflow_improvement
tags: [swipe, phone, tailscale, attended, throwaway, skip, auto-apply]
applies_when:
  - an attended sitting drives Sift on the phone through iPhone Mirroring
  - the source sheet lacks a playlist the Mac's tree has
  - a throwaway is to be disliked on the phone
---

## What happened

At sitting 120 the phone's source sheet did not show two playlists made by
hand for A256, though the Mac served them. At sitting 121 the cause showed:
the Tailscale app on the phone was off, its peer `offline, last seen 5h ago`
in the Mac's Tailscale status. Sift's `loadTree` falls back to the tree it
kept in local storage when the Mac does not answer, so the sheet showed an
old tree, with no error a person would notice beyond a missing "New
downloads" row. No answer could reach the Mac either.

## What to do

- Before driving Sift, read the Mac's Tailscale status (the command line
  inside the Tailscale app bundle, since `tailscale` is not on the path) and
  look for the phone's peer. If it reads offline, run the phone's Tailscale
  Connect shortcut through Mirroring (search Tailscale on the phone, Connect).
- The sheet reached the Mac when it shows "New downloads" with a count.

## Two more traps met on the same check

- **A sent answer cannot be undone on the phone, and a skip holds its track
  out of every deal for seven days** (`deck.DEFAULT_SKIP_DAYS`). The s115
  throwaway carried a skip from the night before, so its playlist dealt
  "Nothing left here". There is no Mac verb to retract it. Make a fresh
  throwaway (a click AIFF on the library volume, imported in rekordbox and
  added by the row menu), then cut its clip with `crate swipe clips
  --playlist ID`, since a deal leaves out a track with no clip.
- **The service's unattended run reloads the configuration each time**
  (`auto_apply.run_once` calls `config.load()`), so turning
  `swipe.auto_apply` off for a stepwise check needs no service restart; the
  phone's answers then wait "for a person to run crate swipe apply".
