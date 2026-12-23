"""Reserved cause pins for ``analysis``, one entry per module (U125, U296).

Read and explained by ``tests/_pinned_reserved_populations.py``."""

KEBAB_LITERALS = {
    # 2026-11-11, U241: why a head measured ahead was measured again.
    'analysis/ahead.py': ['file-changed', 'raised-in-a-worker'],
    'analysis/artifacts.py': ['analysis-artifacts', 'analysis-staging', 'utf-8'],
    # 2026-11-22, U306: the calibrate verb's body moved to its own module with its literals.
    'analysis/calibrate.py': [
        'calibration-partial-sample',
        'library-volume-unmounted',
        'vocal-calibration-unreadable',
        'vocal-cut-out-of-range',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-11-22, U306: the calibrate verb's body moved to its own module with its literals.
    'analysis/cli.py': [
        'analysis-write-failed',
        'db-metadata-not-written',
        # 2026-11-23, U344: a slice length libsndfile cannot read, so ffmpeg decodes it whole.
        'decoded-whole',
        'energy-calibration-missing',
        'folder-absent',
        'internal-error',
        'module-extras-missing',
        'no-audio',
        # 2026-11-23, U344: a restamp told the run's job leaves nothing out, and says why.
        'restamp-left-out-nothing',
        # 2026-11-23, U344: the restamp's no op when the run scored every staged file.
        'scored-by-run',
        'skipped-prefixed',
        'source-missing',
    ],
    'analysis/decode.py': ['utf-8'],  # 2026-11-12, U263: the one decoder joined.
    # 2026-11-23, U327: analyze adopt, its engine and its verb.
    'analysis/head_adopt.py': [
        'analyze-adopt',
        'decision-stale',
        'file-missing',
        'file-unreadable',
        'head-at-end',  # 2026-12-01, U1018: a title ending like a head, named (R-1989).
        'head-unread',  # 2026-12-01, U1018: a head the engine cannot read, never stamped.
        'held-out',
        'internal-error',
        'key-empty',
        'key-not-camelot',
        'no-head',
        'no-head-unanswered',  # 2026-11-23, U342: a headless title never stamped half.
        'no-path',
        'no-reference',
        'not-analysed',
        'outside-root',  # 2026-12-01, U1018: a file outside the root, as adoption leaves it.
        'path-unmapped',
        'tempo-zero',
        'title-tag-differs',
        'whitelist-violation',
    ],
    'analysis/head_adopt_cli.py': [
        'adopt-answer-half-read',
        'adopt-heads-written',
        'adopt-leave-unmatched',
        'adopt-nothing-to-write',
        'adopt-records-unread',
        'adopt-rehearsed',  # 2026-12-17, U1138: the plan read on a copy and recorded.
        'adopt-rows-left',
        'adopt-rows-unread',  # 2026-12-01, U1018: library rows unread, beside rows planned.
        'adopt-scope-empty',
        # 2026-12-02, U973: the vocal reading's warnings.
        'adopt-vocal-unread',
        'adopt-vox-not-carried',
        'adopt-vox-not-gained',
        'adopt-vox-to-file',
        'adopt-vox-under-cut',
        'adopt-with-vox-not-carried',  # 2026-12-19, U1158: a with vox place not read back.
        'analyze-adopt-unwritten',
    ],
    # 2026-12-19, U1158: why a row adopt gives vox is left out of its genre folder's with vox.
    'analysis/head_vox_filing.py': [
        'derivation-refused',
        'no-genre-folder',
        'no-genre-tree',
        'no-vocal-sub',
        'no-with-vox-playlist',
        'not-one-row',
        'not-placed',
        'outside-music-folder',
        'with-vox-not-a-playlist',  # review round one: a with vox row of no recorded kind.
    ],
    # 2026-12-02, U973: what adopt does with rekordbox's vocal reading, and why not.
    # 2026-12-03, U1031: a file over the whole library that carries its own level.
    'analysis/head_vocal.py': [
        'file-unread',
        'hand-answers-unread',
        'hand-no',
        'held-out',
        'level-carried',
        'not-read',
        'taken-off-by-hand',
        'vox-category-missing',
        'vox-tag-unread',
    ],
    # 2026-11-12, U263: a file only ffmpeg decodes, on a machine without it.
    'analysis/detect.py': ['skipped-no-decoder', 'skipped-unanalysable', 'skipped-undecodable'],
    'analysis/energy.py': [
        'analysis-write-failed',
        'energy-calibration-unreadable',
        'features-unavailable',
        'utf-8',
    ],
    'analysis/light.py': ['skipped-no-key'],
    'analysis/run.py': ['skipped-prefixed'],
    # 2026-12-01, U1017: the kinds and notes of the whole library title audit.
    'analysis/title_audit.py': ['file-unresolved', 'near-head', 'no-head', 'no-head-unanalysed', 'tag-differs', 'tag-unread'],
    'analysis/vocals.py': [
        'module-extras-missing',  # 2026-12-22, U1203: the extra's refusal moved here.
        'vocal-audio-too-large',
        'vocal-audio-undecodable',
        'vocal-head-terminal',
        'vocal-inference-failed',
        'vocal-model-unavailable',
        'vocal-no-decoder',  # 2026-11-12, U263
    ],
}

LITERAL_HOLDERS = {
    'analysis/vocals.py': ['module-extras-missing'],  # 2026-12-22, U1203
    # 2026-11-22, U306: the calibrate verb's body moved to its own module with its literals.
    'analysis/calibrate.py': [
        'library-volume-unmounted',
        'vocal-calibration-unreadable',
        'vocal-cut-out-of-range',
    ],
    # 2026-11-21, U298: the literal left with the helper it named, which has one home now.
    # 2026-11-22, U306: the calibrate verb's body moved to its own module with its literals.
    'analysis/cli.py': [
        'analysis-write-failed',
        'energy-calibration-missing',
        'internal-error',
        'module-extras-missing',
        'source-missing',
    ],
    'analysis/energy.py': ['analysis-write-failed', 'energy-calibration-unreadable'],
    # 2026-11-23, U327: analyze adopt's engine, refusing a moved plan and a bad read back.
    'analysis/head_adopt.py': ['decision-stale', 'internal-error', 'whitelist-violation'],
    # 2026-11-23, U327: analyze adopt's verb, refusing a file that would not take.
    'analysis/head_adopt_cli.py': ['analyze-adopt-unwritten'],
}

LITERAL_HOLDERS_WITH_INTEGER = frozenset({
    'analysis/calibrate.py',  # 2026-11-22, U306: moved from cli with the calibrate verb.
    'analysis/energy.py',
})

NAMED_WITHOUT_OWN = {
    # 2026-11-23, U327: analyze adopt refuses a file that would not take its new title.
    'analysis/head_adopt_cli.py': ['analyze-adopt-unwritten'],
}

NAMED_WITH_OWN = {
    # 2026-11-23, U327: the same name, counted with the file's own declarations.
    'analysis/head_adopt_cli.py': ['analyze-adopt-unwritten'],
}
