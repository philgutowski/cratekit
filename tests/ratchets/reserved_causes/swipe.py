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
        'swipe-apply-applied',
        'swipe-apply-energy-waits',  # 2026-12-01, U1024: an energy band whose file did not take.
        'swipe-apply-files-stayed', 'swipe-apply-genre-skipped',
        'swipe-apply-genre-waits',  # 2026-12-01, U1000: a genre chosen whose file did not take.
        'swipe-apply-records-unreadable', 'swipe-apply-undone-after-removal',
    ],
    # 2026-12-01, U1024: the energy answers' planner and its workflow.
    'swipe/energies.py': ['swipe-apply-energy'],
    # 2026-12-01, U999: the vocals answers' planner, its workflow and its read back refusal.
    'swipe/vocals.py': [
        'session-committed-unverified', 'swipe-apply-vocals',
    ],
    # 2026-12-01, U988: the clip cutter and its verb joined.
    'swipe/clips.py': ['utf-8'],
    'swipe/clips_cli.py': ['encoder-missing', 'playlist-empty'],
    'swipe/deal_cli.py': [  # 2026-12-01, U986: the deal verbs joined.
        'swipe-playlist-unknown',
    ],
    # 2026-12-01, U993: pairing, the service and its verbs joined. The service's
    # error codes travel in a reply's JSON, never as a cause, but for the two a
    # refusal from an engine carries.
    # 2026-12-01, U1003: a cap that is neither remove nor mark.
    # 2026-12-07, U1066: a person that is none of general, phil and lisa.
    'swipe/phones.py': [
        'swipe-cap-invalid', 'swipe-person-invalid', 'swipe-phone-unknown', 'utf-8',
    ],
    # 2026-12-01, U1003: Liked and Disliked, their refusals, workflow and change key.
    'swipe/marks.py': [
        'decision-stale', 'session-committed-unverified', 'swipe-apply-marks',
        'swipe-playlist-doubled', 'swipe-playlist-missing', 'swipe-playlists',
    ],
    'swipe/serve_cli.py': ['swipe-serve-unavailable'],
    # 2026-12-01, U1009: U994's wait reasons, spelled so crate status loads no engine.
    # 2026-12-08, U1080: the volume refusals its live blockers read as the volume away.
    # 2026-12-29, U1235: a plan over the removal limit, its wait reason.
    'swipe/status.py': [
        'backup-not-fresh', 'backup-running',  # 2026-12-29, U1237
        'library-volume-mismatch', 'library-volume-unmounted',
        'over-removal-limit', 'rekordbox-running',
    ],
    'swipe/service.py': [
        # 2026-12-29, U1229: 'swipe-deal-busy', a third deal told to try again.
        'no-referrer', 'no-store', 'swipe-batch-invalid', 'swipe-deal-busy', 'swipe-not-found',
        'swipe-pair-limited', 'swipe-pair-refused', 'swipe-playlist-unknown',
        'swipe-request-invalid', 'swipe-service-failed', 'swipe-token-refused', 'utf-8',
    ],
    'swipe/store.py': [
        'swipe-batch-invalid',
        'swipe-store-unusable',
    ],
    # 2026-12-01, U1001: swipe unlist joined, its step actions and its one refusal.
    # 2026-12-01, U1002: swipe unheart joined, its one refusal.
    'swipe/unheart.py': ['internal-error'],
    'swipe/unlist.py': ['internal-error', 'left-alone', 'take-off'],
    # 2026-12-01, U994: the unattended apply joined, the refusals it classes as
    # waits, its wait reasons and its thread's name.
    'swipe/auto_apply.py': [
        'backup-acknowledgment-backup-too-old', 'backup-facts-unreadable', 'backup-not-fresh',
        'backup-running',  # 2026-12-29, U1237
        'database-backup-running',  # 2026-12-29, U1237
        'decision-digest-mismatch', 'internal-error', 'library-volume-mismatch',
        # 2026-12-29, U1235: a plan over the removal limit, its wait reason.
        'library-volume-unmounted', 'over-removal-limit', 'plan-changed', 'plan-refused', 'rehearsal-refused',
        'rekordbox-running', 'swipe-auto-apply', 'trash-unavailable', 'trash-unreachable',
        'volume-away',
    ],  # 2026-12-01, U1036: a Trash the service cannot write, and its wait reason.
    'swipe/approve.py': [  # 2026-12-01, U1010: a phone's Approve joined.
        # 2026-12-29, U1235: a plan over the removal limit, refused to a phone nobody tapped.
        'approval-not-allowed', 'approval-nothing-waits', 'approval-over-limit', 'approval-stale',
        'approval-waits',
    ],
    'swipe/landing.py': [  # 2026-12-22, U1187: a phone's Approve of a landing joined.
        'decision-digest-mismatch', 'decision-stale', 'internal-error', 'landing-not-allowed',
        'landing-nothing-waits', 'landing-stale', 'landing-waits',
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
    # 2026-12-01, U991: swipe apply's refusals of a moved plan, a failed rehearsal and its copy.
    'swipe/apply.py': ['decision-stale', 'internal-error', 'snapshot-integrity-failed'],
    # 2026-12-01, U988: the verb refuses a missing encoder by its reserved slug.
    'swipe/clips_cli.py': ['encoder-missing'],
    'swipe/deal_cli.py': [  # 2026-12-01, U986: the deal verbs joined.
        'swipe-playlist-unknown',
    ],
    # 2026-12-01, U993: pairing, the service and its verbs joined; U1003 a cap refused.
    # 2026-12-07, U1066: a person refused.
    'swipe/phones.py': ['swipe-cap-invalid', 'swipe-person-invalid', 'swipe-phone-unknown'],
    'swipe/serve_cli.py': ['swipe-serve-unavailable'],
    'swipe/service.py': ['swipe-batch-invalid', 'swipe-playlist-unknown'],
    'swipe/store.py': [
        'swipe-batch-invalid',
        'swipe-store-unusable',
    ],
    # 2026-12-01, U1002: an account answer that does not say a heart came off.
    'swipe/unheart.py': ['internal-error'],
    # 2026-12-01, U1001: an account answer that does not say a track came off.
    'swipe/unlist.py': ['internal-error'],
    # 2026-12-01, U999: a vocal My Tag that does not read back after its commit.
    'swipe/vocals.py': ['session-committed-unverified'],
    # 2026-12-01, U1003: Liked or Disliked moved, gone, doubled, or not read back.
    'swipe/marks.py': [
        'decision-stale', 'session-committed-unverified', 'swipe-playlist-doubled',
        'swipe-playlist-missing',
    ],
    # 2026-12-01, U994: the refusals the unattended apply classes as waits, and its own.
    'swipe/auto_apply.py': [  # U1010 adds the bound answer's refusal, read as plan-changed.
        'backup-acknowledgment-backup-too-old', 'backup-facts-unreadable',
        'database-backup-running',  # 2026-12-29, U1237
        'decision-digest-mismatch', 'internal-error', 'library-volume-mismatch',
        'library-volume-unmounted', 'rekordbox-running', 'trash-unavailable',
    ],  # 2026-12-01, U1036: the Trash refusal, read as trash-unreachable.
    # 2026-12-01, U1009: the wait reason a phone's status reads as rekordbox open.
    # 2026-12-08, U1080: the volume refusals its live blockers read as the volume away.
    'swipe/status.py': ['library-volume-mismatch', 'library-volume-unmounted', 'rekordbox-running'],
    # 2026-12-22, U1187: the gate's refusals a phone's Approve of a landing reads as stale.
    'swipe/landing.py': ['decision-digest-mismatch', 'decision-stale', 'internal-error'],
}

NAMED_WITHOUT_OWN = {
    # 2026-12-01, U990: the plan's refusal, held as INCOMPLETE.
    'swipe/plan.py': ['swipe-plan-incomplete'],
    # 2026-12-01, U1003: Liked or Disliked gone or doubled, held as MISSING and DOUBLED.
    'swipe/marks.py': ['swipe-playlist-doubled', 'swipe-playlist-missing'],
    # 2026-12-01, U994: the refusal the unattended apply reads as rekordbox running.
    'swipe/auto_apply.py': ['rekordbox-running'],
}

NAMED_WITH_OWN = {
    # 2026-12-01, U990: the plan's refusal, held as INCOMPLETE.
    'swipe/plan.py': ['swipe-plan-incomplete'],
    # 2026-12-01, U1003: Liked or Disliked gone or doubled, held as MISSING and DOUBLED.
    'swipe/marks.py': ['swipe-playlist-doubled', 'swipe-playlist-missing'],
    # 2026-12-01, U994: the refusal the unattended apply reads as rekordbox running.
    'swipe/auto_apply.py': ['rekordbox-running'],
}

NAMED_WITH_INTEGER = frozenset({
    # 2026-12-29, U1237: how many runs a backup may hold off, beside the refusal it reads.
    'swipe/auto_apply.py',
})

LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    # 2026-12-29, U1237: how many runs a backup may hold off, beside the refusal it reads.
    'swipe/auto_apply.py',
    'swipe/deal_cli.py',  # 2026-12-01, U986: the deal's default count beside its refusal.
    'swipe/phones.py',  # 2026-12-01, U993: the code's length and life beside a refusal.
    'swipe/service.py',  # 2026-12-01, U993: the routes' bounds and statuses.
})
