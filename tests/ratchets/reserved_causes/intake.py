"""Reserved cause pins for ``intake``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    # 2026-12-29, U1232: a holding playlist that no longer holds the tracks at the write.
    'intake/archive_removal.py': ['decision-stale'],
    # 2026-12-29, U1217: the INBOX playlist a landing joins, moved or not as planned, and
    # the verbs whose sessions explain a playlist gone.
    'intake/inbox_join.py': [
        'backup-restore',
        'bare-metal-recovery',
        'capture-restore',
        'decision-stale',
        'inbox-rotate',
        'intake-unland',
        'tree-rebuild',
        'whitelist-violation',
    ],
    # 2026-12-22, U1171: inbox split, its engine and its verb.
    'intake/split.py': [
        'decision-stale',
        'inbox-split-batch-unfound',
        'inbox-split-name-held',
        'session-committed-unverified',
    ],
    'intake/split_cli.py': [
        'split-applied', 'split-nothing-planned', 'split-rehearsed', 'split-rows-stay',
    ],
    # 2026-12-19, U1156: intake unland's refusals and notes.
    'intake/unland.py': [
        'decision-stale',
        'intake-unland',
        'internal-error',
        'snapshot-integrity-failed',
        'unland-row-refused',
        'unland-rows-invalid',
        'utf-8',
    ],
    'intake/unland_cli.py': [
        'intake-unland-files-stayed', 'intake-unland-records-unreadable', 'refused-by-policy',
    ],
    # 2026-12-17, U1142: playlist add's notes; 2026-12-19, U1152: its order file's ignored rows.
    'intake/playlist_add_cli.py': [
        'playlist-add-already',
        'playlist-add-nothing',
        'playlist-add-order-ignored',
        'playlist-add-paired',
        'playlist-add-rehearsed',
        'playlist-added',
    ],
    # 2026-12-10, U1097: playlist redate, its engine and its verb.
    'intake/redate.py': [
        'decision-stale',
        'internal-error',
        'playlist-redate',
        'whitelist-violation',
    ],
    # 2026-12-10, U1105: the account read again under another title, and a folder unread.
    'intake/redate_cli.py': [
        'internal-error',
        'redate-elsewhere',
        'redate-held',
        'redate-nothing',
        'redate-rehearsed',
        'redate-renamed',
        'redate-stale',
        'redate-unread',
    ],
    # 2026-11-23, U331: analyze check moved from analysis, no toggle gating its verb.
    'intake/check_cli.py': [
        'analysis-check-dyn-constant',  # 2026-12-19, U1154: a dyn row on a constant grid.
        'analysis-check-nothing',
        'analysis-check-records-unread',
        'analysis-suspect',
    ],
    # 2026-11-23, U331: the rehearsal moved from core to the one package that used it.
    # 2026-12-09, U1093: the copy's integrity check joined, one home for both rehearsals.
    # 2026-12-23, U1209: a live database another process wrote is planned again.
    'intake/rehearsal.py': [
        'internal-error', 'output-exists', 'rehearsal-library-moved', 'snapshot-integrity-failed',
    ],
    # 2026-12-09, U1093: the rehearsal rule's driver for a verb beside the landing.
    'intake/rehearsal_verbs.py': ['differs-in-writes', 'internal-error', 'rehearsal-required'],
    # 2026-12-17, U1138: the visit's verbs rehearse themselves, kept by their scope.
    'intake/rehearsal_scoped.py': ['internal-error', 'rehearsal-copy-incomplete'],
    # 2026-11-23, U331: analyze check's engine moved from analysis with its verb.
    'intake/rekordbox_check.py': ['analysis-check-landing-unknown'],
    # Re-pinned on the merge of main at 004cb9d (U128) into grok/290, 2026-10-10:
    # ONE kebab literal joined in intake/account_playlists.py and nothing left,
    # account-playlist-left-out, the WARNING code naming tracks no mirror holds.
    # Measured on the merged tree; do not bring back a package-wide total tuple.
    'intake/account_playlists.py': [
        'account-playlist-left-out',
        'intake-jobs-unusable',  # 2026-12-22, U1171: a job named outright refused by name.
        'job-unknown',  # 2026-12-22, U1171: the store's refusal of an unknown job, read as one.
    ],
    'intake/acrcloud.py': [
        'auth-failed',
        'credential-missing',
        'intake-recognition-failed',
        'intake-recognition-spend-bound',
        'intake-recognition-unready',
        'per-run',
        'provider-quota',
        'utf-8',
    ],
    'intake/candidates.py': ['no-candidates', 'provider-candidate'],
    # Re-pinned on the merge of main at e686759 into grok/297, 2026-10-10:
    # THREE kebab literals joined in intake/cli.py and nothing left,
    # set-account-unnamed and set-account-unreachable (WARNING codes) plus
    # intake-set-account (the account gate's name-only digest kind).
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/cli.py': [
        'intake-artifacts',
        'intake-hearts-withheld',
        'intake-playlist-unnamed',  # 2026-12-23, U1205: a job queued with no account name read.
        'intake-playlist-withheld',
        'intake-set-account',
        'intake-staging',
        'internal-error',
        'job-unknown',
        'no-tracks',
        'nothing-identified',
        'set-account-unnamed',
        'set-account-unreachable',
    ],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/cli_identify.py': [
        'intake-list-unusable',
        'intake-recognition-failed',
        'library-volume-unmounted',
        'mix-scratch-left',
        'recognition-cache-unwritten',
        'recognition-cached',
        'recognition-in-parts',
        'recognition-incomplete',
        'tracklist-unwritten',
        'tracklist-written',
        'unavailable-transient',
        'utf-8',
    ],
    'intake/collection_xml.py': ['intake-export-is-stub', 'library-export-unusable', 'utf-8'],
    'intake/fetch.py': ['utf-8'],
    # 2026-10-26, U154: the shelved name rule fails closed on an unreadable record.
    'intake/batch_name.py': ['internal-error'],
    # 2026-11-11, R-1499: the staging folder's reading, lifted out of
    # ``label/go.py`` with its two literals, and the sync pass's record joined.
    'intake/beside.py': [
        'intake-list-unusable',
        'label-go-tails',
        'refused-by-policy',  # 2026-11-11, R-1499 round one: what arrived during a tail.
        'sync-pass-tails',
    ],
    # 2026-10-31, U165: the landing's filing after its commit joined.
    # 2026-12-10, U1096: the warnings a rehearsal's filing on the copy and a
    # genre half not added whole carry joined.
    'intake/filing.py': [
        'adopt-entries-failed',
        'filed-differently',
        'intake-rehearsal-not-filed',
        'landing-favorites-not-filed',
        'landing-filed-differently',
        'landing-not-filed',
        'not-filed',
        'nothing-to-file',
    ],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    # 2026-12-22, U1194: intake file and intake shelve rehearse themselves.
    'intake/file_cli.py': ['intake-file-nothing-to-rehearse', 'intake-file-rehearsed', 'intake-list-unusable'],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/land_native.py': [
        'account-archive',
        'custom-playlist-twins-folder-absent',  # 2026-12-22, U1204
        'custom-playlist-twins-homes-unread',  # 2026-12-17, U1133
        'custom-playlist-twins-left',
        'differs-in-paths',  # 2026-12-01, U964: the rehearsal's verdicts.
        'differs-in-writes',
        'dyn-not-written',
        'favorites-colour-held',
        'favorites-placed',
        'favorites-placement-skipped',
        'intake-inbox-playlist-deleted',  # 2026-12-29, U1217
        'intake-land-archive-failed',
        'intake-playlist-in-a-working-folder',  # 2026-12-29, U1239
        'intake-working-folder-not-found',  # 2026-12-29, U1239
        'internal-error',
        'land-native',
        'rehearsal-required',  # 2026-12-09, U1092: an apply the rule requires a rehearsal for.
        'rehearsal-verdict-refused',  # 2026-12-01, U964: the app's answer refused.
        'rows-await-analysis',
        # 2026-12-03, U974: vox-mostly-unscored and vox-unscored left, no warning now.
        'vox-not-written',
    ],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/native_plan.py': ['collection-unreadable', 'intake-list-unusable', 'tree-unconverged'],
    # 2026-10-26, U154: the shelve engine and its shell joined.
    'intake/shelve.py': ['decision-stale', 'intake-list-unusable', 'intake-staging-refused', 'internal-error', 'whitelist-violation'],
    # 2026-10-31, U164: a batch a landing filed is reported as already filed.
    'intake/shelve_cli.py': [
        'already-filed',
        'batch-already-filed',
        'batch-skipped',
        'intake-list-unusable',
        'shelve-rehearsed',
    ],
    'intake/imported_cli.py': [
        'intake-export-is-stub',
        'intake-list-unusable',
        'internal-error',
        'library-export-unusable',
        'not-imported',
        'path-permission-denied',
    ],
    # 2026-12-22, U1180: the set's playlist written on a copy, and one with nothing to rehearse.
    'intake/inspiration_cli.py': ['inspiration-nothing', 'inspiration-rehearsed'],
    'intake/ingest.py': [
        'intake-export-is-stub',
        'intake-list-unusable',
        'intake-staging-refused',
        'internal-error',
        'library-export-unusable',
        'tree-unconverged',
    ],
    # Re-pinned on the merge of main at 230f1d7 (U127) into grok/290, 2026-10-10:
    # TWO kebab literals joined in intake/land_cli.py and nothing left,
    # vox-not-written and vox-unscored, the WARNING codes a native write gives
    # for a landing that could tag no row and for a file with no score.
    # Measured on the merged tree; do not bring back a package-wide total tuple.
    # Re-pinned on the merge of main at e686759 into grok/297, 2026-10-10:
    # TWO kebab literals joined in intake/land_cli.py and nothing left,
    # account-archive and intake-land-archive-failed, the archive path U129 adds.
    # 2026-10-28, U156: the native label filing joined.
    'intake/label_filing.py': [
        'catalog-tree-undeclared',
        'decision-stale',
        'intake-list-unusable',
        'internal-error',
        'label-filing',
        'session-committed-unverified',
    ],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/land_cli.py': [
        'decision-stale',
        'intake-list-unusable',
        'intake-rehearsal-archive-skipped',
        'internal-error',
        'land-native',
        # 2026-12-02, U1040: the landing's phone clip warning, a warning code, not a cause.
        'landing-clips',
        'library-export-unusable',
        'library-root-unreachable',
        # 2026-12-09, U1093: the copy's integrity check moved to rehearsal.py, its one home.
    ],
    'intake/landing.py': [
        'decision-stale',
        'intake-list-unusable',
        'intake-staging-refused',
        'internal-error',
        'job-driver-held',
        'label-row-incomplete',
        'label-row-needs-review',
        'label-row-unmatched',
        'label-tree-unwritten',
        'library-export-unusable',
        'library-root-unreachable',
        'output-exists',
        'path-permission-denied',
        'utf-8',
    ],
    # 2026-12-11, U1113: the listing's held back check keys joined.
    'intake/missing_cli.py': [
        'held-back',
        'held-back-unread',
        'intake-list-unusable',
        'job-unknown',
        'library-volume-unmounted',
        # 2026-12-21, U1166: the check naming the rows a recorded set holds.
        'on-set',
        'unavailable-transient',
        'utf-8',
    ],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/native.py': ['decision-stale', 'internal-error', 'land-native', 'whitelist-violation'],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/normalize.py': ['intake-list-unusable'],
    # 2026-12-08, U1077: intake file refuses a file at a rate rekordbox will not export.
    'intake/pipeline.py': ['intake-list-unusable', 'lossy-refused'],
    # 2026-12-08, U1077: the warnings a landing names a conversion and a failed one under.
    'intake/convert.py': ['intake-converted', 'intake-not-converted', 'latin-1'],
    'intake/recognize.py': ['intake-recognition-unready'],
    # U166, 2026-10-28: the INBOX / Analyze clear, its engine and its verb.
    # 2026-12-19, U1154: a --leave naming a row the playlist does not hold.
    'intake/analyzed.py': [
        'analyzed-leave-unmatched',
        'decision-stale',
        'inbox-analyzed',
        'session-committed-unverified',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'intake/analyzed_cli.py': [
        'analyzed-cleared',
        'analyzed-nothing-planned',
        'analyzed-rehearsed',  # 2026-12-17, U1138: the clear written on a copy.
        'analyzed-rows-waiting',
    ],
    # U134, 2026-10-12: the INBOX refill, its engine and its verb.
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/refill.py': [
        'decision-stale',
        'inbox-refill',
        'job-unknown',
        'refill-playlist-outside-inbox',
        'session-committed-unverified',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'intake/refill_cli.py': [
        'refill-applied',
        'refill-left-out',
        'refill-nothing-planned',
        'refill-playlist-unfound',
        'refill-records-unreadable',
        'refill-rehearsed',  # 2026-12-22, U1180: the refill written on a copy.
    ],
    'intake/repair.py': ['path-repair'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'intake/repair_cli.py': ['path-repair', 'rename-incomplete'],
    'intake/rotate.py': [
        'decision-stale',
        'inbox-rotate',
        'intake-old-undeclared',
        'internal-error',
        'tree-unconverged',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-12-12, U1119: rotate-rehearsed, the warning of the rotation's rehearsal.
    'intake/rotate_cli.py': [
        'internal-error',
        'report-as-of-invalid',
        'rotate-applied',
        'rotate-nothing-planned',
        'rotate-records-unreadable',
        'rotate-rehearsed',
    ],
    # 2026-10-12, U136, measured on the merge of main b43848a into the
    # branch: the posted day's two warnings joined, the fallback from the
    # branch's own build and the ignored flag from the fable fix.
    'intake/set_playlist.py': [
        'decision-stale',
        'inspiration-folder-undeclared',
        'intake-list-unusable',
        'job-unknown',
        'session-committed-unverified',
        'set-playlist',
        'set-playlist-left-out',
        'set-playlist-nothing-to-write',
        'set-playlist-posted-fallback',
        'set-playlist-posted-ignored',
        'set-playlist-unnamed',
        'set-playlist-written',
        'tree-unconverged',
    ],
}

NAMED_WITHOUT_OWN = {
    # 2026-12-01, U964: the app's answer refused over its rehearsal's verdict.
    'intake/land_native.py': ['rehearsal-required', 'rehearsal-verdict-refused'],  # U1092 joined
    # 2026-12-09, U1093: the rehearsal rule's driver names its refusal.
    'intake/rehearsal_verbs.py': ['rehearsal-required'],
    'intake/rehearsal.py': ['rehearsal-library-moved'],  # 2026-12-23, U1209
    # 2026-12-17, U1138: a short copy, refused rather than planned differently.
    'intake/rehearsal_scoped.py': ['rehearsal-copy-incomplete'],
    # 2026-12-19, U1154: a --leave naming a row INBOX / Analyze does not hold.
    'intake/analyzed.py': ['analyzed-leave-unmatched'],
    # 2026-12-22, U1171: hand taken jobs refused by name, and the split's two refusals.
    'intake/account_playlists.py': ['intake-jobs-unusable'],
    'intake/split.py': ['inbox-split-batch-unfound', 'inbox-split-name-held'],
    # U134, 2026-10-12.
    'intake/refill.py': ['refill-playlist-outside-inbox'],
    'intake/set_playlist.py': ['inspiration-folder-undeclared', 'set-playlist-unnamed'],
    # 2026-12-19, U1156: intake unland names its two refusals.
    'intake/unland.py': ['unland-row-refused', 'unland-rows-invalid'],
}

NAMED_WITH_OWN = {
    # 2026-12-01, U964: the app's answer refused over its rehearsal's verdict.
    'intake/land_native.py': ['rehearsal-required', 'rehearsal-verdict-refused'],  # U1092 joined
    # 2026-12-09, U1093: the rehearsal rule's driver names its refusal.
    'intake/rehearsal_verbs.py': ['rehearsal-required'],
    'intake/rehearsal.py': ['rehearsal-library-moved'],  # 2026-12-23, U1209
    # 2026-12-17, U1138: a short copy, refused rather than planned differently.
    'intake/rehearsal_scoped.py': ['rehearsal-copy-incomplete'],
    # 2026-12-19, U1154: a --leave naming a row INBOX / Analyze does not hold.
    'intake/analyzed.py': ['analyzed-leave-unmatched'],
    # 2026-12-22, U1171: hand taken jobs refused by name, and the split's two refusals.
    'intake/account_playlists.py': ['intake-jobs-unusable'],
    'intake/split.py': ['inbox-split-batch-unfound', 'inbox-split-name-held'],
    # U134, 2026-10-12.
    'intake/refill.py': ['refill-playlist-outside-inbox'],
    'intake/set_playlist.py': ['inspiration-folder-undeclared', 'set-playlist-unnamed'],
    # 2026-12-19, U1156: intake unland names its two refusals.
    'intake/unland.py': ['unland-row-refused', 'unland-rows-invalid'],
}

LITERAL_HOLDERS = {
    'intake/archive_removal.py': ['decision-stale'],  # 2026-12-29, U1232.
    'intake/inbox_join.py': ['decision-stale', 'whitelist-violation'],
    # 2026-12-19, U1156: intake unland, its engine and its verb.
    'intake/unland.py': [
        'decision-stale', 'internal-error', 'snapshot-integrity-failed', 'unland-row-refused',
        'unland-rows-invalid',
    ],
    'intake/unland_cli.py': ['refused-by-policy'],
    # 2026-12-10, U1097: playlist redate, its engine and its verb.
    'intake/redate.py': ['decision-stale', 'internal-error', 'whitelist-violation'],
    'intake/redate_cli.py': ['internal-error'],
    # 2026-11-23, U331: analyze check moved from analysis, no toggle gating its verb.
    'intake/check_cli.py': ['analysis-suspect'],
    # 2026-11-23, U331: the rehearsal moved from core to the one package that used it.
    # 2026-12-09, U1093: the copy's integrity check joined, one home for both rehearsals.
    # 2026-12-23, U1209: a live database another process wrote is planned again.
    'intake/rehearsal.py': [
        'internal-error', 'output-exists', 'rehearsal-library-moved', 'snapshot-integrity-failed',
    ],
    # 2026-12-09, U1093: the rehearsal rule's driver for a verb beside the landing.
    'intake/rehearsal_verbs.py': ['internal-error', 'rehearsal-required'],
    # 2026-12-22, U1171: hand taken jobs refused by name, and inbox split's engine.
    'intake/account_playlists.py': ['intake-jobs-unusable', 'job-unknown'],
    'intake/split.py': [
        'decision-stale',
        'inbox-split-batch-unfound',
        'inbox-split-name-held',
        'session-committed-unverified',
    ],
    # 2026-12-17, U1138: the visit's verbs rehearse themselves, kept by their scope.
    'intake/rehearsal_scoped.py': ['internal-error', 'rehearsal-copy-incomplete'],
    # 2026-11-23, U331: analyze check's engine moved from analysis with its verb.
    'intake/rekordbox_check.py': ['analysis-check-landing-unknown'],
    'intake/acrcloud.py': [
        'auth-failed',
        'credential-missing',
        'intake-recognition-failed',
        'intake-recognition-spend-bound',
        'intake-recognition-unready',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/cli.py': ['internal-error', 'job-unknown'],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/cli_identify.py': [
        'intake-list-unusable',
        'intake-recognition-failed',
        'library-volume-unmounted',
        'unavailable-transient',
    ],
    'intake/collection_xml.py': ['intake-export-is-stub', 'library-export-unusable'],
    # 2026-10-26, U154: the shelved name rule fails closed on an unreadable record.
    'intake/batch_name.py': ['internal-error'],
    # 2026-11-11, R-1499: lifted from the go, and what arrived during a tail.
    'intake/beside.py': ['intake-list-unusable', 'refused-by-policy'],
    # 2026-10-31, U165: the landing's filing after its commit joined.
    'intake/filing.py': ['adopt-entries-failed'],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/file_cli.py': ['intake-list-unusable'],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/land_native.py': ['internal-error', 'rehearsal-required', 'rehearsal-verdict-refused'],  # 2026-12-01, U964; U1092
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/native_plan.py': ['collection-unreadable', 'intake-list-unusable', 'tree-unconverged'],
    # 2026-10-26, U154: the shelve engine and its shell joined.
    'intake/shelve.py': ['decision-stale', 'intake-list-unusable', 'intake-staging-refused', 'internal-error', 'whitelist-violation'],
    'intake/shelve_cli.py': ['intake-list-unusable'],
    'intake/imported_cli.py': [
        'intake-export-is-stub',
        'intake-list-unusable',
        'internal-error',
        'library-export-unusable',
        'path-permission-denied',
    ],
    'intake/ingest.py': [
        'intake-export-is-stub',
        'intake-list-unusable',
        'intake-staging-refused',
        'internal-error',
        'library-export-unusable',
        'tree-unconverged',
    ],
    # 2026-10-28, U156: the native label filing joined.
    'intake/label_filing.py': [
        'catalog-tree-undeclared',
        'decision-stale',
        'intake-list-unusable',
        'internal-error',
        'session-committed-unverified',
    ],
    'intake/land_cli.py': [
        'cancelled',  # 2026-10-31, U162: an interrupted rehearsal.
        'decision-stale',
        'intake-list-unusable',
        'internal-error',
        'library-export-unusable',
        # 2026-10-28, U156: --label on an unreachable library root.
        'library-root-unreachable',
        # 2026-12-09, U1093: a rehearsal's copy failing its integrity check moved to rehearsal.py.
    ],
    'intake/landing.py': [
        'decision-stale',
        'intake-list-unusable',
        'intake-staging-refused',
        'internal-error',
        'job-driver-held',
        'library-export-unusable',
        'library-root-unreachable',
        'output-exists',
        'path-permission-denied',
    ],
    'intake/missing_cli.py': [
        'intake-list-unusable',
        'job-unknown',
        'library-volume-unmounted',
        'unavailable-transient',
    ],
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/native.py': ['decision-stale', 'internal-error', 'whitelist-violation'],
    'intake/normalize.py': ['intake-list-unusable'],
    # 2026-12-08, U1077: intake file refuses a file at a rate rekordbox will not export.
    'intake/pipeline.py': ['intake-list-unusable', 'lossy-refused'],
    'intake/recognize.py': ['intake-recognition-unready'],
    # U166, 2026-10-28: the INBOX / Analyze clear, its engine and its verb.
    # 2026-12-19, U1154: a --leave naming a row the playlist does not hold.
    'intake/analyzed.py': [
        'analyzed-leave-unmatched',
        'decision-stale',
        'session-committed-unverified',
    ],
    # U134, 2026-10-12: the INBOX refill, its engine and its verb.
    # 2026-11-22, U307: re-measured after the intake split: literals moved with their code or left with dead code, none joined.
    'intake/refill.py': [
        'decision-stale',
        'job-unknown',
        'refill-playlist-outside-inbox',
        'session-committed-unverified',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'intake/repair_cli.py': ['rename-incomplete'],
    'intake/rotate.py': [
        'decision-stale',
        'intake-old-undeclared',
        'internal-error',
        'tree-unconverged',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'intake/rotate_cli.py': ['internal-error', 'report-as-of-invalid'],
    'intake/set_playlist.py': [
        'decision-stale',
        'inspiration-folder-undeclared',
        'intake-list-unusable',
        'job-unknown',
        'session-committed-unverified',
        'set-playlist-unnamed',
        'tree-unconverged',
    ],
}

LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    'intake/acrcloud.py',
    'intake/cli_identify.py',  # 2026-11-22, U307: the recognition counts moved with their code.
    'intake/imported_cli.py',
    'intake/land_cli.py',  # 2026-10-31, U162: the rehearsal's counts joined.
    'intake/rehearsal_scoped.py',  # 2026-12-17, U1138: the copy's sizes in bytes.
    'intake/rekordbox_check.py',  # 2026-11-23, U331: moved from analysis, the wheel's twelve.
    'intake/split.py',  # 2026-12-22, U1171: the batch day's month and its counts.
    'intake/unland.py',  # 2026-12-19, U1156: the reasons shown, ten at most.
})

# 2026-12-17, U1138: the copy's sizes are counted in bytes beside its refusal.
NAMED_WITH_INTEGER = frozenset({
    'intake/rehearsal_scoped.py',
    'intake/split.py',  # 2026-12-22, U1171
    'intake/unland.py',  # 2026-12-19, U1156
})
