"""U987: a track's swipe clip plays its first breakdown into the drop, found from energy alone.

Every track here is synthetic audio made in the test: a full section carries a
kick and bass tone under a hat, a breakdown only the hat and a pad, so the low
end leaves and comes back as it does in a dance track.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from cratekit.swipe import clip_start as cs

RATE = 4000
MODULE = Path(cs.__file__)


def _tone(seconds: float, freq: float, amp: float) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    return amp * np.sin(2 * np.pi * freq * t)


def full(seconds: float) -> np.ndarray:
    return _tone(seconds, 55.0, 0.5) + _tone(seconds, 1500.0, 0.05)


def breakdown(seconds: float) -> np.ndarray:
    return _tone(seconds, 440.0, 0.03) + _tone(seconds, 1500.0, 0.05)


def track(*parts: np.ndarray) -> np.ndarray:
    return np.concatenate(parts)


def _inside(answer: cs.ClipStart, samples: np.ndarray) -> None:
    duration = samples.size / RATE
    assert answer.rule in cs.RULES
    assert 0.0 <= answer.start
    assert answer.start + answer.length <= duration + 1e-9
    assert answer.length == pytest.approx(min(cs.CLIP_SECONDS, duration))


def test_intro_breakdown_drop_starts_fifteen_seconds_before_the_drop():
    # U1049: 45 seconds, fifteen before the drop at 64 and thirty after.
    samples = track(full(32), breakdown(32), full(64))
    answer = cs.clip_start(samples, RATE)
    assert answer.rule == cs.RULE_DROP
    assert answer.start == pytest.approx(49, abs=0.5)
    assert answer.length == 45.0


def test_a_breakdown_that_keeps_its_highs_is_found_by_its_missing_low_end():
    # Unweighted, this breakdown sits about seven decibels under the full
    # sections, short of a dip; with the low end weighted it sits twelve under.
    loud = _tone(32, 55.0, 0.4) + _tone(32, 1500.0, 0.2)
    samples = track(loud, _tone(32, 1500.0, 0.2), np.tile(loud, 2))
    answer = cs.clip_start(samples, RATE)
    assert answer.rule == cs.RULE_DROP
    assert answer.start == pytest.approx(49, abs=0.5)


def test_two_breakdowns_take_the_first():
    samples = track(full(30), breakdown(20), full(30), breakdown(20), full(30))
    answer = cs.clip_start(samples, RATE)
    assert answer.rule == cs.RULE_DROP
    assert answer.start == pytest.approx(35, abs=0.5)


def test_a_quiet_opening_is_the_intro_not_the_breakdown():
    samples = track(breakdown(16), full(32), breakdown(32), full(60))
    answer = cs.clip_start(samples, RATE)
    assert answer.rule == cs.RULE_DROP
    assert answer.start == pytest.approx(65, abs=0.5)


def test_a_short_drop_out_inside_the_intro_is_not_a_breakdown():
    samples = track(full(16), breakdown(4), full(16), breakdown(24), full(60))
    answer = cs.clip_start(samples, RATE)
    assert answer.rule == cs.RULE_DROP
    assert answer.start == pytest.approx(45, abs=0.5)


def test_a_breakdown_with_no_return_is_not_a_drop():
    samples = track(full(60), breakdown(60))
    assert cs.clip_start(samples, RATE).rule == cs.RULE_LOUDEST


def test_an_evenly_loud_track_falls_to_the_loudest_middle():
    samples = full(180)
    answer = cs.clip_start(samples, RATE)
    assert answer.rule == cs.RULE_LOUDEST
    assert 0.3 * 180 <= answer.start <= 0.7 * 180 - 45.0
    _inside(answer, samples)


def test_the_loudest_window_is_the_loud_stretch_of_the_middle():
    samples = track(breakdown(60), full(40), breakdown(100))
    answer = cs.clip_start(samples, RATE)
    # Nothing holds full before the loud stretch, so there is no intro and no drop.
    assert answer.rule == cs.RULE_LOUDEST
    assert answer.start == pytest.approx(60, abs=1.0)


def _flat_curve(frames: int) -> np.ndarray:
    return np.full(frames, 27.0)


def test_equal_windows_nudged_by_rounding_take_the_first():
    # U1016: windows equal in the audio differ in their last bits by platform.
    # A rise of 1e-14 a frame lifts each later window's sum a few units in its
    # last place, so a plain argmax picks the last window on any platform.
    curve = _flat_curve(400) + np.arange(400) * 1e-14
    sums = np.convolve(curve, np.ones(60), mode="valid")[120:221]
    assert int(np.argmax(sums)) == 100
    assert cs._loudest_start(curve, 200.0) == pytest.approx(60.0)


def test_a_window_louder_beyond_the_tolerance_wins_over_an_earlier_one():
    curve = _flat_curve(400)
    width = int(round(cs.CLIP_SECONDS / cs.FRAME_SECONDS))
    # One frame inside the windows starting at frames 141 to 230 (U1049: a 45
    # second window is 90 frames) lifts their sums by twice the tolerance, so
    # the first of them, past the middle's start at frame 120, wins.
    curve[230] += 2 * cs.LOUDEST_TIE_DB
    assert cs._loudest_start(curve, 200.0) == pytest.approx((230 - width + 1) * 0.5)


def test_the_tie_tolerance_is_far_under_an_audible_difference():
    assert 0.0 < cs.LOUDEST_TIE_DB <= 1e-2


def test_silence_gives_a_clip_inside_the_track():
    samples = np.zeros(120 * RATE)
    _inside(cs.clip_start(samples, RATE), samples)


def test_a_ten_second_track_is_the_whole_track():
    samples = full(10)
    assert cs.clip_start(samples, RATE) == cs.ClipStart(0.0, 10.0, cs.RULE_WHOLE)


def test_an_empty_track_is_the_whole_empty_track():
    assert cs.clip_start(np.zeros(0), RATE) == cs.ClipStart(0.0, 0.0, cs.RULE_WHOLE)


def test_a_drop_in_the_last_five_seconds_still_fits_the_clip():
    samples = track(full(30), breakdown(60), full(4))
    answer = cs.clip_start(samples, RATE)
    _inside(answer, samples)
    assert answer.rule == cs.RULE_DROP
    assert answer.start == pytest.approx(samples.size / RATE - 45.0)


def test_a_quiet_ambient_piece_gives_an_answer_and_a_rule():
    t = np.arange(150 * RATE) / RATE
    swell = 0.5 + 0.5 * np.sin(2 * np.pi * t / 40.0)
    samples = 0.01 * swell * np.sin(2 * np.pi * 220.0 * t)
    _inside(cs.clip_start(samples, RATE), samples)


def test_channels_first_audio_reads_as_its_mix():
    mono = track(full(32), breakdown(32), full(64))
    assert cs.clip_start(np.stack([mono, mono]), RATE) == cs.clip_start(mono, RATE)


def test_channels_last_audio_reads_as_its_mix():
    mono = track(full(32), breakdown(32), full(64))
    assert cs.clip_start(np.stack([mono, mono], axis=1), RATE) == cs.clip_start(mono, RATE)


@pytest.mark.parametrize("silent", [True, False])
def test_the_drop_is_placed_within_half_a_second_wherever_it_falls(silent):
    for offset in (0.0, 0.1, 0.25, 0.4):
        quiet = np.zeros(int((32 + offset) * RATE)) if silent else breakdown(32 + offset)
        samples = track(full(32), quiet, full(64))
        answer = cs.clip_start(samples, RATE)
        assert answer.rule == cs.RULE_DROP
        assert answer.start == pytest.approx(49 + offset, abs=0.5)


def test_a_short_hit_inside_the_breakdown_is_not_the_drop():
    samples = track(full(32), breakdown(12), full(2), breakdown(18), full(64))
    answer = cs.clip_start(samples, RATE)
    assert answer.rule == cs.RULE_DROP
    assert answer.start == pytest.approx(49, abs=0.5)


def test_the_same_audio_gives_the_same_answer():
    rng = np.random.default_rng(987)
    samples = track(full(32), breakdown(32), full(64)) + 0.01 * rng.standard_normal(128 * RATE)
    assert cs.clip_start(samples, RATE) == cs.clip_start(samples.copy(), RATE)


def test_a_rate_that_is_not_positive_refuses():
    with pytest.raises(ValueError):
        cs.clip_start(np.zeros(10), 0)


_ESTIMATOR_WORDS = ("beat", "tempo", "bpm", "onset", "grid", "librosa", "madmom", "essentia")


def test_the_module_names_no_beat_or_tempo_estimator():
    tree = ast.parse(MODULE.read_text(encoding="utf-8"))
    named: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            named += [alias.name for alias in node.names]
            if isinstance(node, ast.ImportFrom) and node.module:
                named.append(node.module)
        elif isinstance(node, ast.Name):
            named.append(node.id)
        elif isinstance(node, ast.Attribute):
            named.append(node.attr)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            named.append(node.name)
    hits = sorted({n for n in named for w in _ESTIMATOR_WORDS if w in n.lower()})
    assert hits == []


def test_the_answer_carries_only_where_and_which_rule():
    assert [f for f in cs.ClipStart.__dataclass_fields__] == ["start", "length", "rule"]


def test_importing_and_running_it_loads_no_audio_library():
    code = (
        "import sys\n"
        "import cratekit.swipe.clip_start as c\n"
        "print('numpy' in sys.modules)\n"
        "import numpy as np\n"
        "c.clip_start(np.zeros(4000 * 40), 4000)\n"
        "print(sorted(m for m in ('librosa', 'madmom', 'essentia', 'aubio') if m in sys.modules))\n"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout.split("\n")
    assert out[0] == "False"
    assert out[1] == "[]"
