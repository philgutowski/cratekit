"""Reserved cause pins for ``cli``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    # 2026-12-29, U1234.
    'cli/record_cleanup.py': ['job-driver-held', 'latin-1', 'path-permission-denied', 'utf-8'],
    # 2026-12-23, U1184: the line a playlist queued by hand carries, a warning code.
    'cli/verbs/intake_playlist.py': ['intake-playlist-by-hand'],
    # 2026-12-22, U1203.
    'cli/verbs/tag_measure.py': ['library-volume-unmounted', 'source-missing', 'utf-8'],
    'cli/restore_prune.py': ['internal-error', 'restore-prune-session-open'],  # 2026-12-10, U1101
    # 2026-11-30, U976. 2026-11-30, R-2140: the rebind names open account work.
    'cli/verbs/account.py': [
        'internal-error', 'provider-account-mismatch', 'provider-account-rebind-held',
        'provider-account-rebind-no-terminal',
    ],
    'cli/__init__.py': [
        # 2026-11-06, R-1334: 'decision-required' left, the screen test moved to render.
        'decision-unknown-gate',
        'internal-error',
        # 2026-11-05, U206: the warning a run that looked an ISRC up carries.
        'isrc-lookups',
        'module-extras-missing',
        # 2026-12-17, U1130: the warning a run carries when the provider client logged an error.
        'provider-client-log',
        'provider-spend',
        # 2026-12-29, U1226: the warning a failed run whose record could not be written is named under.
        'run-unrecorded',
    ],
    # 2026-12-29, U1225: the refusal of a tree the registry does not hold.
    'cli/converge.py': ['converge-tree-unknown', 'not-compared'],
    # 2026-12-29, U1226: the dispatcher's own conversion of an exception moved here.
    'cli/faults.py': ['config-unusable', 'internal-error', 'utf-8'],
    'cli/cutover.py': [
        'cutover-already-recorded',
        'cutover-root-unresolved',
        'cutover-tree-undeclared',
        'internal-error',
        'revert-nothing-recorded',
    ],
    # 2026-11-22, U303: doctor's checks moved into their family modules, each
    # literal with the check that reads it (U125, U132, U159, U185 joined them).
    # Measured on the merged tree; do not bring back a package-wide total tuple.
    'cli/doctor.py': ['doctor-check-failed', 'utf-8'],
    'cli/doctor_backup.py': ['rekordbox-backups'],
    'cli/doctor_library.py': ['internal-error', 'utf-8'],
    'cli/doctor_model.py': ['ls-remote'],
    'cli/doctor_state.py': [
        'commit-msg',
        'hook-impl',
        'merge-commit',
        'post-checkout',
        'post-commit',
        'post-merge',
        'post-rewrite',
        'pre-commit',
        'pre-merge-commit',
        'pre-push',
        'pre-rebase',
        'prepare-commit-msg',
    ],
    'cli/exit_codes.py': [
        'archive-holds-a-different-recording',
        'archive-verify-failed',
        'backup-database-changed',  # 2026-12-29, U1237
        'backup-destination-foreign',  # 2026-11-30, U977.
        'backup-destination-unreadable',  # 2026-11-30, U977.
        'database-absent',
        'destination-not-configured',
        'destination-too-small',  # 2026-12-14, U1122.
        'encoder-failed',
        'encoder-missing',
        'fix-binary-override',
        'grant-path-access',
        'install-binary',
        'install-binary-source-unknown',
        'library-root-absent',
        'library-root-foreign',  # 2026-11-21, #893
        'library-root-unproven',  # 2026-11-21, #893
        'no-snapshot-available',
        'output-exists',
        'rclone-missing',
        'rekordbox-absence-unconfirmed',  # 2026-11-05, U211.
        'rekordbox-running',
        'remote-not-configured',
        'repair-backup-facts',
        'restore-not-confirmed',
        'restore-target-absent',
        'restore-transfer-failed',
        'snapshot-identity-unrecorded',
        'snapshot-library-mismatch',
        'snapshot-listing-failed',
        'snapshot-name-invalid',
        'source-missing',
        'source-unsupported',
        'split-invalid',  # 2026-12-14, U1123.
        'unsupported-platform',
        'upgrade-cratekit',
    ],
    'cli/export_collection.py': [
        'export-location-not-a-file',
        'export-location-unmapped',
        'export-member-not-in-collection',
        'export-node-kind-unreadable',
        'export-node-unreachable',
        'export-rating-unreadable',
        'export-smart-playlist-omitted',
        'export-text-normalised',
        'library-export-unusable',
        'output-exists',
        'path-permission-denied',
    ],
    'cli/fork.py': [  # 2026-11-30, U975
        # 2026-11-30, U981: the drive name refusals, a detail under fork-refused.
        'drive-name-already-chosen',
        'drive-name-conflict',
        'drive-name-invalid',
        'drive-name-not-taken',
        'drive-name-unanswered',
        'drive-name-unreadable',
        'drive-not-found-after-rename',
        'drive-rename-failed',
        'drive-rename-refused',
        'drive-rename-unsupported',
        'drive-renamed-since',
        'fork-check',
        'fork-copy',
        'fork-refused',
        'rclone-missing',
        'rekordbox-running',
        'utf-16-le',
        'utf-8',
    ],
    'cli/gates.py': [
        'blocked-by-pending-action',
        'decision-digest-mismatch',  # 2026-11-25, U962: a digest the run does not offer now.
        'decision-digest-required',  # 2026-11-25, U962: an app answer that names no digest.
        'decision-required',
        'decision-stale',
        'decision-unknown-gate',
        'gate-not-reached',  # 2026-11-06, R-1349: a decide on a gate its run has not reached.
        'gate-sibling-run',  # 2026-11-01, U186: the sibling run warning joined.
        'internal-error',
        'unknown-option',  # 2026-11-25, U961: a kept screen's kind, never a cause's reason.
    ],
    'cli/handlers.py': ['config-drift', 'internal-error'],
    'cli/jobs.py': ['internal-error', 'job-unknown'],
    # 2026-11-10, U239: the landing a go's own run could not record.
    'cli/label_sync.py': [
        'intake-list-unusable',  # 2026-11-11, R-1499: a folder its tail cannot list.
        'label-sync-landing-unrecorded',
    ],
    # 2026-12-17, U1135: the set landing's two warnings, its blank or unfinished
    # job, its words and the state of a set the run did not start.
    'cli/land_set.py': [
        'intake-land-set-download-refused', 'intake-land-set-stopped', 'intake-list-unusable',
        'land-set', 'not-started',
    ],
    # 2026-11-21, U298: the one config load and the gate lookup's refusal joined, home to every verb's.
    'cli/output.py': ['awaiting-human-action', 'config-unusable', 'internal-error'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'cli/rebuild.py': [
        'internal-error',
        'job-unknown',
        'no-derivable-tree',  # 2026-11-05, U219
        'no-native-tree',
        'rebuild-actor-required',
        'rebuild-artifacts',  # 2026-11-24, R-2020
        'rebuild-staging',  # 2026-11-24, R-2020
        'rebuild-tree-not-native',
        'tree-not-derived',  # 2026-11-05, U219
    ],
    # 2026-11-23, U328: the verb table split into five parts, and each source script
    # literal went with its row; 'dj-inbox-rotation' and 'dj-sync' are named by two rows each.
    'cli/registry_later.py': ['dj-inbox-rotation', 'dj-sync'],
    'cli/registry_modules.py': ['dj-set-builder'],
    'cli/registry_pipeline.py': [
        'dj-analyze-validate',
        'dj-audit-genres',
        'dj-energy-calibrate',
        'dj-inbox-rotation',
        'dj-pad-camelot',
        'dj-pipeline',
        'dj-resort-energy',
        'dj-resort-genre',
        'dj-scan-playlists',
        'dj-setid',
        'dj-sort-inbox',
        'dj-sort-unplaced',
        'dj-tag-folder',
        'dj-vocal-calibrate',
        'dj-vocal-mytags',
        'dj-vocal-restamp',
        'dj-vox-backfill',
    ],
    'cli/registry_state.py': ['dj-path-repair', 'dj-tidal-login'],
    'cli/registry_sync.py': ['dj-favorites', 'dj-label', 'dj-label-batch', 'dj-label-library', 'dj-sync'],
    'cli/render.py': [
        # 2026-11-06, R-1334: a gate's screen, an open gate's or a stale answer's.
        'decision-required',
        'decision-stale',
        'not-imported',
        'not-judged',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'cli/reports.py': ['report-as-of-invalid'],
    'cli/review.py': [
        'review-file-unusable',
        'review-selection-invalid',
        'review-verdict-conflict',
        'utf-8',
    ],
    # 2026-11-21, U295: the night pass's schedule joined.
    'cli/schedule.py': [
        'refused-by-policy',  # 2026-11-21, U295 review round one: root is refused.
        'schedule-agent-unusable',
        'schedule-agent-unwritten',
        'schedule-crate-unresolved',
        'schedule-launchctl-failed',
        'schedule-platform-unsupported',
    ],
    # 2026-12-01, U1008: the swipe service's login item joined.
    'cli/swipe_login.py': [
        'refused-by-policy',
        'swipe-login-item-crate-unresolved',
        'swipe-login-item-launchctl-failed',
        'swipe-login-item-port-unfixed',
        'swipe-login-item-unsupported',
        'swipe-login-item-unwritten',
        'trash-unreachable',  # 2026-12-01, U1036: the wait reason --installed reads.
    ],
    'cli/setup.py': [
        'config-unusable',
        'library-database-not-rekordbox',
        'library-root-unreachable',
        'library-volume-unmounted',
        'utf-8',
    ],
    # 2026-10-28, U152: the sync pass driver joined, with two new literals, its
    # download refusal and left open intake warning codes. 2026-11-01, U190: the
    # tail and the landing moved to ``cli/tail.py``, and their five with them.
    'cli/sync_land.py': [
        'intake-list-unusable',  # 2026-11-11, R-1499: a staging folder it cannot list.
        'job-driver-held',
        'job-unknown',  # 2026-11-01, U183: a --pass-run that names no pass.
        'left-in-place',  # 2026-12-22, U1198: the row of files held for one name and not settled.
        'one-recording',  # 2026-12-22, U1198: the row of a second copy set aside.
        'outbound-export-required',
        'refused-by-policy',  # 2026-11-11, R-1499: a pass beside another download.
        'sync-land-download-refused',
        'sync-land-intake-left-open',
        'sync-land-leftovers',  # 2026-12-09, U1088: the tracks a pass left behind.
        'sync-land-tail-unrecorded',  # 2026-11-11, R-1499: a tail record not kept.
        # 2026-12-03, U974: the vocal gate's three left with the gate.
    ],
    # 2026-11-25, U960: crate status's glance, whose attention word is no cause.
    'cli/status_glance.py': ['backup-due', 'swipes-waiting'],
    # 2026-12-22, U1188: crate status --owed's reason and its kinds, no cause.
    'cli/status.py': ['status-owed-unreadable'],
    'cli/status_owed.py': ['held-back', 'label-held', 'pairs-waiting', 'resort-due', 'review-open'],
    # 2026-11-01, U179: the Bandcamp source of the same driver, its fetch verb's
    # words and the closing report's three warnings.
    'cli/sync_bandcamp.py': [
        'bandcamp-fetch',
        'sync-bandcamp-fetch-refused',
        'sync-bandcamp-no-genre',
        'sync-bandcamp-tags-unread',
    ],
    # 2026-12-17, U1140: the night's record and retry read and written in one home.
    'cli/night_retry.py': ['library-volume-not-mounted', 'utf-8'],  # 2026-12-22, U1199: a drive away retries.
    # 2026-12-19, U1159: the pass's account mirror not planned beside a run of it waiting.
    # 2026-12-19, R-2817: a mirror its last plan's stop at its own ceiling holds back.
    'cli/sync_owned_step.py': ['inbox-unread', 'mirror-night-too-small', 'mirror-run-waiting', 'mirror-stopped-at-ceiling', 'sync-twins-folder-absent', 'sync-twins-left', 'sync-twins-not-moved'],  # 2026-12-22, U1172: the twin verb's left warning, read to say why no twin was made; U1204: its two about a move.
    'cli/sync_mirror_stop.py': ['utf-8'],  # 2026-12-19, R-2817: the stop record's encoding.
    # 2026-12-09, U1089: the pass's pair step, its states and the pair downloads' source.
    'cli/sync_pair_step.py': ['answered-in-part', 'not-planned', 'playlist-pair'],
    # 2026-11-01, U190: the tail and the landing, lifted out of the sync pass
    # driver so ``label sync --go`` runs the same chain.
    # 2026-11-21, U293: the night pass joined.
    'cli/sync_night.py': [
        'intake-list-unusable',
        'internal-error',
        'job-driver-held',
        'library-root-unreachable',  # 2026-11-30, U982: a mount slot it could not read.
        'library-volume-mismatch',  # 2026-12-22, U1199: another drive in the library's place.
        'nothing-new',
        'refused-by-policy',
        'sync-night-status-unwritten',
        'waiting-at-acknowledgment',
        'waiting-at-gate',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-12-10, U1103: the tag write report refuses a since date as the aging report does.
    'cli/tag_writes.py': ['report-as-of-invalid'],
    'cli/tail.py': [
        'backup-acknowledgment-missing',
        'decision-required',
        'internal-error',
        'pass-timings-unrecorded',  # 2026-12-17, U1127: a pass whose timing record was not kept.
        # 2026-11-05, U212: the name step's refusal it reads for a second copy.
        'rename-incomplete',
        # 2026-11-23, U344: the restamp's no op when the run scored every staged file.
        'scored-by-run',
        'source-missing',
    ],
    # 2026-12-22, U1194: route inbox's and route pending's shells, moved up the same way.
    'cli/verbs/route_inbox.py': [
        'decision-stale', 'inbox-empty', 'inbox-rehearsed', 'no-native-tree', 'nothing-to-file',
    ],
    'cli/verbs/route_pending.py': ['no-native-tree', 'nothing-to-place', 'pending-rehearsed'],
    # 2026-12-22, U1180: the three repair shells, moved above the write layer to rehearse.
    'cli/verbs/repair_link.py': [
        'rows-link-nothing-to-write',
        'rows-link-rehearsed',
        'rows-link-written',
    ],
    'cli/verbs/repair_numbers.py': [
        'numbers-held',
        'numbers-nothing-to-write',
        'numbers-rehearsed',
        'numbers-written',
    ],
    'cli/verbs/repair_rows.py': [
        'rows-defaults-nothing-to-write',
        'rows-defaults-rehearsed',
        'rows-defaults-written',
        'rows-file-id-undecidable',
        'rows-file-id-unrenumbered',
    ],
    # 2026-12-17, U1138: route resort's shell, moved above the write layer to rehearse.
    'cli/verbs/route_resort.py': [
        'no-derivable-tree',
        'no-native-tree',
        'nothing-to-add',
        'resort-rehearsed',
    ],
    # 2026-12-12, U1117: adopt backfill's verb.
    'cli/verbs/adopt_backfill.py': [
        'adopt-backfill-left',
        'adopt-backfill-nothing',
        'adopt-backfill-recorded',
        'adopt-backfill-records-unread',
        'adopt-backfill-rehearsed',
        'adopt-backfill-tree-unread',
        'internal-error',
    ],
    'cli/verbs/login.py': ['credential-missing', 'utf-8'],
    # 2026-10-31, U168: run decide --continue names the answer it continued on.
    'cli/verbs/runs.py': ['decision-recorded', 'decision-unknown-gate', 'run-not-continuable'],
    # Re-pinned on the merge of main at e686759 (U125) into fable/300, 2026-10-10:
    # a new module, crate taxonomy upgrade (U132). Its three WARNING codes are
    # the literals new to the package; the rest were already declared.
    # Measured on the merged tree; do not bring back a package-wide total tuple.
    # 2026-10-12, U133: the keyword rule warning joined.
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'cli/verbs/taxonomy.py': [
        'internal-error',
        'taxonomy-nothing-to-upgrade',
        'taxonomy-upgrade-held',
        'taxonomy-upgrade-keyword-rule',
        'taxonomy-upgraded',
        'utf-8',
    ],
    # 2026-11-21, U294: a new module, crate tag campaign. Its notes, the
    # states of its steps, and its three causes.
    'cli/verbs/tag_campaign.py': [
        'campaign-landed',
        'campaign-moved-since-plan',
        'campaign-nothing-to-write',
        'campaign-rehearsed',  # 2026-12-22, U1195
        'campaign-remainder',
        'campaign-resort-next',
        'campaign-rows-left',
        'campaign-rows-not-rehearsed',  # 2026-12-22, U1195
        'campaign-words-left',
        'config-unusable',
        'decision-stale',  # 2026-12-22, U1195
        'file-carries-another-spelling',
        'internal-error',
        'not-run',
        'nothing-to-write',
        'review-selection-invalid',
        'tag-campaign',
    ],
    # 2026-11-02, U194: a new module, crate taxonomy alias and crate taxonomy
    # folder. Its notes, its three causes and the kind of a left file.
    'cli/verbs/taxonomy_word.py': [
        'config-unusable',
        'several-genres',
        'source-missing',
        'taxonomy-alias-file-not-read',
        'taxonomy-alias-left-alone',
        'taxonomy-alias-nothing-to-do',
        'taxonomy-alias-retagged',
        'taxonomy-alias-saved',
        'taxonomy-folder-already-declared',
        'taxonomy-folder-made',
        'taxonomy-genre-unknown',
        'taxonomy-word-refused',
        'taxonomy-word-unwritten',
    ],
}

NAMED_WITHOUT_OWN = {
    # 2026-11-30, R-2140: a rebind retires closed account work under the binding's reason.
    'cli/verbs/account.py': ['provider-account-mismatch'],
    # 2026-10-28, U152: the sync pass driver's two stops and the unasked write.
    # 2026-11-01, U190: the two stops moved to ``cli/tail.py`` with the landing.
    # 2026-12-03, U974: vocal-scoring-unavailable left with the vocal gate.
    'cli/sync_land.py': ['outbound-export-required'],
    # 2026-12-22, U1199: the retry names the drive refusal it waits on, raised by core/config.py.
    'cli/night_retry.py': ['library-volume-not-mounted'],
    # 2026-11-01, U190: the landing's two stops, lifted out of the sync pass driver.
    'cli/tail.py': [
        'backup-acknowledgment-missing',
        'decision-required',
        'rename-incomplete',  # 2026-11-05, U212: read for a second copy.
    ],
}

NAMED_WITH_OWN = {
    # 2026-12-22, U1199: the retry names the drive refusal it waits on, raised by core/config.py.
    'cli/night_retry.py': ['library-volume-not-mounted'],
    # 2026-11-30, R-2140: the retiring cause carries its own steps.
    'cli/verbs/account.py': ['provider-account-mismatch'],
    # 2026-10-28, U152: the sync pass driver's two stops and the unasked write.
    # 2026-11-01, U190: the two stops moved to ``cli/tail.py`` with the landing.
    # 2026-12-03, U974: vocal-scoring-unavailable left with the vocal gate.
    'cli/sync_land.py': ['outbound-export-required'],
    # 2026-11-01, U190: the landing's two stops, lifted out of the sync pass driver.
    'cli/tail.py': [
        'backup-acknowledgment-missing',
        'decision-required',
        'rename-incomplete',  # 2026-11-05, U212: read for a second copy.
    ],
}

LITERAL_HOLDERS = {
    # 2026-12-29, U1234: a running job, or a record another command holds, refuses the rewrite.
    'cli/record_cleanup.py': ['job-driver-held', 'path-permission-denied'],
    # 2026-12-22, U1203.
    'cli/verbs/tag_measure.py': ['library-volume-unmounted', 'source-missing'],
    # 2026-12-22, U1199: the retry names the drive refusal it waits on, raised by core/config.py.
    'cli/night_retry.py': ['library-volume-not-mounted'],
    'cli/fork.py': ['fork-refused', 'rclone-missing', 'rekordbox-running'],  # 2026-11-30, U975
    'cli/restore_prune.py': ['internal-error', 'restore-prune-session-open'],  # 2026-12-10, U1101
    'cli/status.py': ['status-owed-unreadable'],  # 2026-12-22, U1188
    # 2026-11-30, U976. 2026-11-30, R-2140: the rebind names open account work.
    'cli/verbs/account.py': [
        'internal-error', 'provider-account-mismatch', 'provider-account-rebind-held',
        'provider-account-rebind-no-terminal',
    ],
    'cli/verbs/route_inbox.py': ['decision-stale'],  # 2026-12-22, U1194.
    'cli/label_sync.py': ['intake-list-unusable'],  # 2026-11-11, R-1499 round one.
    'cli/land_set.py': ['intake-list-unusable'],  # 2026-12-17, U1135.
    # 2026-10-28, U152: the sync pass driver joined. 2026-11-01, U190: five
    # moved to ``cli/tail.py`` with the tail and the landing.
    'cli/sync_land.py': [
        'intake-list-unusable',  # 2026-11-11, R-1499: a staging folder it cannot list.
        'job-driver-held',
        'job-unknown',  # 2026-11-01, U183: a --pass-run that names no pass.
        'outbound-export-required',
        'refused-by-policy',  # 2026-11-11, R-1499: a pass beside another download.
        # 2026-12-03, U974: vocal-scoring-unavailable left with the vocal gate.
    ],
    # 2026-11-01, U190: the tail and the landing, lifted out of the sync pass driver.
    # 2026-11-21, U293: the night pass joined.
    'cli/sync_night.py': [
        'intake-list-unusable',
        'internal-error',
        'job-driver-held',
        'library-root-unreachable',  # 2026-11-30, U982: a mount slot it could not read.
        'library-volume-mismatch',  # 2026-12-22, U1199: another drive in the library's place.
        'refused-by-policy',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'cli/tag_writes.py': ['report-as-of-invalid'],  # 2026-12-10, U1103
    'cli/tail.py': [
        'backup-acknowledgment-missing',
        'decision-required',
        'internal-error',
        'rename-incomplete',  # 2026-11-05, U212: read for a second copy.
        'source-missing',
    ],
    'cli/__init__.py': [
        # 2026-11-06, R-1334: 'decision-required' left, the screen test moved to render.
        'decision-unknown-gate',
        'internal-error',
        'module-extras-missing',
    ],
    'cli/converge.py': ['converge-tree-unknown'],  # 2026-12-29, U1225
    'cli/faults.py': ['config-unusable', 'internal-error'],  # 2026-12-29, U1226
    'cli/cutover.py': [
        'cutover-already-recorded',
        'cutover-root-unresolved',
        'cutover-tree-undeclared',
        'internal-error',
    ],
    # 2026-11-22, U303: internal-error moved with the taxonomy.schema check (U132).
    'cli/doctor.py': ['doctor-check-failed'],
    'cli/doctor_library.py': ['internal-error'],
    'cli/export_collection.py': ['library-export-unusable', 'output-exists', 'path-permission-denied'],
    'cli/gates.py': [
        'blocked-by-pending-action',
        'decision-digest-mismatch',  # 2026-11-25, U962
        'decision-digest-required',  # 2026-11-25, U962
        'decision-required',
        'decision-stale',
        'decision-unknown-gate',
        'gate-not-reached',  # 2026-11-06, R-1349
        'internal-error',
    ],
    'cli/handlers.py': ['internal-error'],
    'cli/jobs.py': ['internal-error', 'job-unknown'],
    # 2026-11-21, U298: the one config load and the gate lookup's refusal joined, home to every verb's.
    'cli/output.py': ['awaiting-human-action', 'config-unusable', 'internal-error'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'cli/rebuild.py': [
        'internal-error',
        'job-unknown',
        'rebuild-actor-required',
        'rebuild-tree-not-native',
    ],
    # 2026-11-01, U182: the stale cancel's list says which jobs it cancelled.
    # 2026-11-06, R-1334: a gate's screen, an open gate's or a stale answer's.
    'cli/render.py': ['cancelled', 'decision-required', 'decision-stale'],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'cli/reports.py': ['report-as-of-invalid'],
    'cli/review.py': ['review-file-unusable', 'review-selection-invalid'],
    # 2026-11-21, U295: the night pass's schedule joined.
    'cli/schedule.py': [
        'refused-by-policy',  # 2026-11-21, U295 review round one: root is refused.
        'schedule-agent-unusable',
        'schedule-agent-unwritten',
        'schedule-crate-unresolved',
        'schedule-launchctl-failed',
        'schedule-platform-unsupported',
    ],
    # 2026-12-01, U1008: the swipe service's login item joined.
    'cli/swipe_login.py': [
        'refused-by-policy',
        'swipe-login-item-crate-unresolved',
        'swipe-login-item-launchctl-failed',
        'swipe-login-item-port-unfixed',
        'swipe-login-item-unsupported',
        'swipe-login-item-unwritten',
    ],
    'cli/setup.py': [
        'config-unusable',
        'library-database-not-rekordbox',
        'library-root-unreachable',
        'library-volume-unmounted',
    ],
    # 2026-12-12, U1117: adopt backfill's read back refusal.
    'cli/verbs/adopt_backfill.py': ['internal-error'],
    'cli/verbs/login.py': ['credential-missing'],
    # 2026-10-31, U168: a run with no command line to continue is refused.
    'cli/verbs/runs.py': ['decision-unknown-gate', 'run-not-continuable'],
    # 2026-11-21, U294: a new module, crate tag campaign. decision-stale joined, U1195.
    'cli/verbs/tag_campaign.py': [
        'config-unusable', 'decision-stale', 'internal-error', 'review-selection-invalid',
    ],
    # Re-pinned on the merge of main at e686759 (U125) into fable/300, 2026-10-10:
    # a new module, crate taxonomy upgrade (U132). Measured on the merged tree.
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'cli/verbs/taxonomy.py': ['internal-error'],
    # 2026-11-02, U194: a new module, crate taxonomy alias and folder.
    'cli/verbs/taxonomy_word.py': [
        'config-unusable',
        'source-missing',
        'taxonomy-genre-unknown',
        'taxonomy-word-refused',
        'taxonomy-word-unwritten',
    ],
}

# 2026-12-01, U1004: cli/doctor.py left the set when crate status moved out of it.
LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    'cli/converge.py',  # 2026-12-29, U1225
    'cli/verbs/tag_measure.py',  # 2026-12-22, U1203: the fewest tracks a floor may be.
    'cli/verbs/adopt_backfill.py',  # 2026-12-12, U1117: how many entries did not read back.
    'cli/gates.py',  # 2026-11-01, U186: the sibling window's twelve hours.
    'cli/status.py',  # 2026-12-22, U1188: crate status's open runs and folded gates.
    'cli/fork.py',  # 2026-11-30, U981: a volume name's length limits.
    'cli/schedule.py',  # 2026-11-21, U295: launchctl's not found code and its timeout.
    'cli/output.py',
    'cli/faults.py',  # 2026-12-29, U1226: how many traceback files are kept, and how long one may be.
    'cli/tag_writes.py',  # 2026-12-10, U1103: how many files the report names.
    'cli/sync_land.py',  # 2026-12-18, U1149: the thirty tracks over which rekordbox may be open.
})

NAMED_WITH_INTEGER = frozenset({
    'cli/sync_land.py',  # 2026-12-18, U1149: the thirty tracks over which rekordbox may be open.
})
