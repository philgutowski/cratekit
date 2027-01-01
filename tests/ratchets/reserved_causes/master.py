"""Reserved cause pins for ``master``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'master/cli.py': [
        'dead-air-at-end',  # 2027-01-01, U1254, a warning's code, and recording-date.
        'dead-air-cut',  # 2026-12-14, U1122, and the five below but join-order.
        'dead-air-kept',
        'join-order',
        'master-length',
        'master-reports',
        'master-reports-staging',
        'part-left-out',
        'recording-date',  # 2027-01-01, U1254.
        'source-missing',
        'split-invalid',  # 2026-12-14, U1123, and utf-8-sig.
        'target-lufs-out-of-range',
        'utf-8-sig',
    ],
}

LITERAL_HOLDERS = {
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    'master/cli.py': [
        'source-missing',
        'split-invalid',  # 2026-12-14, U1123.
        'target-lufs-out-of-range',
    ],
}
