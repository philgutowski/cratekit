"""Reserved cause pins for ``sync``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    'sync/artifacts.py': ['sync-artifacts-unusable', 'utf-8'],
    # 2026-11-05, R-1289: the sweep's warning naming each unread track.
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'sync/cli.py': [
        'not-built',
        'nothing-new',
        'only-named',  # 2026-12-22, U1167: a source --only does not plan.
        'sync-playlists-unread',
        'sync-playlists-unreadable',
        'sync-playlists-withheld',
        'sync-source-not-queued',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-12-09, U1088: the leftovers log of marked playlists.
    'sync/leftovers.py': ['sync-leftovers-unusable', 'utf-8'],
    'sync/mark_cli.py': [
        'already-marked',
        'changed-since-plan',
        'internal-error',
        'job-unfinished',
        # 2026-12-22, U1168: a job's tracks are not read with the music folder gone.
        'library-volume-unmounted',
        'not-listed',
        'reports-unreadable',
        'rows-outstanding',
        'sync-mark',
        'sync-mark-changed-since-plan',
        'sync-mark-no-pass',
        'sync-mark-record-unusable',
        # 2026-12-12, R-2669: a run whose plan is now nothing has its gate withdrawn.
        'sync-mark-withdrawn',
    ],
    # 2026-11-12, U242: the taken ledger's found prefix joined.
    'sync/mark_record.py': ['found-prefixed', 'sync-mark-record-unusable', 'utf-8'],
    'sync/marks.py': ['sync-marks-blocked'],
    # 2026-11-22, U304: sync pair's verb split into its modules.
    'sync/pair_check.py': [
        'account-folder',
        'decision-stale',
        'rekordbox-home',
        'sync-pair-replanned',
    ],
    # 2026-11-22, U304: sync pair's verb split into its modules.
    # 2026-12-22, U1201: the account's stale count, whose stop names the retry as a step.
    'sync/pair_cli.py': [
        'count-stale', 'read-stale', 'sync-pair-rehearsed', 'sync-pair-resumed',
        'sync-pair-steps-unread',
    ],  # U1095 joined, R-2926 the stale read
    # 2026-11-04, U202: the later change calls joined.
    'sync/pair_merge.py': ['addition-later', 'removal-later', 'time-unknown'],
    # 2026-12-29, U1220: pairs planned with nothing remembered of a database replaced since.
    'sync/pair_forget.py': ['sync-pair-rekordbox-forgotten'],
    # 2026-12-29, U1238.
    'sync/pair_rename.py': ['sync-pair-name-kept', 'sync-pair-name-refused'],
    # 2026-12-11, U1115: a pair read whole is held, and a plan stopped part way gates what it read.
    'sync/pair_held.py': ['sync-pair-reads-held', 'sync-pair-reads-unkept', 'sync-pair-reads-unread'],
    # 2026-11-22, U304: sync pair's verb split into its modules.
    # 2026-12-11, U1112: a row kept for a release the service swapped or withdrew.
    # 2026-12-11, U1115: a plan stopped part way.
    # 2026-12-18, U1145: a stop at the account gate with the rekordbox half approved.
    'sync/pair_model.py': [
        'intake-list-unusable',
        'label-playlist-unreadable',
        'landing-undone',  # 2026-12-29, R-3304.
        'landing-unread',
        'on-hold',
        'opening-track-unsure',  # 2026-12-23, R-2964.
        'order-pending',
        'order-refused',
        'outbound-remove-refused',
        'own-add-unsure',  # 2026-12-25, R-3093.
        'playlist-pair',
        'read-stale',  # 2026-12-22, R-2926.
        'sync-pair-account-lagging',
        'sync-pair-account-settling',
        'sync-pair-add-unconfirmed',  # 2026-12-23, R-2941.
        'sync-pair-ambiguous',
        'sync-pair-awaiting',
        'sync-pair-finishing',
        'sync-pair-landing-undone',  # 2026-12-29, R-3304.
        'sync-pair-landing-unread',
        'sync-pair-later-change',
        'sync-pair-left-out',
        'sync-pair-made-again',  # 2026-12-29, U1220.
        'sync-pair-not-brought',
        'sync-pair-not-discovered',
        'sync-pair-nothing',
        'sync-pair-on-hold',
        'sync-pair-order-pending',
        'sync-pair-out-of-scope',
        'sync-pair-plan-stopped',
        'sync-pair-released',
        'sync-pair-relinked',
        'sync-pair-skipped',
        'sync-pair-steps-unwritten',
        'sync-pair-stopped-unread',
        'sync-pair-time-unknown',
        'sync-pair-twin-unpaired',
        'sync-pair-unknown',
        'sync-pair-unmatched',
        'sync-pair-unread',
        'sync-pair-unwritten',
        'sync-pair-withdrawn',
        'sync-pair-withheld',
        'sync-pair-written',
        'unavailable-transient',
        'window-lags',
    ],
    # 2026-11-22, U304: sync pair's verb split into its modules.
    'sync/pair_plan.py': [
        'order-from-before-an-add',  # 2026-12-25, R-3126.
        'order-moved-since-stop',
    ],
    # 2026-11-04, U202: the rekordbox side of a pair made from the account.
    'sync/pair_reverse.py': ['decision-stale'],
    # 2026-11-22, U304: sync pair's verb split into its modules.
    'sync/pair_screen.py': ['account-discovery'],
    'sync/playlists.py': [
        'already-swept',
        'favorites-placeholder',
        'in-flight',
        'intake-list-unusable',
        'label-debris',
        'label-folder',
        'label-playlist-unreadable',
        'pair-released',  # 2026-12-23, U1211: the account side of a released pair.
        'resolved-not-acquired',
        'set-playlist',
        'sync-only-refused',  # 2026-12-22, U1167: --only names what the pass cannot take.
        'sync-source-lookups-failed',
    ],
    # 2026-11-05, U221: sync release lets a twin's held tracks go.
    'sync/release_cli.py': [
        'nothing-held',
        'sync-release-left',
        'sync-release-not-a-twin',
        'sync-release-nothing',
        'sync-release-released',
        'sync-release-unnamed',
    ],
    # 2026-11-15, U287: the removed tracks plan and its verb joined.
    # 2026-11-21, U288: the apply's stale plan and unverified read back, and
    # the applied warning.
    # 2026-11-21, U320: the reader's refusal of served rows, a playlist that opened.
    'sync/removed.py': [
        'decision-stale',
        'intake-list-unusable',
        'keep-folder-unresolved',  # 2026-12-03, U1059: the keep folders' refusal.
        'session-committed-unverified',
        'sync-removed',
    ],
    # 2026-11-21, U320: the withheld hearts, the playlists seen unavailable
    # and retired, and the retire step's warning and digest kind.
    # 2026-12-22, U1178: the rehearsal's stale frozen plan and its two warnings.
    'sync/removed_cli.py': [
        'decision-stale',
        'sync-removed-applied',
        'sync-removed-hearts-withheld',
        'sync-removed-nothing-rehearsed',
        'sync-removed-partial',
        'sync-removed-playlist-gone',
        'sync-removed-playlist-retired',
        'sync-removed-playlist-unavailable',
        'sync-removed-records-unreadable',
        'sync-removed-rehearsed',
        # 2026-12-11, R-2650: the service's edits, kept and named.
        'sync-removed-relinked',
        'sync-removed-retire',
        'sync-removed-retired-now',
        'sync-removed-withdrawn',
    ],
    # 2026-11-23, R-1716: the kept reads' three warnings.
    'sync/removed_kept.py': [
        'sync-removed-reads-kept',
        'sync-removed-reads-unkept',
        'sync-removed-reads-unread',
    ],
    'sync/run.py': ['sync-source-lookups-failed', 'utf-8'],
    # 2026-11-12, U242: the strip verb joined.
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'sync/strip_cli.py': [
        'changed-since-plan',
        'internal-error',
        'nothing-left',
        'prefix-strip',
        'sync-strip',
        'sync-strip-changed-since-plan',
        'sync-strip-nothing',
    ],
    # 2026-11-12, U242: the migration verb joined.
    'sync/taken_cli.py': ['sync-taken'],
    # 2026-11-01, U149: the custom playlist twins and their backfill.
    'sync/twins.py': [
        'custom-playlist-twins',
        'custom-playlist-twins-landed',
        'custom-playlist-twins-unpaired',
        'decision-stale',
        'session-committed-unverified',
        'whitelist-violation',
    ],
    'sync/twins_cli.py': [
        'sync-twins-folder-absent',  # 2026-12-22, U1204: a mapped folder the account does not hold.
        'sync-twins-left',
        'sync-twins-listing-short',
        'sync-twins-made',
        'sync-twins-missing',
        'sync-twins-moved',  # 2026-12-17, U1133
        'sync-twins-not-moved',  # 2026-12-17, U1133
        'sync-twins-nothing',
        # 2026-12-09, U1093: the backfill rehearsed on a copy.
        'sync-twins-rehearsed',
    ],
    # 2026-12-11, R-2653: the record of what sync removed kept as the service's edit.
    'sync/removed_withdrawn.py': ['sync-removed-withdrawn-record-unusable', 'utf-8'],
    # 2026-11-21, U320: the record of not found answers.
    'sync/unavailable.py': ['sync-unavailable-record-unusable', 'utf-8'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'sync/unmark_cli.py': [
        'already-unmarked',
        'internal-error',
        'marked-again',
        'renamed-since-mark',
        'sync-unmark',
        'sync-unmark-changed-since-plan',
        'sync-unmark-no-mark',
    ],
    'sync/watermarks.py': ['sync-watermark-unusable', 'utf-8'],
}

NAMED_WITHOUT_OWN = {
    'sync/leftovers.py': ['sync-leftovers-unusable'],  # 2026-12-09, U1088.
    'sync/marks.py': ['sync-marks-blocked'],  # 2026-12-23, U1206: a caller settles its run on it.
    # 2026-11-22, U304: sync pair's verb split into its modules.
    'sync/pair_model.py': [
        'sync-pair-account-lagging',
        'sync-pair-account-settling',
        'sync-pair-steps-unwritten',
    ],
    # 2026-11-05, U221.
    'sync/playlists.py': ['sync-only-refused'],  # 2026-12-22, U1167: the --only refusal.
    'sync/release_cli.py': ['sync-release-not-a-twin', 'sync-release-unnamed'],
    # 2026-11-21, U320: the reader's refusal of rows a playlist served.
    'sync/removed.py': ['intake-list-unusable', 'keep-folder-unresolved'],  # U1059 joined 2026-12-03.
    'sync/removed_withdrawn.py': ['sync-removed-withdrawn-record-unusable'],  # 2026-12-11, R-2653.
}

NAMED_WITH_OWN = {
    'sync/leftovers.py': ['sync-leftovers-unusable'],  # 2026-12-09, U1088.
    'sync/marks.py': ['sync-marks-blocked'],  # 2026-12-23, U1206: a caller settles its run on it.
    # 2026-11-22, U304: sync pair's verb split into its modules.
    'sync/pair_model.py': [
        'sync-pair-account-lagging',
        'sync-pair-account-settling',
        'sync-pair-steps-unwritten',
    ],
    'sync/playlists.py': [
        'already-swept',
        'favorites-placeholder',
        'in-flight',
        'label-debris',
        'label-folder',
        'pair-released',  # 2026-12-23, U1211: the account side of a released pair.
        'set-playlist',
        'sync-only-refused',  # 2026-12-22, U1167: the --only refusal.
    ],
    # 2026-11-05, U221.
    'sync/release_cli.py': ['sync-release-not-a-twin', 'sync-release-unnamed'],
    # 2026-11-21, U320: the reader's refusal of rows a playlist served.
    'sync/removed.py': ['intake-list-unusable', 'keep-folder-unresolved'],  # U1059 joined 2026-12-03.
    'sync/removed_withdrawn.py': ['sync-removed-withdrawn-record-unusable'],  # 2026-12-11, R-2653.
}

NAMED_WITH_INTEGER = frozenset({
    'sync/removed.py',  # 2026-11-21, U320: the read back's twenty differences beside the reader's refusal.
})

LITERAL_HOLDERS = {
    'sync/artifacts.py': ['sync-artifacts-unusable'],
    'sync/leftovers.py': ['sync-leftovers-unusable'],  # 2026-12-09, U1088.
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-12-22, U1168: the music folder refusal of a job's reading.
    'sync/mark_cli.py': ['internal-error', 'library-volume-unmounted', 'sync-mark-record-unusable'],
    'sync/mark_record.py': ['sync-mark-record-unusable'],
    'sync/marks.py': ['sync-marks-blocked'],
    # 2026-11-22, U304: sync pair's verb split into its modules.
    'sync/pair_check.py': ['decision-stale'],
    # 2026-11-22, U304: sync pair's verb split into its modules.
    'sync/pair_model.py': [
        'intake-list-unusable',
        'label-playlist-unreadable',
        'outbound-remove-refused',
        'sync-pair-account-lagging',
        'sync-pair-account-settling',
        'sync-pair-out-of-scope',
        'sync-pair-steps-unwritten',
        'sync-pair-unknown',
        'unavailable-transient',
    ],
    # 2026-11-04, U202: the rekordbox side of a pair made from the account.
    'sync/pair_reverse.py': ['decision-stale'],
    'sync/playlists.py': [
        'intake-list-unusable',
        'label-playlist-unreadable',
        'sync-only-refused',  # 2026-12-22, U1167: the --only refusal.
        'sync-source-lookups-failed',
    ],
    # 2026-11-05, U221.
    'sync/release_cli.py': ['sync-release-not-a-twin', 'sync-release-unnamed'],
    # 2026-11-21, U288: the removal's stale plan and unverified read back.
    # 2026-11-21, U320: the reader's refusal of rows a playlist served.
    'sync/removed.py': [  # U1059 joined the keep folders' refusal, 2026-12-03.
        'decision-stale', 'intake-list-unusable', 'keep-folder-unresolved', 'session-committed-unverified',
    ],
    'sync/removed_cli.py': ['decision-stale'],  # 2026-12-22, U1178: the rehearsal's stale frozen plan.
    'sync/run.py': ['sync-source-lookups-failed'],
    # 2026-11-12, U242: the strip verb joined.
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'sync/strip_cli.py': ['internal-error'],
    # 2026-11-01, U149: the twins' stale plan, unverified read back and confinement.
    'sync/twins.py': ['decision-stale', 'session-committed-unverified', 'whitelist-violation'],
    # 2026-12-11, R-2653: the record of what sync removed kept as the service's edit.
    'sync/removed_withdrawn.py': ['sync-removed-withdrawn-record-unusable'],
    # 2026-11-21, U320: the record of not found answers.
    'sync/unavailable.py': ['sync-unavailable-record-unusable'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'sync/unmark_cli.py': ['internal-error'],
    'sync/watermarks.py': ['sync-watermark-unusable'],
}

LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    'sync/removed.py',  # 2026-11-21, U288: the read back names its first twenty differences.
    'sync/twins.py',  # 2026-12-10, U1104: the twins refusal names its first ten track rows.
    'sync/unavailable.py',  # 2026-11-21, U320: a playlist retires a day after its first not found.
})
