"""Reserved cause pins for ``setbuilder``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'setbuilder/cli.py': [
        'library-root-absent',
        'setbuild-anchor-ambiguous',
        'setbuild-anchor-not-indexed',
        'setbuild-anchor-outside-library',
        'setbuild-anchor-unknown',
        'setbuild-from-sets-flag-unused',
        'setbuild-saved-pages-unused',
        'setbuild-supplied-needs-unowned',
        'setbuild-unowned-key-missing',
    ],
    # 2026-12-09, U1087: setbuild --from-sets.
    'setbuilder/from_sets.py': [
        'library-root-absent',
        'setbuild-anchor-shortened',
        'setbuild-anchor-unknown',
        'setbuild-from-sets',
        'setbuild-no-sets',
        'setbuild-pairings-folder-ambiguous',
        'setbuild-pairings-taken',
        'setbuild-source-not-listed',
        'setbuild-source-unread',
        'setbuild-sources-unread',
    ],
    # 2026-12-09, U1087: setbuild --from-sets.
    'setbuilder/pairing_record.py': [
        'setbuild-pairings-unusable',
        'utf-8',
    ],
    # 2026-12-18, U1143: setbuild --from-playlist.
    'setbuilder/playlists.py': [
        'setbuild-key-step-broken',
        'setbuild-opening-unkeyed',
        'setbuild-opening-unread',
        'setbuild-opening-untimed',
        'setbuild-order-short',
        'setbuild-playlist-refused',
        'setbuild-playlists',
        'setbuild-playlists-flag-unused',
        'setbuild-playlists-minutes-missing',
        'setbuild-pool-short',
        'setbuild-rows-file-exists',
        'setbuild-rows-not-written',
        'setbuild-vocal-clash',
        'setbuild-vocal-unproven',
        'utf-8',
    ],
    # 2026-12-10, U1100: set79's markers as recorded live.
    'setbuilder/set79.py': [
        'aria-label',
        'set-row',
        'set-row-date',
        'set-row-dj',
        'set-row-link',
        'set-row-title',
        'track-row',
    ],
    # 2026-12-09, U1087: setbuild --from-sets.
    'setbuilder/tracklists.py': [
        'utf-8',
    ],
    # 2026-12-18, U1147: 1001tracklists from saved pages.
    'setbuilder/tracklists1001.py': [
        'utf-8',
    ],
}

LITERAL_HOLDERS = {
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'setbuilder/cli.py': [
        'library-root-absent',
        'setbuild-anchor-ambiguous',
        'setbuild-anchor-not-indexed',
        'setbuild-anchor-outside-library',
        'setbuild-anchor-unknown',
        'setbuild-from-sets-flag-unused',
        'setbuild-saved-pages-unused',
        'setbuild-supplied-needs-unowned',
        'setbuild-unowned-key-missing',
    ],
    # 2026-12-18, U1143: setbuild --from-playlist.
    'setbuilder/playlists.py': [
        'setbuild-playlist-refused',
        'setbuild-playlists-flag-unused',
        'setbuild-playlists-minutes-missing',
        'setbuild-rows-file-exists',
    ],
    # 2026-12-09, U1087: setbuild --from-sets.
    'setbuilder/from_sets.py': [
        'library-root-absent',
        'setbuild-anchor-unknown',
        'setbuild-no-sets',
        'setbuild-pairings-folder-ambiguous',
        'setbuild-sources-unread',
    ],
    # 2026-12-09, U1087: setbuild --from-sets.
    'setbuilder/pairing_record.py': [
        'setbuild-pairings-unusable',
    ],
}
