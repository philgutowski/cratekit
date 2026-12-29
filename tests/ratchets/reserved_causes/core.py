"""Reserved cause pins for ``core``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    'core/active_taxonomy.py': ['config-unusable', 'library-volume-unmounted', 'utf-8'],
    'core/backup_facts.py': [
        'grant-path-access',
        'never-recorded',
        'recorded-in-the-future',
        'repair-backup-facts',
        'upgrade-cratekit',
        'utf-8',
    ],
    'core/backup_lock.py': ['database-backup-running'],  # 2026-12-29, U1237
    'core/binaries.py': [
        'fix-binary-override',
        'from-source',
        'install-binary',
        'install-binary-source-unknown',
        'keyfinder-cli',
        'unsupported-platform',
        'yt-dlp',
        'yt-dlp-missing',  # 2026-11-23, U331: the refusal joined from core/binary_refusal.py.
    ],
    'core/cause.py': [
        'account-mirror-ambiguous',  # 2026-10-15, U147
        'adapter-broken',
        'adds-only-violated',  # 2026-12-09, U1092
        'adopt-entries-failed',
        'adopt-item-absent',
        'adoption-file-unidentifiable',
        'adoption-ledger-unusable',
        'analysis-check-landing-unknown',  # 2026-10-31, U167
        'analysis-suspect',  # 2026-10-31, U167
        'analysis-write-failed',
        'analyze-adopt-unwritten',  # 2026-11-23, U327
        'analyzed-leave-unmatched',  # 2026-12-19, U1154
        'anlz-modified',
        'app-version-pin-drift',
        'app-version-pin-unrecorded',
        'app-version-probe-refused',  # 2026-11-30, U978
        'app-version-unlocated',  # 2026-11-30, U978
        'archive-holds-a-different-recording',
        'archive-verify-failed',
        'auth-failed',
        'awaiting-human-action',
        'awaiting-import',
        # 2026-10-12, U138: the session's age rule refusal joined.
        'backup-acknowledgment-backup-too-old',
        'backup-acknowledgment-missing',
        'backup-acknowledgment-no-terminal',
        'backup-database-changed',  # 2026-12-29, U1237
        'backup-destination-foreign',  # 2026-11-30, U977.
        'backup-destination-unreadable',  # 2026-11-30, U977.
        'backup-facts-unreadable',
        'backup-nothing-ran',
        'backup-transfer-failed',
        'bandcamp-label-unwritten',  # 2026-11-01, U177
        'bandcamp-record-unusable',  # 2026-10-28, U176
        'blocked-by-pending-action',
        'canary-read-failed',
        'catalog-tree-undeclared',
        'catalogue-parse-broken',
        'catalogue-unreachable',
        'cloud-sync-active',
        'cloud-sync-unreadable',
        'collection-row-unmapped',
        'collection-unreadable',
        'config-unusable',
        'converge-tree-unknown',  # 2026-12-29, U1225
        'credential-index-unreadable',
        'credential-missing',
        'cutover-already-recorded',
        'cutover-export-missing',
        'cutover-native-write-taken',
        'cutover-open-run',
        'cutover-root-unresolved',
        'cutover-snapshot-missing',
        'cutover-tree-undeclared',
        'cutover-xml-pending',
        'database-absent',
        'database-backup-running',  # 2026-12-29, U1237
        'database-open-failed',
        'db-schema-pin-drift',
        'decision-digest-mismatch',  # 2026-11-25, U962
        'decision-digest-required',  # 2026-11-25, U962
        'decision-required',
        'decision-stale',
        'decision-unknown-gate',
        'deletion-evidence-incomplete',
        'deletion-reference-set-incomplete',
        'deletion-watermark-unusable',
        'destination-not-configured',
        'destination-too-small',  # 2026-12-14, U1122.
        'doctor-check-failed',
        'encoder-failed',
        'encoder-missing',
        'energy-calibration-missing',
        'energy-calibration-unreadable',
        'export-playlist-ambiguous',
        'export-playlist-empty',
        'export-playlist-unknown',
        'export-set-ambiguous',
        # 2026-10-13, U140: the set rename's refusal joined.
        'export-set-rename-unresolved',
        'favorites-add-invalid',  # 2026-12-01, U989
        'favorites-class-undeclared',
        'favorites-pink-colour-missing',
        'favorites-row-unknown',  # 2026-12-01, U989
        'favorites-source-missing',
        'fork-refused',  # 2026-11-30, U975
        'gate-not-reached',  # 2026-11-06, R-1349
        'governed-tree-absent',
        'inbox-split-batch-unfound',  # 2026-12-22, U1171
        'inbox-split-name-held',  # 2026-12-22, U1171
        'inspiration-folder-undeclared',
        'intake-export-is-stub',
        'intake-flow-absent',
        'intake-jobs-unusable',  # 2026-12-22, U1171
        'intake-list-unusable',
        'intake-old-undeclared',
        'intake-recognition-failed',
        'intake-recognition-spend-bound',
        'intake-recognition-unready',
        'intake-staging-refused',
        'internal-error',
        'job-driver-held',
        'job-not-retryable',
        'job-schema-mismatch',
        'job-unknown',
        'keep-folder-unresolved',  # 2026-12-03, U1059
        'keychain-approval-needed',  # 2026-12-01, U1013
        'label-catalogue-unbound',
        'label-heard-ambiguous',
        'label-heard-invalid',
        'label-heard-no-releases',
        'label-heard-no-year-playlist',
        'label-heard-not-in-playlist',
        'label-heard-not-product-made',
        'label-intent-unusable',
        'label-list-unusable',
        'label-listing-kept-unusable',  # 2026-11-05, U217.
        'label-name-invalid',
        'label-new-playlists-no-folder',
        'label-playlist-unreadable',
        'label-playlists-ambiguous',
        'label-playlists-incomplete',
        'label-playlists-reads-unusable',  # 2026-11-01, R-1091.
        'label-registry-empty',
        'label-sweep-incomplete',
        'label-sync-unanswerable',
        'label-sync-unlisted',  # R-1114, 2026-11-01
        'label-sync-unusable',
        'label-unknown',
        'label-watermark-unusable',
        'library-copied-without-fork',  # 2026-11-30, U975
        'library-database-missing',
        'library-database-not-rekordbox',
        'library-directory-missing',
        'library-export-unusable',
        'library-fingerprint-unreadable',
        'library-fork-unfinished',  # 2026-11-30, U975
        'library-identity-record-unusable',  # 2026-11-30, U975
        'library-paths-majority-unresolved',
        'library-root-absent',
        'library-root-foreign',  # 2026-11-21, #893
        'library-root-unproven',  # 2026-11-21, #893
        'library-root-unreachable',
        'library-volume-mismatch',
        'library-volume-not-mounted',  # 2026-11-30, U982: a drive away, read off its slot.
        'library-volume-unmounted',
        'link-majority-unclear',
        'link-probe-invalid',
        'link-row-unknown',
        'link-value-minority',
        'link-value-unheld',
        'lossy-refused',
        'mapped-volume-mismatch',
        'mapped-volume-unmounted',
        'mixed-permanent-failures',
        'module-extras-missing',
        'mytag-category-template-missing',
        'no-evidence',
        'no-snapshot-available',
        'organize-folder-unknown', 'organize-folder-usage',  # 2026-12-29, U1246
        'outbound-account-unbound',
        'outbound-export-required',
        'outbound-item-absent',
        'outbound-ledger-unusable',
        'outbound-record-moved',
        'outbound-remove-refused',
        'output-exists',
        'path-locked',
        'path-permission-denied',
        'path-read-only',
        'playlist-add-ambiguous',  # 2026-12-17, U1142
        'playlist-add-invalid',  # 2026-12-17, U1142
        'playlist-add-refused',  # 2026-12-17, U1142
        'playlist-add-row-unknown',  # 2026-12-17, U1142
        'playlist-add-unknown',  # 2026-12-17, U1142
        'provider-account-mismatch',
        'provider-account-rebind-held',
        'provider-account-rebind-no-terminal',
        'provider-account-record-unreadable',
        'provider-blocked',
        'provider-budget',  # 2026-11-12, U278
         'provider-call-ceiling',  # 2026-11-02, U193
        'provider-cooldown',
        'provider-gate-held',
        'provider-night-budget',  # 2026-11-21, U293
        'provider-no-answer',  # 2026-12-29, U1223
        'pyrekordbox-pin-drift',
        'rating-scale-unknown',
        'rclone-missing',
        'read-only',
        'rebuild-actor-required',
        'rebuild-derivation-empty',
        'rebuild-derivation-incomplete',
        'rebuild-tree-not-derivable',  # 2026-11-05, U219
        'rebuild-tree-not-native',
        'recovery-target-refused',
        'refill-playlist-outside-inbox',
        'refused-by-policy',
        'rehearsal-copy-incomplete',  # 2026-12-17, U1138
        'rehearsal-library-moved',  # 2026-12-23, U1209
        'rehearsal-required',  # 2026-12-09, U1092
        'rehearsal-verdict-refused',  # 2026-12-01, U964
        'rekordbox-absence-unconfirmed',  # 2026-11-05, U211.
        'rekordbox-running',
        'remote-not-configured',
        'removal-sequence-unreadable',
        'rename-incomplete',
        'report-as-of-invalid',
        'resort-plan-stale',  # 2026-11-05, U219
        'restore-discards-committed-work',
        'restore-flag-needs-pull',
        'restore-not-confirmed',
        'restore-prune-session-open',  # 2026-12-10, U1101
        'restore-reconciliation-outstanding',
        'restore-record-unusable',
        'restore-staging-occupied',
        'restore-step-failed',
        'restore-tags-unwritten',  # 2026-11-23, R-1924
        'restore-target-absent',
        'restore-target-invalid',
        'restore-target-is-live-root',
        'restore-transfer-failed',
        'review-already-resolved',
        'review-file-unusable',
        'review-item-unknown',
        'review-option-unknown',
        'review-queue-undeclared',
        'review-schema-mismatch',
        'review-selection-invalid',
        'root-folder-missing',  # 2026-11-01, U169
        'routing-destination-renamed',
        'routing-ledger-unusable',
        'routing-outstanding',
        'row-baseline-unreadable',  # 2026-12-01, U1026
        'run-not-continuable',  # 2026-10-31, U168
        'schedule-agent-unusable',  # 2026-11-21, U295
        'schedule-agent-unwritten',  # 2026-11-21, U295
        'schedule-crate-unresolved',  # 2026-11-21, U295
        'schedule-launchctl-failed',  # 2026-11-21, U295
        'schedule-platform-unsupported',  # 2026-11-21, U295
        'session-committed-unverified',
        'session-lock-held',
        'set-playlist-unnamed',
        'setbuild-anchor-ambiguous',
        'setbuild-anchor-not-indexed',
        'setbuild-anchor-outside-library',
        'setbuild-anchor-unknown',
        'setbuild-from-sets-flag-unused',  # 2026-12-09, U1087
        'setbuild-no-sets',  # 2026-12-09, U1087
        'setbuild-pairings-folder-ambiguous',  # 2026-12-09, U1087
        'setbuild-pairings-unusable',  # 2026-12-09, U1087
        'setbuild-playlist-refused',  # 2026-12-18, U1143
        'setbuild-playlists-flag-unused',  # 2026-12-18, U1143
        'setbuild-playlists-minutes-missing',  # 2026-12-18, U1143
        'setbuild-rows-file-exists',  # 2026-12-18, U1143
        'setbuild-saved-pages-unused',  # 2026-12-18, U1147
        'setbuild-sources-unread',  # 2026-12-09, U1087
        'setbuild-supplied-needs-unowned',
        'setbuild-unowned-key-missing',
        'smoke-test-failed',
        'snapshot-check-temp-full',  # 2026-11-13, R-1677: the check's throwaway copy with no room.
        'snapshot-identity-unrecorded',
        'snapshot-integrity-failed',
        'snapshot-library-mismatch',
        'snapshot-listing-failed',
        'snapshot-name-invalid',
        'snapshot-store-full',
        'soft-delete-marker-unreadable',
        'source-missing',
        'source-unsupported',
        'split-invalid',  # 2026-12-14, U1123.
        'staging-held',  # 2026-11-21, U293
        'status-owed-unreadable',  # 2026-12-22, U1188
        'swipe-batch-invalid',  # 2026-12-01, U985
        'swipe-cap-invalid',  # 2026-12-01, U1003
        'swipe-login-item-crate-unresolved',  # 2026-12-01, U1008
        'swipe-login-item-launchctl-failed',  # 2026-12-01, U1008
        'swipe-login-item-port-unfixed',  # 2026-12-01, U1008
        'swipe-login-item-unsupported',  # 2026-12-01, U1008
        'swipe-login-item-unwritten',  # 2026-12-01, U1008
        'swipe-person-invalid',  # 2026-12-07, U1066
        'swipe-phone-unknown',  # 2026-12-01, U993
        'swipe-plan-incomplete',  # 2026-12-01, U990
        'swipe-playlist-doubled',  # 2026-12-01, U1003
        'swipe-playlist-missing',  # 2026-12-01, U1003
        'swipe-playlist-unknown',  # 2026-12-01, U986
        'swipe-serve-unavailable',  # 2026-12-01, U993
        'swipe-store-unusable',  # 2026-12-01, U985
        'sync-artifacts-unusable',
        'sync-leftovers-unusable',  # 2026-12-09, U1088.
        'sync-mark-record-unusable',
        'sync-marks-blocked',
        'sync-only-refused',  # 2026-12-22, U1167
        # 2026-10-10, U130: the four sync pair causes joined.
        'sync-pair-account-lagging',  # 2026-11-06, U226.
        'sync-pair-account-settling',  # 2026-11-06, U231.
        'sync-pair-conflict',
        'sync-pair-out-of-scope',
        'sync-pair-steps-unwritten',  # 2026-11-05, U210.
        'sync-pair-store-unusable',
        'sync-pair-unknown',
        'sync-release-not-a-twin',  # 2026-11-05, U221.
        'sync-release-unnamed',  # 2026-11-05, U221.
        'sync-removed-withdrawn-record-unusable',  # 2026-12-11, R-2653.
        'sync-source-lookups-failed',
        'sync-unavailable-record-unusable',  # 2026-11-21, U320.
        'sync-watermark-unusable',
        # 2026-12-29, U1244: tag energy's refusals.
        'tag-energy-no-bands',
        'tag-energy-no-rows',
        'tag-energy-playlist-unknown',
        'tag-energy-unwritten',
        'tag-folder-unwritten',
        # 2026-12-17, U1125: tag peak's refusals.
        'tag-peak-no-band',
        'tag-peak-no-rows',
        'tag-peak-playlist-unknown',
        'tag-peak-unwritten',
        'tag-remap-unwritten',
        'tag-retag-folder-unknown',
        'tag-retag-unwritten',  # 2026-11-01, R-1103
        # 2026-11-23, U340: tag second's refusals.
        'tag-second-genre-undeclared',
        'tag-second-no-rows',
        'tag-second-playlist-unknown',
        'tag-second-rows-unreadable',
        'tag-second-unwritten',
        'tag-second-usage',
        'tag-set-scope-unknown',  # 2026-11-23, U339
        'tag-set-unwritten',  # 2026-11-23, U339
        'tag-suggest-unwritten',
        'target-lufs-out-of-range',
        'taxonomy-genre-unknown',  # 2026-11-02, U194
        'taxonomy-word-refused',
        'taxonomy-word-unwritten',
        'trash-unavailable',
        'tree-convergence-unusable',
        'tree-registry-unusable',
        'tree-unconverged',
        'unavailable-permanent',
        'unavailable-transient',
        'unland-row-refused',  # 2026-12-19, U1156
        'unland-rows-invalid',  # 2026-12-19, U1156
        'vocal-calibration-unreadable',
        'vocal-cut-out-of-range',
        'whitelist-violation',
        'write-lock-held',
        'yt-dlp-missing',
    ],
    # 2026-11-23, U329: config.Remedy is exit_codes.Remedy, its six tokens
    # declared there once.
    'core/config.py': [
        'library-volume-not-mounted',  # 2026-11-30, U982: no folder made where a drive mounts.
        'utf-8',
    ],
    'core/config_schema.py': ['utf-8'],  # 2026-11-22, U299
    'core/convergence.py': [
        'library-fingerprint-unreadable',
        'rows-moved-at-a-standstill',
        'sequence-went-backward',
        'tree-convergence-unusable',
        'tree-rebuild',
        'tree-unconverged',
        'utf-8',
    ],
    'core/discovery.py': ['folder-unreadable', 'internal-error', 'linked-folder-skipped'],
    'core/exit_codes.py': [
        'accept-rekordbox-version',  # 2026-11-30, U978
        'acknowledge-backup',
        'allow-keychain-access',  # 2026-12-01, U1013
        'answer-decision',
        'authenticate-provider',
        'change-policy-or-input',
        'choose-known-adapter',
        'complete-pending-action',
        'disable-cloud-sync',
        'fix-binary-override',
        'fix-command-line',
        'fix-config-values',
        'fork-library',  # 2026-11-30, U975
        'grant-path-access',
        'install-adapter',
        'install-binary',
        'install-binary-source-unknown',
        'install-keychain-backend',
        'install-module-extra',
        'mount-library-volume',
        'pause-and-check-account',
        'plan-again',  # 2026-12-23, U1209
        'prepare-library-in-rekordbox',
        'quit-rekordbox',
        'reauthenticate-provider',
        'rebuild-tree',
        'record-rekordbox-pin',
        'relax-lossless-policy',
        'release-stale-lock',
        'remount-writable',
        'repair-adapter-settings',
        'repair-backup-facts',
        'repair-config-file',
        'repair-credential-store',
        'replan-then-decide',
        'report-defect',
        'restore-from-snapshot',
        'resume-job',
        'retry-later',
        'retry-when-unlocked',
        'revalidate-pins',
        # 2026-10-12, U138: the remedy a too old backup refusal carries joined.
        'run-backup',
        'run-doctor',
        'run-setup',
        'set-credential',
        'switch-adapter',
        'unlock-path',
        'unsupported-platform',
        'upgrade-cratekit',
        'wait-for-holder',
    ],
    'core/keychain_mac.py': ['utf-8'],  # 2026-12-02, U1052's decode, pinned at U1050's merge
    # 2026-11-22, U301: the drive loop moved to core/jobs_drive.py.
    'core/library_identity.py': [  # 2026-11-30, U975
        'in-progress',
        'library-copied-without-fork',
        'library-fork-unfinished',
        'library-identity-record-unusable',
        'utf-8',
    ],
    'core/jobs.py': [
        'approved-not-run',  # 2026-12-27, U1213: a warning and an owed kind, no cause.
        'internal-error',
        'job-driver-held',
        'job-not-retryable',
        'job-schema-mismatch',
        'job-unknown',
        'no-evidence',
        'utf-8',
    ],
    'core/jobs_drive.py': ['internal-error', 'mixed-permanent-failures', 'unavailable-transient'],
    'core/naming.py': ['utf-8'],
    # 2026-11-11, U241: the name of the thread a stream worker watches its parent with.
    # 2026-11-21, U293: the night's ledger joined.
    'core/night_budget.py': ['utf-8'],
    'core/pass_timings.py': ['utf-8'],  # 2026-12-17, U1127: the pass's timing record joined.
    'core/pool.py': ['cratekit-pool-parent-watch'],
    'core/preflight.py': ['if-root-can-be-created', 'if-root-exists'],
    # 2026-11-05, U211: the scan's refusal for a process it could not read.
    'core/processes.py': ['rekordbox-absence-unconfirmed'],
    # 2026-11-02, U193: the call ceiling's stop joined.
    # 2026-11-21, U293: the night pass's line joined.
    'core/provider_gate.py': ['provider-budget', 'provider-call-ceiling', 'provider-cooldown', 'provider-gate-held', 'provider-night-budget', 'utf-8'],  # 2026-11-12, U278
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/rb_adds_only.py': ['adds-only-violated'],  # 2026-12-09, U1092
    'core/rb_copies.py': ['canary-read-failed'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/rb_nodes.py': ['mytag-category-template-missing', 'utf-8', 'whitelist-violation'],
    # 2026-11-24, U958: the closing up of a playlist a removal touched.
    'core/rb_positions.py': ['soft-delete-marker-unreadable', 'whitelist-violation'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/rb_removal.py': ['soft-delete-marker-unreadable', 'utf-8', 'whitelist-violation'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/rb_tables.py': ['row-defaults', 'row-file-id', 'row-probe', 'track-color'],
    # 2026-11-30, U978: the probe of a rekordbox update and the accept verb's refusal.
    'core/rb_versions.py': ['app-version-probe-refused', 'app-version-unlocated', 'utf-8'],
    # 2026-11-12, U267: the shared read's refusal of a use it was not made for.
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/rb_writer.py': [
        'app-version-pin-drift',
        'app-version-pin-unrecorded',
        'canary-read-failed',
        'cloud-sync-active',
        'cloud-sync-unreadable',
        'database-open-failed',
        'db-schema-pin-drift',
        'internal-error',
        'library-database-missing',
        'library-database-not-rekordbox',
        'library-directory-missing',
        'mytag-category-template-missing',
        'pyrekordbox-pin-drift',
        'rekordbox-running',
        'soft-delete-marker-unreadable',
        'whitelist-violation',
        'write-lock-held',
    ],
    'core/reconcile.py': [
        'in-flight-restore',
        'restore-reconciliation-outstanding',
        'restore-record-unusable',
        'unconverged-tree',
        'utf-8',
    ],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/restore.py': [
        'bare-metal-recovery',
        'capture-restore',
        'clear-companion',
        'internal-error',
        'library-session',
        'mark-trees-unconverged',
        'record-reconciliation',
        'rekordbox-running',
        'release-restore-latch',
        'remove-absent',
        'replace-directory',
        'replace-file',
        'resolve-session',
        'restore-discards-committed-work',
        'restore-step-failed',
        'snapshot-integrity-failed',
    ],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/restore_perform.py': [
        'internal-error',
        'restore-predates-cutover',
        'restore-staging-occupied',
        'restore-step-failed',
    ],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/restore_recovery.py': ['recovery-target-refused'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/restore_retention.py': ['internal-error'],
    # 2026-11-23, R-1924: a restore refusing a record it cannot put the files back from.
    'core/restore_tags.py': ['restore-record-unusable'],
    # 2026-11-22, U301: the exchange and the grouping moved to modules of their own.
    'core/review.py': [
        'awaiting-human-action',
        'fallback-source',
        'label-release',
        'path-repair',
        'review-already-resolved',
        'review-file-unusable',
        'review-item-unknown',
        'review-option-unknown',
        'review-queue-undeclared',
        'review-schema-mismatch',
        'review-selection-invalid',
        'utf-8',
        'version-match',
    ],
    'core/review_exchange.py': [
        'item-unusable',
        'local-verdict-stands',
        'review-file-unusable',
        'verdict-not-applied',
        'verdict-unreadable',
    ],
    'core/review_groups.py': ['label-release', 'review-selection-invalid'],
    # 2026-12-03, U974: the model's detector value joined.
    # 2026-12-22, U1169: why the genre tree leaves a track alone joined.
    'core/routing.py': ['not-judged', 'panns-cnn14', 'punctuation-genre', 'tools-folder'],
    'core/secrets.py': [
        'bandcamp-session',  # 2026-10-28, U176
        'catalogue-app-id',  # 2026-11-05, U205; 2026-12-03, U1071, a retired name now
        'catalogue-app-key',  # 2026-11-05, U205; 2026-12-03, U1071, a retired name now
        'credential-index-unreadable',
        'cyanite-key',  # 2026-12-03, U1070, kept only as a retired name read by nothing
        'discogs-token',  # 2026-11-12, U244
        'identify-key',
        'identify-signing-key',
        'install-keychain-backend',
        'keychain-access-not-kept',  # 2026-12-02, U1054
        'keychain-approval-needed',  # 2026-12-01, U1013
        'needs-approval',  # 2026-12-01, U1013
        'provider-session',
        'repair-credential-store',
        'set-credential',
        'utf-8',
    ],
    # 2026-10-12, U138: the session's age rule refusal and its rule name joined.
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session.py': [
        'awaiting-import',
        'committed-unverified',
        'internal-error',
        'session-committed-unverified',
        'utf-8',
    ],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session_ack.py': [
        'backup-acknowledgment-backup-too-old',
        'backup-acknowledgment-missing',
        'backup-acknowledgment-no-terminal',
        'backup-facts-unreadable',
        'internal-error',
        'library-volume-mismatch',  # 2026-11-30, R-2096: the mint refuses off another volume.
        'library-volume-unmounted',  # 2026-11-30, R-2096: the mint refuses off an absent volume.
        'session-ages',
        'utf-8',
    ],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session_analysis.py': ['anlz-modified'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session_holders.py': ['internal-error', 'session-lock-held'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session_volumes.py': [
        'library-volume-mismatch',
        'library-volume-unmounted',
        'mapped-volume-mismatch',
        'mapped-volume-unmounted',
    ],
    # 2026-11-13, R-1677: the check's throwaway copy with no room joined.
    'core/snapshot.py': [
        'internal-error',
        'library-database-missing',
        'snapshot-check-temp-full',
        'snapshot-integrity-failed',
        'snapshot-store-full',
        'utf-8',
    ],
    # 2026-11-21, U293: the staging lock joined.
    'core/staging_lock.py': ['staging-held'],
    'core/tags.py': ['utf-8'],
    # 2026-11-22, U299: the state inventory, moved from core/config.py.
    'core/state_files.py': [
        'downloaded-file',
        'left-behind',  # 2026-11-30, U975
        'never-restored',
        'remote-playlist-prefix',
        'runs-held',  # 2026-11-05, U209: the held plans' state directory.
        'starts-empty',  # 2026-11-30, U975
        'survives-rollback',
        'trashed-file',
        'written-file-tag',
    ],
    'core/taxonomy.py': ['utf-8'],
    # Re-pinned on the merge of main at e686759 (U125) into fable/300, 2026-10-10:
    # a new module, the taxonomy upgrade planner (U132), holding two causes
    # already declared. Measured on the merged tree.
    'core/taxonomy_upgrade.py': ['config-unusable', 'internal-error'],
    # 2026-11-02, U194: a new module, the off taxonomy word's planner. Its
    # kinds of refusal, read by the verb and carried in a refusal's detail.
    # 2026-11-02, R-1184: 'own-name' joined, a genre folder's own name in
    # another case.
    'core/taxonomy_word.py': [
        'already-filed',
        'bare-folder',
        'no-such-genre',
        'no-word',
        'not-editable',
        'own-name',
        'too-coarse',
        'would-not-load',
    ],
    'core/tombstone.py': ['removed-file', 'review-selection-invalid', 'version-uncredited'],
    'core/tree_registry.py': [
        'catalogue-crawl',
        'cutover-already-recorded',
        'cutover-export-missing',
        'cutover-native-write-taken',
        'cutover-open-run',
        'cutover-snapshot-missing',
        'cutover-xml-pending',
        'fresh-export',
        'internal-error',
        'no-open-run',
        'no-pending-intake-xml',
        'tree-registry-unusable',
        'tree-unconverged',
        'utf-8',
        'verified-snapshot',
    ],
}

NAMED_WITHOUT_OWN = {
    'core/backup_lock.py': ['database-backup-running'],  # 2026-12-29, U1237
    'core/rb_adds_only.py': ['adds-only-violated'],  # 2026-12-09, U1092
    # 2026-11-05, U211: the scan's refusal for a process it could not read.
    'core/processes.py': ['rekordbox-absence-unconfirmed'],
    'core/backup_facts.py': ['grant-path-access', 'repair-backup-facts', 'upgrade-cratekit'],
    'core/binaries.py': [
        'fix-binary-override',
        'install-binary',
        'install-binary-source-unknown',
        'unsupported-platform',
    ],
    # 2026-11-23, U329: core/config.py left, config.Remedy is exit_codes.Remedy.
    # 2026-11-30, U982: core/config.py joined, naming the drive that is away.
    'core/config.py': ['library-volume-not-mounted'],
    'core/jobs.py': ['cancelled'],
    # 2026-11-02, U193: the call ceiling's stop joined.
    # 2026-11-21, U293: the night pass's line joined.
    'core/provider_gate.py': ['provider-budget', 'provider-call-ceiling', 'provider-cooldown', 'provider-gate-held', 'provider-night-budget'],  # 2026-11-12, U278
    # 2026-11-21, U293: the staging lock joined.
    'core/staging_lock.py': ['staging-held'],
    'core/session.py': ['awaiting-import'],
    # 2026-12-01, U1013: the keychain read that would prompt with nobody here.
    'core/secrets.py': ['keychain-approval-needed'],
    # 2026-11-30, U978: the probe's refusal, named once as a constant.
    'core/rb_versions.py': ['app-version-probe-refused'],
}

NAMED_WITH_OWN = {
    'core/backup_lock.py': ['database-backup-running'],  # 2026-12-29, U1237
    'core/rb_adds_only.py': ['adds-only-violated'],  # 2026-12-09, U1092
    # 2026-11-05, U211: the scan's refusal for a process it could not read.
    'core/processes.py': ['rekordbox-absence-unconfirmed'],
    # 2026-11-30, U978: the probe's refusal, named once as a constant.
    'core/rb_versions.py': ['app-version-probe-refused'],
    'core/backup_facts.py': [
        'grant-path-access',
        'never-recorded',
        'recorded-in-the-future',
        'repair-backup-facts',
        'upgrade-cratekit',
    ],
    'core/binaries.py': [
        'fix-binary-override',
        'from-source',
        'install-binary',
        'install-binary-source-unknown',
        'unsupported-platform',
    ],
    # 2026-11-23, U329: core/config.py left, config.Remedy is exit_codes.Remedy.
    # 2026-11-30, U982: core/config.py joined, naming the drive that is away.
    'core/config.py': ['library-volume-not-mounted'],
    'core/convergence.py': ['rows-moved-at-a-standstill', 'sequence-went-backward'],
    'core/exit_codes.py': [
        'acknowledge-backup',
        'answer-decision',
        'authenticate-provider',
        'change-policy-or-input',
        'complete-pending-action',
        'disable-cloud-sync',
        'fix-command-line',
        'install-module-extra',
        'mount-library-volume',
        'prepare-library-in-rekordbox',
        'quit-rekordbox',
        'rebuild-tree',
        'replan-then-decide',
        'report-defect',
        'restore-from-snapshot',
        'resume-job',
        'retry-later',
        'revalidate-pins',
        'run-doctor',
        'wait-for-holder',
    ],
    'core/jobs.py': ['cancelled'],
    'core/library_identity.py': ['in-progress'],  # 2026-11-30, U975
    'core/preflight.py': ['if-root-can-be-created', 'if-root-exists'],
    # 2026-11-02, U193: the call ceiling's stop joined.
    # 2026-11-21, U293: the night pass's line joined.
    'core/provider_gate.py': ['provider-budget', 'provider-call-ceiling', 'provider-cooldown', 'provider-gate-held', 'provider-night-budget'],  # 2026-11-12, U278
    'core/reconcile.py': ['in-flight-restore', 'unconverged-tree'],
    'core/restore.py': [
        'bare-metal-recovery',
        'clear-companion',
        'library-session',
        'mark-trees-unconverged',
        'record-reconciliation',
        'release-restore-latch',
        'remove-absent',
        'replace-directory',
        'replace-file',
        'resolve-session',
    ],
    # 2026-11-22, U301: core/review.py's entry left with the surfaces table.
    # 2026-12-22, U1169: why the genre tree leaves a track alone joined.
    'core/routing.py': ['not-judged', 'punctuation-genre', 'tools-folder'],
    'core/secrets.py': [
        'install-keychain-backend',
        'keychain-approval-needed',  # 2026-12-01, U1013
        'needs-approval',  # 2026-12-01, U1013
        'repair-credential-store',
        'set-credential',
    ],
    'core/state_files.py': [  # 2026-11-22, U299
        'downloaded-file',
        'left-behind',  # 2026-11-30, U975
        'never-restored',
        'remote-playlist-prefix',
        'starts-empty',  # 2026-11-30, U975
        'survives-rollback',
        'trashed-file',
        'written-file-tag',
    ],
    # 2026-11-21, U293: the staging lock joined.
    'core/staging_lock.py': ['staging-held'],
    'core/session.py': ['awaiting-import', 'committed-unverified'],
}

NAMED_WITH_INTEGER = frozenset({
    # 2026-11-22, U299: core/config.py holds no exit code range integer since the split.
    'core/convergence.py',
    'core/exit_codes.py',
    'core/preflight.py',
    'core/reconcile.py',
})

LITERAL_HOLDERS = {
    'core/active_taxonomy.py': ['config-unusable', 'library-volume-unmounted'],
    'core/backup_facts.py': ['grant-path-access', 'repair-backup-facts', 'upgrade-cratekit'],
    'core/backup_lock.py': ['database-backup-running'],  # 2026-12-29, U1237
    'core/binaries.py': [
        'fix-binary-override',
        'install-binary',
        'install-binary-source-unknown',
        'unsupported-platform',
        'yt-dlp-missing',  # 2026-11-23, U331: the refusal joined from core/binary_refusal.py.
    ],
    # 2026-11-23, U329: core/config.py left, config.Remedy is exit_codes.Remedy.
    # 2026-11-30, U982: core/config.py joined, naming the drive that is away.
    'core/config.py': ['library-volume-not-mounted'],
    'core/convergence.py': ['library-fingerprint-unreadable', 'tree-convergence-unusable', 'tree-unconverged'],
    'core/discovery.py': ['internal-error'],
    'core/exit_codes.py': [
        'fix-binary-override',
        'grant-path-access',
        'install-binary',
        'install-binary-source-unknown',
        'repair-backup-facts',
        'unsupported-platform',
        'upgrade-cratekit',
    ],
    # 2026-11-22, U301: the drive loop moved to core/jobs_drive.py.
    'core/jobs.py': [
        'cancelled',
        'internal-error',
        'job-driver-held',
        'job-not-retryable',
        'job-schema-mismatch',
        'job-unknown',
        'no-evidence',
    ],
    'core/jobs_drive.py': ['internal-error', 'mixed-permanent-failures', 'unavailable-transient'],
    # 2026-11-05, U211: the scan's refusal for a process it could not read.
    'core/library_identity.py': ['library-copied-without-fork', 'library-fork-unfinished', 'library-identity-record-unusable'],  # 2026-11-30, U975
    'core/processes.py': ['rekordbox-absence-unconfirmed'],
    # 2026-11-02, U193: the call ceiling's stop joined.
    # 2026-11-21, U293: the night pass's line joined.
    'core/provider_gate.py': ['provider-budget', 'provider-call-ceiling', 'provider-cooldown', 'provider-gate-held', 'provider-night-budget'],  # 2026-11-12, U278
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/rb_adds_only.py': ['adds-only-violated'],  # 2026-12-09, U1092
    'core/rb_copies.py': ['canary-read-failed'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/rb_nodes.py': ['mytag-category-template-missing', 'whitelist-violation'],
    # 2026-11-24, U958: the closing up of a playlist a removal touched.
    'core/rb_positions.py': ['soft-delete-marker-unreadable', 'whitelist-violation'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/rb_removal.py': ['soft-delete-marker-unreadable', 'whitelist-violation'],
    # 2026-11-12, U267: the shared read's refusal of a use it was not made for.
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    # 2026-11-30, U978: the probe of a rekordbox update and the accept verb's refusal.
    'core/rb_versions.py': ['app-version-probe-refused', 'app-version-unlocated'],
    'core/rb_writer.py': [
        'app-version-pin-drift',
        'app-version-pin-unrecorded',
        'canary-read-failed',
        'cloud-sync-active',
        'cloud-sync-unreadable',
        'database-open-failed',
        'db-schema-pin-drift',
        'internal-error',
        'library-database-missing',
        'library-database-not-rekordbox',
        'library-directory-missing',
        'mytag-category-template-missing',
        'pyrekordbox-pin-drift',
        'rekordbox-running',
        'soft-delete-marker-unreadable',
        'whitelist-violation',
        'write-lock-held',
    ],
    'core/reconcile.py': ['restore-reconciliation-outstanding', 'restore-record-unusable'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/restore.py': [
        'internal-error',
        'rekordbox-running',
        'restore-discards-committed-work',
        'restore-step-failed',
        'snapshot-integrity-failed',
    ],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/restore_perform.py': [
        'internal-error',
        'restore-staging-occupied',
        'restore-step-failed',
    ],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/restore_recovery.py': ['recovery-target-refused'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/restore_retention.py': ['internal-error'],
    # 2026-11-23, R-1924: the files' half of a restore, refusing a record it cannot read.
    'core/restore_tags.py': ['restore-record-unusable'],
    'core/review.py': [
        'awaiting-human-action',
        'review-already-resolved',
        'review-file-unusable',
        'review-item-unknown',
        'review-option-unknown',
        'review-queue-undeclared',
        'review-schema-mismatch',
        'review-selection-invalid',
    ],
    # 2026-11-22, U301: the exchange and the grouping moved to modules of their own.
    'core/review_exchange.py': ['review-file-unusable'],
    'core/review_groups.py': ['review-selection-invalid'],
    'core/secrets.py': ['credential-index-unreadable', 'keychain-approval-needed'],  # 2026-12-01, U1013
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session.py': ['awaiting-import', 'internal-error', 'session-committed-unverified'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session_ack.py': [
        'backup-acknowledgment-backup-too-old',
        'backup-acknowledgment-missing',
        'backup-acknowledgment-no-terminal',
        'backup-facts-unreadable',
        'internal-error',
        'library-volume-mismatch',  # 2026-11-30, R-2096: the mint refuses off another volume.
        'library-volume-unmounted',  # 2026-11-30, R-2096: the mint refuses off an absent volume.
    ],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session_analysis.py': ['anlz-modified'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session_holders.py': ['internal-error', 'session-lock-held'],
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session_volumes.py': [
        'library-volume-mismatch',
        'library-volume-unmounted',
        'mapped-volume-mismatch',
        'mapped-volume-unmounted',
    ],
    # 2026-11-13, R-1677: the check's throwaway copy with no room joined.
    'core/snapshot.py': [
        'internal-error',
        'library-database-missing',
        'snapshot-check-temp-full',
        'snapshot-integrity-failed',
        'snapshot-store-full',
    ],
    # Re-pinned on the merge of main at e686759 (U125) into fable/300, 2026-10-10:
    # a new module, the taxonomy upgrade planner (U132). Measured on the merged tree.
    # 2026-11-21, U293: the staging lock joined.
    'core/staging_lock.py': ['staging-held'],
    'core/taxonomy_upgrade.py': ['config-unusable', 'internal-error'],
    'core/tombstone.py': ['review-selection-invalid'],
    'core/tree_registry.py': [
        'cutover-already-recorded',
        'cutover-export-missing',
        'cutover-native-write-taken',
        'cutover-open-run',
        'cutover-snapshot-missing',
        'cutover-xml-pending',
        'internal-error',
        'tree-registry-unusable',
        'tree-unconverged',
    ],
}

LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    # 2026-11-22, U299: core/config.py holds no exit code range integer since the split.
    'core/convergence.py',
    'core/exit_codes.py',
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/rb_nodes.py',
    # 2026-11-24, U958: the closing up of a playlist a removal touched.
    'core/rb_positions.py',
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/rb_removal.py',
    'core/reconcile.py',
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/restore_recovery.py',
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/restore_retention.py',
    'core/review.py',
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session_ack.py',
    # 2026-11-22, U300: the split of rb_writer, session and restore moved it.
    'core/session_holders.py',
    'core/snapshot.py',
})
