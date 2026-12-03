# The mark

Cratekit's menu bar app's mark (U1067): a CK monogram on the centre label of a
vinyl record. `mark.svg` is the one source; every PNG here is rendered from it
by `scripts/app_art.py render`, and `scripts/app_art.py check` (run by
`tests/test_app_art.py`) fails when any image's pixels differ. Never edit a
PNG by hand.

Geometry, on the 1024 unit square of the `viewBox`, centred on 512, 512:

- **Monogram** (`#c`, `#k` in `defs`), 266 wide and 160 tall about the origin,
  drawn as paths, no typeface. The C is a ring segment about (-53, 0), radii
  80 and 44, open 42 degrees either side of its right; the K a stem 36 wide
  from x 27 and two arms 40 wide across meeting it at (63, 0).
- **App icon** (`icon` group): macOS's grid, a rounded square 824 wide at 100
  with corners of 185; a record of radius 372 with five grooves 27 apart from
  345 in; a label of radius 198; the monogram at 1.14; a spindle hole of 10.
- **Menu bar** (`menubar` group, hidden in a browser): black on clear for a
  template image. The disc fills the square with a rim 56 wide; the grooves,
  label and hole are left out at 18 points, where they muddy the letters; the
  C and K at 2.1, set 90 apart so they stay two letters at 1x. The app draws
  the state's badge over its bottom right corner (`MenuBarMark.swift`).

The renderer reads only the subset this file uses: `rect` with `rx`, `circle`
filled or stroked, `path` of absolute M, L, H, V, Z and circular A under the
nonzero rule, `use` with translate and a uniform scale, and `#rrggbb` fills,
and it refuses any other element or attribute rather than draw it wrong.
