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
    # 2026-12-01, U991: swipe apply joined, its refusals and its workflow.
    'swipe/apply.py': [
        'decision-stale',
        'internal-error',
        'snapshot-integrity-failed',
        'swipe-apply',
    ],
    'swipe/apply_cli.py': [
        'swipe-apply-applied', 'swipe-apply-files-stayed', 'swipe-apply-records-unreadable',
        'swipe-apply-undone-after-removal',
    ],
    # 2026-12-01, U988: the clip cutter and its verb joined.
    'swipe/clips.py': ['utf-8'],
    'swipe/clips_cli.py': ['encoder-missing', 'playlist-empty'],
    'swipe/deal_cli.py': [  # 2026-12-01, U986: the deal verbs joined.
        'swipe-playlist-unknown',
    ],
    'swipe/store.py': [
        'swipe-batch-invalid',
        'swipe-store-unusable',
    ],
    # 2026-12-01, U1001: swipe unlist joined, its step actions and its one refusal.
    'swipe/unlist.py': ['internal-error', 'left-alone', 'take-off'],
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
    # 2026-12-01, U991: swipe apply's refusals of a moved plan, a failed rehearsal and its copy.
    'swipe/apply.py': ['decision-stale', 'internal-error', 'snapshot-integrity-failed'],
    # 2026-12-01, U988: the verb refuses a missing encoder by its reserved slug.
    'swipe/clips_cli.py': ['encoder-missing'],
    'swipe/deal_cli.py': [  # 2026-12-01, U986: the deal verbs joined.
        'swipe-playlist-unknown',
    ],
    'swipe/store.py': [
        'swipe-batch-invalid',
        'swipe-store-unusable',
    ],
    # 2026-12-01, U1001: an account answer that does not say a track came off.
    'swipe/unlist.py': ['internal-error'],
}

NAMED_WITHOUT_OWN = {
    # 2026-12-01, U990: the plan's refusal, held as INCOMPLETE.
    'swipe/plan.py': ['swipe-plan-incomplete'],
}

NAMED_WITH_OWN = {
    # 2026-12-01, U990: the plan's refusal, held as INCOMPLETE.
    'swipe/plan.py': ['swipe-plan-incomplete'],
}

LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    'swipe/deal_cli.py',  # 2026-12-01, U986: the deal's default count beside its refusal.
})
