---
name: placeholder-track
description: Make a placeholder track, a silent named divider for marking a spot in a set, and put it in rekordbox. Makes the five second silent file in the tools folder, imports it through rekordbox's own Import Track, adds it to the placeholder playlist in TOOLBOX and reads it back. Use in an attended session when Phillip asks for a placeholder track, a separator, a divider or a marker track with a name, such as "make another placeholder track called Beatless Break".
---

# A placeholder track

A placeholder is five seconds of silence whose title names a moment in a set,
such as Tempo Up or False Ending, so Phillip can drop it between tracks in a
playlist. Artist, album, genre, comment and label are ten hyphens each, so the
row reads as a divider.

**Attended only**, since it drives rekordbox (CLAUDE.md, the standing
constraints). **No backup first**, decided by Phillip on 2026-12-24 ("backup
is not needed for this"): do not run one, wait for one or ask about one,
whatever age `crate doctor` reads. That covers this skill alone.

**Never through the pipeline.** `crate intake` analyses a file and may write
what it found into the title. rekordbox's own import keeps the title as the
file has it.

## 1. Make the file

Use the name he gave, in title case. Several names in one request are made
together and imported together. `LIBRARY` is `library.root` in the config, and
`TOOLS` is `library.tools_dir`, `Music/Tools` unless the config says otherwise;
the genre tree leaves every track in it alone (U1169).

    TOOLS="Music/Tools"
    name="Beatless Break"
    slug=$(printf '%s' "$name" | tr '[:upper:]' '[:lower:]' | tr -cs 'a-z0-9' '-' | sed 's/^-*//; s/-*$//')
    out="$LIBRARY/$TOOLS/separator-$slug.flac"
    D='----------'
    [ -e "$out" ] && echo "exists: $out" || ffmpeg -v error -f lavfi \
      -i anullsrc=r=44100:cl=stereo -t 5 -c:a flac -sample_fmt s16 \
      -metadata title="$D $name $D" -metadata artist="$D" -metadata album="$D" \
      -metadata genre="$D" -metadata comment="$D" -metadata label="$D" "$out"
    ffprobe -v error -show_entries format=duration:format_tags -of default=nw=1 "$out"

A file that already exists is never overwritten. Read the title it prints: two
names can share a slug (Tempo Up and Tempo Up!), and a name with no letter or
digit gives none, so give such a file a name of its own. If the title is the
one asked for, look for it in rekordbox: with the row there too, go to section
3 or say it is already made.

## 2. Import it

1. Check that no Cratekit job is running. `crate swipe serve` is the phone
   app's server and does not count.
2. Ask for desktop control of rekordbox and take a background screenshot. It
   is often open with tracks on the decks: never touch the decks, never quit
   it, and note which playlist is showing. If it is closed, open it, and cancel
   its Auto Analysis dialog if one shows.
3. Open File, Import, Import Track through the menu tool, which works in the
   background. The file panel belongs to macOS and refuses background input,
   so ask for full screen control now and keep it through section 3.
4. Press Command Shift G, type the file's full path, press Return, and check
   by screenshot that the right file is selected. For several files, Command
   click the others. Then Open.

## 3. Add it to the placeholder playlist

The playlist is `TOOLBOX / placehodler`. That spelling is its real name; do
not rename it unless he asks.

1. Click All Tracks at the top of the tree and search the name in the track
   list's own search field. Exactly the new row must show, and the match is
   loose, so read the title.
2. Right click the row on its Preview cell, never on its title, which opens an
   in place edit. Hover Add To Playlist, then TOOLBOX, then click
   `placehodler`. Move along the menu's top row into each submenu so it does
   not close. **Never drag**: a drag near the tree's edge scrolls it and drops
   into another playlist.
3. Clear the search.

If he named another playlist or a spot in a set, add it there as well, by the
same menu. A new row goes last; moving it into place is his unless he asks.

## 4. Read it back and finish

- Show `placehodler` and read that its count went up by the number made and
  that each new title is there.
- Leave rekordbox open if it was open. If this session opened it, quit it and
  confirm `rekordbox` and `rekordboxAgent` are both gone before any verb runs.
- Release full screen control and the app.
- Report the titles, their positions and the files. Do not analyse the track:
  it has no tempo, and its BPM reads 0.00.

Nothing here changes the repository, so there is nothing to commit.
