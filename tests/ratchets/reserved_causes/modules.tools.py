"""Reserved cause pins for ``modules.tools``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    'modules/tools/__init__.py': ['restore-database'],
    'modules/tools/backup.py': [
        'analysis-share',
        'analysis-share-absent',
        'archive-listing-failed',
        'archive-purge-failed',
        'backup-database-changed',  # 2026-12-29, U1237
        'backup-destination-foreign',  # 2026-11-30, U977.
        'backup-destination-unreadable',  # 2026-11-30, U977.
        'backup-record-kept-unsettled',  # 2026-12-17, U1127: a failed quick run kept its record.
        'backup-record-not-kept',  # 2026-11-21, U317
        'backup-restore',
        'claim-destination',  # 2026-11-30, U977.
        'database-absent',
        'destination-marker-not-written',  # 2026-11-30, U977.
        'destination-not-configured',
        'library-root-absent',
        'library-root-foreign',  # 2026-11-21, #893
        'library-root-unproven',  # 2026-11-21, #893
        'list-destination',  # 2026-11-30, U977.
        'list-share',
        'list-snapshot-contents',
        'list-snapshot-identity',
        'list-snapshots',
        'no-snapshot-available',
        'prune-archive',
        'prune-archive-folder',
        'quick-archive',  # 2026-11-21, U317
        'quick-resend',  # 2026-11-21, U317
        'quick-send',  # 2026-11-21, U317
        'rclone-missing',
        'rekordbox-absence-unconfirmed',  # 2026-11-05, U211.
        'rekordbox-running',
        'remote-not-configured',
        'restore-database',
        'restore-mirror',
        'restore-not-confirmed',
        'restore-share',
        'restore-target-absent',
        'restore-transfer-failed',
        'snapshot-database',
        'snapshot-identity',
        'snapshot-identity-not-written',
        'snapshot-identity-unrecorded',
        'snapshot-library-mismatch',
        'snapshot-listing-failed',
        'snapshot-name-invalid',
        'snapshot-settings',
        'snapshot-share',
    ],
    'modules/tools/backup_alone.py': ['session-lock-held', 'utf-8'],  # 2026-12-29, U1237
    'modules/tools/backup_record.py': ['utf-8'],  # 2026-11-21, U317
    'modules/tools/backup_rotation.py': [  # 2026-12-10, U1102
        'list-snapshot-rotation',
        'prune-snapshot',
        'snapshot-rotation-failed',
        'snapshot-rotation-listing-failed',
        'snapshot-rotation-purge-failed',
    ],
    'modules/tools/backup_stores.py': [  # 2026-12-29, U1231
        'store-archive',
        'store-send',
    ],
    'modules/tools/mastering.py': [
        '24-bit',
        'archive-holds-a-different-recording',
        'archive-verify-failed',
        'destination-too-small',  # 2026-12-14, U1122, and the four below.
        'drift-correction',
        'encoder-failed',
        'encoder-missing',
        'file-time',  # 2027-01-01, U1254: where the day came from, not a cause.
        'float-peaks-kept',  # 2027-01-01, U1252.
        'length-check',
        'length-read',  # 2026-12-14, U1122.
        'loudness-lowered',  # 2027-01-01, U1251.
        'loudness-range-dropped',
        'master-over-ceiling',  # 2027-01-01, U1253.
        'normalize-and-encode',
        'output-exists',
        'silence-scan',
        'source-clipped',
        'source-missing',
        'source-unsupported',
        'split-invalid',  # 2026-12-14, U1123.
        'tail-scan',  # 2027-01-01, U1254, a stage's label.
        'utf-8',
    ],
    'modules/tools/master_split.py': [  # 2026-12-14, U1123
        'soundcloud-allowance',
        'soundcloud-file-too-large',
        'soundcloud-file-too-long',
        'split-length',
    ],
    'modules/tools/setbuilder.py': ['utf-8'],
}

NAMED_WITHOUT_OWN = {
    # 2026-11-22, U311: the rest moved with the restore side and the database
    # plan to backup_snapshot.py, whose Refusal names the reader resolves in
    # the declaring module only.
    'modules/tools/backup.py': [
        'backup-database-changed',  # 2026-12-29, U1237
        'backup-destination-foreign',  # 2026-11-30, U977.
        'backup-destination-unreadable',  # 2026-11-30, U977.
        'destination-not-configured',
        'library-root-absent',
        'library-root-foreign',  # 2026-11-21, #893
        'library-root-unproven',  # 2026-11-21, #893
        'rclone-missing',
        'rekordbox-running',  # 2026-12-10, U1102: a copy stopped when rekordbox opens.
        'remote-not-configured',
        'restore-transfer-failed',
    ],
    'modules/tools/mastering.py': [
        'archive-holds-a-different-recording',
        'archive-verify-failed',
        'destination-too-small',  # 2026-12-14, U1122.
        'encoder-failed',
        'encoder-missing',
        'output-exists',
        'source-missing',
        'source-unsupported',
    ],
}

NAMED_WITH_OWN = {
    # 2026-11-22, U311: the rest moved with the restore side and the database
    # plan to backup_snapshot.py, whose Refusal names the reader resolves in
    # the declaring module only.
    'modules/tools/backup.py': [
        'backup-database-changed',  # 2026-12-29, U1237
        'backup-destination-foreign',  # 2026-11-30, U977.
        'backup-destination-unreadable',  # 2026-11-30, U977.
        'destination-not-configured',
        'library-root-absent',
        'library-root-foreign',  # 2026-11-21, #893
        'library-root-unproven',  # 2026-11-21, #893
        'rclone-missing',
        'rekordbox-running',  # 2026-12-10, U1102: a copy stopped when rekordbox opens.
        'remote-not-configured',
        'restore-transfer-failed',
    ],
    'modules/tools/mastering.py': [
        'archive-holds-a-different-recording',
        'archive-verify-failed',
        'destination-too-small',  # 2026-12-14, U1122.
        'encoder-failed',
        'encoder-missing',
        'output-exists',
        'source-missing',
        'source-unsupported',
    ],
}

NAMED_WITH_INTEGER = frozenset({
    'modules/tools/mastering.py',
})

LITERAL_HOLDERS = {
    'modules/tools/backup.py': [
        'backup-database-changed',  # 2026-12-29, U1237
        'backup-destination-foreign',  # 2026-11-30, U977.
        'backup-destination-unreadable',  # 2026-11-30, U977.
        'database-absent',
        'destination-not-configured',
        'library-root-absent',
        'library-root-foreign',  # 2026-11-21, #893
        'library-root-unproven',  # 2026-11-21, #893
        'no-snapshot-available',
        'rclone-missing',
        'rekordbox-absence-unconfirmed',  # 2026-11-05, U211.
        'rekordbox-running',
        'remote-not-configured',
        'restore-not-confirmed',
        'restore-target-absent',
        'restore-transfer-failed',
        'snapshot-identity-unrecorded',
        'snapshot-library-mismatch',
        'snapshot-listing-failed',
        'snapshot-name-invalid',
    ],
    'modules/tools/backup_alone.py': ['session-lock-held'],  # 2026-12-29, U1237
    'modules/tools/mastering.py': [
        'archive-holds-a-different-recording',
        'archive-verify-failed',
        'destination-too-small',  # 2026-12-14, U1122.
        'encoder-failed',
        'encoder-missing',
        'output-exists',
        'source-missing',
        'source-unsupported',
        'split-invalid',  # 2026-12-14, U1123.
    ],
}

LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    'modules/tools/mastering.py',
})
