"""Reserved cause pins for ``organize``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    # 2026-12-29, U1244: tag energy, a band set by hand on chosen files.
    'organize/band_set.py': [
        'already-in-band',
        'left-out-of-the-tree',
        'no-level-files-there',
        'tag-energy',
        'tag-energy-no-bands',
    ],
    'organize/band_set_cli.py': [
        'energy-nothing-to-write',
        'energy-place-not-in-tree',
        'energy-rehearsed',
        'energy-rows-left',
        'energy-written',
        'tag-energy-no-rows',
        'tag-energy-playlist-unknown',
        'tag-energy-unwritten',
    ],
    # 2026-10-13, U143: the root step's kept warning joined.
    'organize/account.py': ['organize-root-kept'],
    # 2026-10-15, U147: the account mirror step joined.
    'organize/account_mirror.py': ['organize-mirror-kept'],
    # 2026-12-19, U1159: --if-writes ends a plan with nothing to write unasked.
    'organize/cli.py': [
        'internal-error', 'organize-area-refused', 'organize-nothing-to-write',
        'organize-over-removal-limit',  # 2026-12-29, U1242
        'organize-rehearsed',  # 2026-12-22, U1194
        'organize-step-refused',
    ],
    # 2026-10-13, U144: the INSPIRATION parity step, its write and its unread warning.
    'organize/inspiration.py': [
        'decision-stale',
        'folder-unread',
        'inspiration-parity',
        'session-committed-unverified',
        'two-of-one-name',
    ],
    # 2026-11-05, U204: the mirror downloads step's kind and its job source joined.
    'organize/mirror_downloads.py': ['account-mirror', 'mirror-downloads'],
    # 2026-11-05, U201: the mirror edits step's kind, its write refusals and
    # its untagged warning joined.
    'organize/mirror_edits.py': [
        'decision-stale',
        'mirror-edits',
        'organize-mirror-edits-untagged',
        'session-committed-unverified',
    ],
    # 2026-10-27, R-1031: the frozen mirror plan's encoding name joined.
    'organize/mirror_frozen.py': ['utf-8'],
    # 2026-12-29, U1246: the folders --folder names, and a library written since its plan.
    'organize/mirror_scope.py': [
        'decision-stale', 'organize-folder-unknown', 'organize-folder-usage', 'organize-library-changed',
    ],
    'organize/rekordbox.py': ['organize-inspiration-unread', 'record-labels', 'tree-unconverged'],
    # 2026-10-13, U143: the root step's kept refusal problems joined.
    'organize/root.py': [
        'ledger-claimed',
        'not-a-legacy-folder',
        'not-empty',
        'not-owned',
        'not-this-kind',
    ],
    # 2026-12-22, U1194: the rekordbox side's rehearsal.
    'organize/rehearsed.py': ['decision-stale', 'internal-error'],
    # 2026-12-22, R-2917: a step held back when the one it waits on did not land.
    'organize/steps.py': ['decision-stale'],
}

NAMED_WITHOUT_OWN = {
    # 2026-12-29, U1244: a file that would not take its band.
    'organize/band_set_cli.py': ['tag-energy-unwritten'],
    # 2026-12-29, U1246: its two refusals, held as UNKNOWN_REASON and USAGE_REASON.
    'organize/mirror_scope.py': ['organize-folder-unknown', 'organize-folder-usage'],
}

NAMED_WITH_OWN = {
    # 2026-12-29, U1244: a file that would not take its band.
    'organize/band_set_cli.py': ['tag-energy-unwritten'],
    # 2026-12-29, U1246: its two refusals, held as UNKNOWN_REASON and USAGE_REASON.
    'organize/mirror_scope.py': ['organize-folder-unknown', 'organize-folder-usage'],
}

LITERAL_HOLDERS = {
    # 2026-12-29, U1244: tag energy's refusals.
    'organize/band_set.py': ['tag-energy-no-bands'],
    'organize/band_set_cli.py': [
        'tag-energy-no-rows', 'tag-energy-playlist-unknown', 'tag-energy-unwritten',
    ],
    'organize/cli.py': ['internal-error'],
    'organize/rehearsed.py': ['decision-stale', 'internal-error'],  # 2026-12-22, U1194
    # 2026-10-13, U144: the INSPIRATION parity step's two write refusals.
    'organize/inspiration.py': ['decision-stale', 'session-committed-unverified'],
    # 2026-11-05, U201: the mirror edits step's two write refusals joined.
    'organize/mirror_edits.py': ['decision-stale', 'session-committed-unverified'],
    # 2026-12-29, U1246
    'organize/mirror_scope.py': ['decision-stale', 'organize-folder-unknown', 'organize-folder-usage'],
    'organize/rekordbox.py': ['tree-unconverged'],
    'organize/steps.py': ['decision-stale'],  # 2026-12-22, R-2917
}
