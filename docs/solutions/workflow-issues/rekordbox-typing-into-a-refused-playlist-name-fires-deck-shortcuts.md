---
title: "With the tree filter on, rekordbox refuses a new playlist and the name typed next reaches its deck shortcuts"
date: 2026-12-03
category: workflow-issues
module: ".claude/skills/rekordbox-visit, .claude/skills/attended-orchestrator"
problem_type: ui_trap
component: rekordbox_desktop_control
severity: medium
resolution_type: workflow_change
applies_when:
  - "An attended session makes, renames or deletes a playlist in rekordbox by desktop control"
  - "The playlist tree's search filter holds any text"
tags: [rekordbox, desktop-control, shortcuts, playlist, attended]
---

## What happened

At sitting 120 the session made a throwaway playlist while the playlist
tree's search filter still held text. rekordbox refused Create New Playlist
with "Playlist cannot be edited or deleted while searching" and opened no
name field, so the name typed next went to the main window as keyboard
shortcuts: deck 2's Beat Sync turned on and the layout changed to Browse.
No track was loaded. Both were put back (Beat Sync off, 2Deck Horizontal)
and read back by a screenshot.

A plain click on a Track Title cell in the browser also opens that title
for editing in place; a right click there gives a text menu, not the row
menu.

## The rule

- Clear the tree's search filter before any create, rename or delete in the
  playlist tree.
- After choosing Create New Playlist, type one letter and take a screenshot
  that shows it in the name field before typing the rest.
- Open a row's menu from a cell that is not the title (the Preview cell
  served), and never click the title cell of a real track.
- If stray typing reached rekordbox, read the decks' Sync and Master
  buttons, the layout menu and the loaded tracks before going on, and put
  each back.
