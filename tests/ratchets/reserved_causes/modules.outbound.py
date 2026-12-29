"""Reserved cause pins for ``modules.outbound``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    'modules/outbound/account.py': ['credential-missing', 'outbound-account-unbound', 'unavailable-transient'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-12-23, R-2941: an export's track not known to have landed.
    'modules/outbound/adds.py': ['unavailable-transient'],
    'modules/outbound/artifacts.py': ['outbound-artifacts', 'outbound-staging'],
    'modules/outbound/export.py': ['unavailable-transient'],  # 2026-12-29, U1223
    'modules/outbound/folders.py': ['label-playlists', 'label-playlists-ambiguous', 'unavailable-transient'],
    # 2026-11-22, U309: the reservations left the ledger for their own module.
    'modules/outbound/ledger.py': ['outbound-ledger-unusable', 'utf-8'],
    'modules/outbound/ledger_reserve.py': ['outbound-record-moved'],
    # 2026-10-15, U147: the account mirror joined.
    'modules/outbound/mirror.py': [
        'account-mirror',
        'account-mirror-ambiguous',
        'outbound-remove-refused',
        'read-back-differs',  # 2026-12-19, U1160: a playlist rename the folder does not read back.
        'unavailable-transient',
    ],
    # 2026-10-10, U130: the playlist pairs record joined.
    'modules/outbound/pairs.py': ['sync-pair-conflict', 'sync-pair-store-unusable', 'utf-8'],
    'modules/outbound/prune.py': [
        'already-off',
        'export-prune',
        'internal-error',
        'label-prune',
        'left-alone',
        'not-product-made',
        'outbound-remove-refused',
        'read-back-differs',
        # 2026-12-19, U1151: the set playlist's prune kind joined.
        'set-prune',
        'take-off',
        'unavailable-transient',
    ],
    'modules/outbound/sets.py': [
        'already-marked',
        'export-archive',
        'export-set',
        'export-set-ambiguous',
        # 2026-10-13, U140: the rename plan's identity kind joined.
        'export-set-rename',
        # 2026-12-19, U1151: a prune asked of a name with no set recorded.
        'not-a-set',
        'not-listed',
        'retitled-since-built',
    ],
    # 2026-11-22, U309: config-unusable left with load_config, which calls cli.output's.
    'modules/outbound/shell.py': [
        'favorites-pink-export-missing',
        'future-dated',
        'internal-error',
        'outbound-account-unbound',
        'outbound-export-age-unknown',
        'outbound-export-stale',
        'playlist-track-missing',
        'playlist-track-repeated',
        'within-limit',
    ],
    'modules/outbound/source.py': [
        'export-playlist-ambiguous',
        'export-playlist-empty',
        'export-playlist-unknown',
        'library-volume-unmounted',
        'outbound-export-required',
    ],
    # 2026-10-13, U143: the account root removals' five refusal problems joined.
    # 2026-11-05, U220: an order's first reading that never agrees, read-differs,
    # and an order whose moves never reach it, no-progress, which left with U231's blind moves.
    # 2026-12-01, U1002: a heart removal no dislike holds reserved.
    # 2026-12-19, U1150: a change asked of an account opened with no configuration.
    'modules/outbound/tidal_account.py': [
        'count-stale',  # 2026-12-22, U1201.
        'heart-not-reserved',
        'internal-error',
        'ledger-claimed',
        'no-configuration',
        'not-a-legacy-folder',
        'not-a-root-kind',
        'not-empty',
        'not-owned',
        'not-product-made',
        'not-this-kind',
        'outbound-remove-refused',
        'positions-unknown',
        'read-back-differs',
        'read-differs',
        'read-stale',  # 2026-12-22, R-2926.
        'window-lags',  # 2026-11-06, U226.
    ],
    # 2026-12-23, R-2966: the stale refusal came from label/heard.py, shared now.
    'modules/outbound/whole.py': ['label-playlist-unreadable'],
}

NAMED_WITHOUT_OWN = {
    # 2026-10-15, U147: the account mirror joined.
    'modules/outbound/mirror.py': ['account-mirror-ambiguous'],
}

NAMED_WITH_OWN = {
    # 2026-10-15, U147: the account mirror joined.
    'modules/outbound/mirror.py': ['account-mirror-ambiguous'],
}

LITERAL_HOLDERS = {
    'modules/outbound/account.py': ['credential-missing', 'outbound-account-unbound', 'unavailable-transient'],
    # 2026-12-23, R-2941: an export's track not known to have landed.
    'modules/outbound/adds.py': ['unavailable-transient'],
    'modules/outbound/export.py': ['unavailable-transient'],  # 2026-12-29, U1223
    'modules/outbound/folders.py': ['label-playlists-ambiguous', 'unavailable-transient'],
    # 2026-11-22, U309: the reservations left the ledger for their own module.
    'modules/outbound/ledger.py': ['outbound-ledger-unusable'],
    'modules/outbound/ledger_reserve.py': ['outbound-record-moved'],
    # 2026-10-15, U147: the account mirror joined.
    'modules/outbound/mirror.py': [
        'account-mirror-ambiguous',
        'outbound-remove-refused',
        'unavailable-transient',
    ],
    # 2026-10-10, U130: the playlist pairs record joined.
    'modules/outbound/pairs.py': ['sync-pair-conflict', 'sync-pair-store-unusable'],
    'modules/outbound/prune.py': ['internal-error', 'outbound-remove-refused', 'unavailable-transient'],
    'modules/outbound/sets.py': ['export-set-ambiguous'],
    # 2026-11-22, U309: config-unusable left with load_config, which calls cli.output's.
    'modules/outbound/shell.py': ['internal-error', 'outbound-account-unbound'],
    'modules/outbound/source.py': [
        'export-playlist-ambiguous',
        'export-playlist-empty',
        'export-playlist-unknown',
        'library-volume-unmounted',
        'outbound-export-required',
    ],
    'modules/outbound/tidal_account.py': ['internal-error', 'outbound-remove-refused'],
    # 2026-12-23, R-2966: the stale refusal came from label/heard.py, shared now.
    'modules/outbound/whole.py': ['label-playlist-unreadable'],
}

LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    'modules/outbound/pairs.py',
    'modules/outbound/prune.py',
    'modules/outbound/tidal_account.py',
})
