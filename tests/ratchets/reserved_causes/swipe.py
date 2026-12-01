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
    # 2026-12-01, U990: the swipe plan joined.
    'swipe/plan.py': [
        'swipe-plan',
        'swipe-plan-incomplete',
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
    # 2026-12-01, U990: the swipe plan joined.
    'swipe/plan.py': [
        'swipe-plan-incomplete',
    ],
    'swipe/store.py': [
        'swipe-batch-invalid',
        'swipe-store-unusable',
    ],
}

NAMED_WITHOUT_OWN = {
    # 2026-12-01, U990: the plan's refusal, held as INCOMPLETE.
    'swipe/plan.py': ['swipe-plan-incomplete'],
}

NAMED_WITH_OWN = {
    # 2026-12-01, U990: the plan's refusal, held as INCOMPLETE.
    'swipe/plan.py': ['swipe-plan-incomplete'],
}
