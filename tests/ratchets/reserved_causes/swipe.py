"""Reserved cause pins for ``swipe``, one entry per module (U985).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    # 2026-12-01, U985: the swipe answers joined.
    'swipe/answers.py': [
        'swipe-batch-invalid',
    ],
    'swipe/cli.py': [
        'swipe-batch-invalid',
        'utf-8',
    ],
    'swipe/deal_cli.py': [  # 2026-12-01, U986: the deal verbs joined.
        'swipe-playlist-unknown',
    ],
    'swipe/store.py': [
        'swipe-batch-invalid',
        'swipe-store-unusable',
    ],
}

LITERAL_HOLDERS = {
    # 2026-12-01, U985: the swipe answers joined.
    'swipe/answers.py': [
        'swipe-batch-invalid',
    ],
    'swipe/cli.py': [
        'swipe-batch-invalid',
    ],
    'swipe/deal_cli.py': [  # 2026-12-01, U986: the deal verbs joined.
        'swipe-playlist-unknown',
    ],
    'swipe/store.py': [
        'swipe-batch-invalid',
        'swipe-store-unusable',
    ],
}

LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    'swipe/deal_cli.py',  # 2026-12-01, U986: the deal's default count beside its refusal.
})
