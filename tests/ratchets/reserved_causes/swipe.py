"""Reserved cause pins for ``swipe``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    # 2026-12-01, U988: the clip cutter and its verb joined.
    'swipe/clips.py': ['utf-8'],
    'swipe/clips_cli.py': ['encoder-missing', 'playlist-empty'],
}

LITERAL_HOLDERS = {
    # 2026-12-01, U988: the verb refuses a missing encoder by its reserved slug.
    'swipe/clips_cli.py': ['encoder-missing'],
}
