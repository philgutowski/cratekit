"""Reserved cause pins for ``adopt``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'adopt/apply.py': ['utf-8'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-12-10, U1096: a rehearsal's genre half read back otherwise than planned joined.
    'adopt/apply_cli.py': [
        'adopt-entries-failed',
        'adoption-nothing-applicable',
        'decision-stale',
        'favorites-removals-owed',
        'favorites-skipped',
        'favorites-unverified',
        'internal-error',
        'no-op',
        'session-committed-unverified',
    ],
    'adopt/approval.py': ['decision-required', 'decision-stale'],
    # 2026-11-23, U339: the rows tag set moved out of a genre folder.
    'adopt/genre_moves.py': ['utf-8'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'adopt/artifacts.py': ['adopt-artifacts', 'adopt-staging'],
    # 2026-12-17, U1125: an unmarked track left in a Peak place, and a move the peak mark decided.
    'adopt/move.py': [
        'former-place-not-named-by-genre',
        'genre-names-no-style',
        'held-under-another-name',
        'in-peak-without-the-mark',
        'no-reading',
        'one-sub-held-by-two-rows',
        'peak-mark',
        'reading-names-neither-held',
        'withheld-by-verdict',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'adopt/move_cli.py': [
        'adopt-entries-failed',
        'decision-required',
        'decision-stale',
        'internal-error',
        'move-nothing-planned',
        'move-rehearsed',  # 2026-12-22, U1178: what --rehearse moved on the copy.
        'no-op',
    ],
    'adopt/plan.py': [
        'adopt-existing',
        'adoption-collision',
        'adoption-genre',
        'keep-separate',
        'no-bucket',
        'no-sub',
        'no-tag',
        'under-another-name',
    ],
    # 2026-11-22, U310: revert.py split into revert_record.py and revert_changed.py.
    'adopt/revert_changed.py': ['a-different-size', 'not-a-regular-file', 'took-too-long'],
    # 2026-11-22, U310: revert.py split into revert_record.py and revert_changed.py.
    'adopt/revert_record.py': [
        'adoption-file-unidentifiable',
        'adoption-ledger-unusable',
        'dev-ino',
        'utf-8',
    ],
    # 2026-11-23, U956: the census names a row outside the library root.
    # 2026-12-22, U1169: and a row the genre tree leaves alone.
    'adopt/scan.py': ['left-alone', 'needs-genre', 'not-a-path', 'online-only', 'outside-root'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'adopt/scan_cli.py': [
        'adopt-item-absent',
        'collection-all-tombstones',
        'collection-empty',
        'no-op',
    ],
}

NAMED_WITH_OWN = {
    # 2026-11-22, U310: revert.py split into revert_record.py and revert_changed.py.
    'adopt/revert_changed.py': ['a-different-size', 'not-a-regular-file', 'took-too-long'],
    # 2026-11-23, U956: the census names a row outside the library root.
    # 2026-12-22, U1169: and a row the genre tree leaves alone.
    'adopt/scan.py': ['left-alone', 'needs-genre', 'not-a-path', 'online-only', 'outside-root'],
}

NAMED_WITH_INTEGER = frozenset({
    # 2026-11-22, U310: revert.py split into revert_record.py and revert_changed.py.
    'adopt/revert_changed.py',
})

LITERAL_HOLDERS = {
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-12-10, U1096: a rehearsal's genre half read back otherwise than planned joined.
    'adopt/apply_cli.py': [
        'adopt-entries-failed',
        'decision-stale',
        'internal-error',
        'session-committed-unverified',
    ],
    'adopt/approval.py': ['decision-required', 'decision-stale'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'adopt/move_cli.py': [
        'adopt-entries-failed',
        'decision-required',
        'decision-stale',
        'internal-error',
    ],
    # 2026-11-22, U310: revert.py split into revert_record.py and revert_changed.py.
    'adopt/revert_record.py': ['adoption-file-unidentifiable', 'adoption-ledger-unusable'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'adopt/scan_cli.py': ['adopt-item-absent'],
}

LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    # 2026-11-22, U310: revert.py split into revert_record.py and revert_changed.py.
    'adopt/revert_record.py',
})
