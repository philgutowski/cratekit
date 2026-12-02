"""Where a track's swipe clip starts: its first breakdown, played into the drop (U987).

Decision 6 on the swipe app's idea (#1148): the clip is found from the audio
alone, about fifteen seconds before the drop that ends the first breakdown and
thirty after it (U1049; ten and twenty before). Where no breakdown is found it is the loudest 45 seconds
of the middle, and a track no longer than a clip is the whole track.

THE METHOD: half second frames, each frame's power from its spectrum with the
low end weighted up, in decibels, smoothed. A breakdown is where the kick and
the bass leave, so the low weighted curve falls well below the track's full
level; the drop is where they come back. The intro ends where the curve first
holds near full, so a quiet opening is never read as the breakdown.

IT MEASURES ENERGY AND NOTHING ELSE. No tempo, no beat positions, no onset
envelope and nothing grid like is computed or returned, and nothing is
written anywhere: :func:`clip_start` is a pure function of the samples and
their rate, and the same audio gives the same answer on every run. Decoding
stays outside it, in ``analysis.decode``.

Layer: modules. numpy is imported inside the function, so a slim install can
import this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

#: The clip's length, in seconds: fifteen before the drop, thirty after (U1049,
#: raised from decision 6's thirty). A clip cut shorter before is kept until recut.
CLIP_SECONDS = 45.0
#: How far before the drop the clip starts, so the listener hears the breakdown end.
LEAD_SECONDS = 15.0

#: One frame of the energy curve. Long enough that a single kick or snare does
#: not make or break a frame, short enough to place the drop within a second.
FRAME_SECONDS = 0.5
#: The low end's upper edge: the kick and the bass live below it.
LOW_CUTOFF_HZ = 150.0
#: How much more a unit of power below the cutoff counts than one above it, so
#: the curve follows the kick and bass rather than pads and hats.
LOW_WEIGHT = 4.0
#: The moving average over the frames, so a fill or a gap between kicks is not a dip.
SMOOTH_SECONDS = 2.0
#: The power a silent frame is floored at before its decibels are taken.
POWER_FLOOR = 1e-12

#: The percentile of the curve taken as the track's full level: high, so the
#: full sections set it, and not the maximum, so one peak does not.
FULL_PERCENTILE = 90.0
#: How far below full a frame may sit and still count as full.
FULL_DB = 6.0
#: How long the curve must hold near full to count, both for the intro's end
#: and for the drop, so a riser's peak inside a breakdown is not the drop.
HOLD_SECONDS = 4.0
#: How far below full the curve sits in a breakdown: well under the full band,
#: since the kick and bass are gone.
DIP_DB = 9.0
#: How long a dip must last to be a breakdown rather than a short drop out.
DIP_MIN_SECONDS = 8.0

#: The stretch the fallback's loudest window lies wholly inside, as fractions
#: of the track: the middle, away from the intro and the outro.
LOUDEST_FROM = 0.30
LOUDEST_TO = 0.70
#: How far, in decibel frames (a window's summed level), a later window must
#: rise above an earlier one to be the loudest. Windows equal in the audio sum
#: to bits that differ by platform, since the convolution rounds differently on
#: each, so an exact maximum let a later window win on one platform and not on
#: another (U1016). Rounding sits near 1e-11 here, far under this. Real
#: windows can sit closer than this too, and the earlier one then wins, but a
#: thousandth of a decibel frame over a sixty frame window is far below
#: anything a listener hears.
LOUDEST_TIE_DB = 1e-3

#: The rules an answer names, so a listener can judge the detector by rule.
RULE_DROP = "drop"
RULE_LOUDEST = "loudest"
RULE_WHOLE = "whole"
RULES: tuple[str, ...] = (RULE_DROP, RULE_LOUDEST, RULE_WHOLE)


@dataclass(frozen=True)
class ClipStart:
    """Where a track's clip starts and how long it runs, in seconds, and which rule chose it."""

    start: float
    length: float
    rule: str


def _mono(samples: Any) -> Any:
    import numpy as np

    y = np.asarray(samples, dtype=np.float64)
    if y.ndim == 2 and y.shape[0] > y.shape[1]:
        # Channels last, as soundfile returns them: fewer channels than samples.
        y = y.T
    if y.ndim > 1:
        # Channels first, as ``librosa.load(mono=False)`` returns them.
        y = y.mean(axis=0)
    return np.nan_to_num(y.reshape(-1))


def _frame_levels(samples: Any, rate: int) -> Any:
    """The low weighted energy of each frame, in decibels, unsmoothed."""
    import numpy as np

    y = _mono(samples)
    hop = max(1, int(round(FRAME_SECONDS * rate)))
    count = y.size // hop
    if count == 0:
        return np.zeros(0)
    frames = y[: count * hop].reshape(count, hop)
    spectrum = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    freqs = np.fft.rfftfreq(hop, d=1.0 / rate)
    weights = np.where(freqs < LOW_CUTOFF_HZ, LOW_WEIGHT, 1.0)
    power = (spectrum * weights).sum(axis=1) / hop
    return 10.0 * np.log10(np.maximum(power, POWER_FLOOR))


def _smoothed(level: Any) -> Any:
    import numpy as np

    width = max(1, int(round(SMOOTH_SECONDS / FRAME_SECONDS)))
    left = width // 2
    padded = np.pad(level, (left, width - 1 - left), mode="edge")
    return np.convolve(padded, np.ones(width) / width, mode="valid")


def _runs(mask: Any) -> list[tuple[int, int]]:
    """Each run of true frames, as (first, past last)."""
    runs: list[tuple[int, int]] = []
    first = None
    for index, value in enumerate(mask):
        if value and first is None:
            first = index
        elif not value and first is not None:
            runs.append((first, index))
            first = None
    if first is not None:
        runs.append((first, len(mask)))
    return runs


def _held(runs: list[tuple[int, int]], frames: int, total: int, after: int) -> int | None:
    """The first frame of the first run starting at or after ``after`` that lasts
    ``frames``, or that reaches the track's end."""
    for first, past in runs:
        if first >= after and (past - first >= frames or past == total):
            return first
    return None


def energy_curve(samples: Any, rate: int) -> Any:
    """The smoothed, low weighted energy of each frame, in decibels."""
    return _smoothed(_frame_levels(samples, rate))


def _drop_frame(level: Any) -> int | None:
    """The frame the first breakdown's drop lands on, or None when there is none.

    Found on the smoothed curve, then placed on the unsmoothed one: the
    smoothing lags a deep rise by up to its width, so the drop steps back to
    the first frame of the rise that is already near full.
    """
    import numpy as np

    curve = _smoothed(level)
    total = len(curve)
    full = float(np.percentile(curve, FULL_PERCENTILE))
    hold = int(round(HOLD_SECONDS / FRAME_SECONDS))
    dip_min = int(round(DIP_MIN_SECONDS / FRAME_SECONDS))
    full_runs = _runs(curve >= full - FULL_DB)
    intro_end = _held(full_runs, hold, total, 0)
    if intro_end is None:
        return None
    for first, past in _runs(curve < full - DIP_DB):
        if first < intro_end or past - first < dip_min:
            continue
        drop = _held(full_runs, hold, total, past)
        if drop is None:
            return None
        while drop > 0 and level[drop - 1] >= full - FULL_DB:
            drop -= 1
        return drop
    return None


def _loudest_start(curve: Any, duration: float) -> float:
    """The start, in seconds, of the loudest clip lying wholly in the middle.

    A track too short for a clip to fit between the two fractions starts at
    the first of them. Windows within :data:`LOUDEST_TIE_DB` of the loudest
    count as equal and the first of them wins, so the answer is the same on
    every platform however the last bits of the sums round.
    """
    import numpy as np

    width = int(round(CLIP_SECONDS / FRAME_SECONDS))
    lowest = int(np.ceil(LOUDEST_FROM * duration / FRAME_SECONDS))
    highest = int(np.floor((LOUDEST_TO * duration - CLIP_SECONDS) / FRAME_SECONDS))
    last = len(curve) - width
    highest = min(max(highest, lowest), last)
    lowest = min(lowest, highest)
    sums = np.convolve(curve, np.ones(width), mode="valid")[lowest : highest + 1]
    loudest = float(sums.max())
    best = lowest + int(np.flatnonzero(sums >= loudest - LOUDEST_TIE_DB)[0])
    return best * FRAME_SECONDS


def _clamped(start: float, duration: float) -> float:
    return float(min(max(start, 0.0), duration - CLIP_SECONDS))


def clip_start(samples: Any, rate: int) -> ClipStart:
    """Where the swipe clip of these samples starts, how long it runs, and the rule.

    ``samples`` are mono, or channels first; ``rate`` is their rate in hertz.
    """
    if rate <= 0:
        raise ValueError(f"a sample rate is a positive number of hertz, not {rate!r}")
    y = _mono(samples)
    duration = y.size / float(rate)
    if duration <= CLIP_SECONDS:
        return ClipStart(start=0.0, length=duration, rule=RULE_WHOLE)
    level = _frame_levels(y, rate)
    drop = _drop_frame(level)
    if drop is not None:
        start = _clamped(drop * FRAME_SECONDS - LEAD_SECONDS, duration)
        return ClipStart(start=start, length=CLIP_SECONDS, rule=RULE_DROP)
    start = _clamped(_loudest_start(_smoothed(level), duration), duration)
    return ClipStart(start=start, length=CLIP_SECONDS, rule=RULE_LOUDEST)


__all__ = [
    "CLIP_SECONDS",
    "ClipStart",
    "LEAD_SECONDS",
    "RULES",
    "RULE_DROP",
    "RULE_LOUDEST",
    "RULE_WHOLE",
    "clip_start",
    "energy_curve",
]
