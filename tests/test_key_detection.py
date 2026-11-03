"""The title key's method, U160: known keys in, the Camelot they name out.

Real librosa over synthetic chords, because the seam under test is the chroma,
the blocks and the profiles together. What the method scores against
rekordbox's Key column is measured on the library by
``scripts/head_agreement.py``, and only there.
"""

from __future__ import annotations

from pathlib import Path

import pytest

librosa = pytest.importorskip("librosa")
np = pytest.importorskip("numpy")
soundfile = pytest.importorskip("soundfile")

from cratekit.analysis import agreement, detect  # noqa: E402

RATE = detect.MEASURE_RATE
SEMITONE = 2 ** (1 / 12)
C4 = 261.63


def _triad(tonic: int, minor: bool, *, seconds: float = 8.0) -> np.ndarray:
    t = np.arange(int(RATE * seconds)) / RATE
    tone = np.zeros_like(t, dtype=np.float32)
    for step in (0, 3 if minor else 4, 7):
        hz = C4 * SEMITONE ** (tonic + step)
        for octave in (0.5, 1.0, 2.0):
            tone += (0.1 * np.sin(2 * np.pi * hz * octave * t)).astype(np.float32)
    return tone


def _key_of_samples(samples: np.ndarray) -> str | None:
    chroma = librosa.feature.chroma_cqt(y=librosa.effects.harmonic(samples, margin=4), sr=RATE)
    return detect.key_of(detect.key_profile(chroma))


def _clicks(tempo: float, *, seconds: float = 24.0) -> np.ndarray:
    samples = np.zeros(int(RATE * seconds), dtype=np.float32)
    period = int(round(60.0 * RATE / tempo))
    for start in range(0, samples.size - 200, period):
        samples[start : start + 200] += 0.8 * np.hanning(200).astype(np.float32)
    return samples


def _write(path: Path, samples: np.ndarray) -> Path:
    soundfile.write(str(path), samples, RATE, subtype="PCM_16")
    return path


@pytest.mark.parametrize("tonic", range(12))
def test_every_major_key_is_named(tonic):
    expected = detect._KEY_TO_CAMELOT[f"{detect._PITCHES[tonic]} major"]
    assert _key_of_samples(_triad(tonic, minor=False)) == expected


@pytest.mark.parametrize("tonic", range(12))
def test_every_minor_key_is_named(tonic):
    expected = detect._KEY_TO_CAMELOT[f"{detect._PITCHES[tonic]} minor"]
    assert _key_of_samples(_triad(tonic, minor=True)) == expected


def test_a_relative_major_and_minor_are_told_apart():
    assert _key_of_samples(_triad(0, minor=False)) == "8B"
    assert _key_of_samples(_triad(9, minor=True)) == "8A"


def test_a_long_section_in_another_key_does_not_take_the_track():
    """Two thirds in A minor, a third in F sharp major, keyed by A minor."""
    dominant = _triad(9, minor=True, seconds=32.0)
    other = _triad(6, minor=False, seconds=16.0)
    assert _key_of_samples(np.concatenate([dominant, other])) == "8A"


def test_blocks_are_compressed_after_averaging_not_before():
    """Frames that flicker inside a block count by their mean, the form measured."""
    size = detect._KEY_BLOCK_FRAMES
    chroma = np.zeros((12, size * 4))
    chroma[0, : size][::2] = 1.0
    profile = detect.key_profile(chroma)
    assert profile[0] == pytest.approx(np.log1p(detect._KEY_COMPRESSION * 0.5) / 4)


def test_a_loud_block_cannot_outvote_three_quiet_ones():
    size = detect._KEY_BLOCK_FRAMES
    chroma = np.zeros((12, size * 4))
    chroma[0, : size] = 1.0
    chroma[7, size :] = 0.1
    profile = detect.key_profile(chroma)
    assert profile[7] > profile[0]


def test_silence_is_keyless(tmp_path):
    path = _write(tmp_path / "silence.wav", np.zeros(RATE * 8, dtype=np.float32))
    assert detect.analyse_file(path) is None


def test_white_noise_is_keyless_rather_than_a_guess(tmp_path):
    noise = np.random.default_rng(1).normal(0, 0.1, RATE * 16).astype(np.float32)
    path = _write(tmp_path / "noise.wav", noise + _clicks(124.0, seconds=16.0))
    assert detect.analyse_file(path) is None


def test_a_chord_clears_the_contrast_floor_that_noise_does_not():
    chroma = librosa.feature.chroma_cqt(y=_triad(9, minor=True), sr=RATE)
    assert detect.key_contrast(chroma) > detect._KEY_CONTRAST_FLOOR
    assert detect.key_contrast(np.ones((12, 40))) < detect._KEY_CONTRAST_FLOOR
    assert detect.key_contrast(np.zeros((12, 40))) == 0.0


def test_a_chord_buried_in_noise_keeps_its_key():
    """The floor stays under a low contrast track, and a real one measured 0.31."""
    noise = np.random.default_rng(3).normal(0, 2.0, RATE * 8).astype(np.float32)
    samples = _triad(9, minor=True) + noise
    chroma = librosa.feature.chroma_cqt(y=librosa.effects.harmonic(samples, margin=4), sr=RATE)
    contrast = detect.key_contrast(chroma)
    assert detect._KEY_CONTRAST_FLOOR < contrast < 1.0
    assert detect.key_of(detect.key_profile(chroma)) == "8A"


def test_a_file_the_decoder_cannot_read_keeps_its_terminal(tmp_path):
    path = tmp_path / "broken.flac"
    path.write_bytes(b"not audio")
    found = detect.analyse_file(path)
    assert found is not None and found["terminal"] == detect.TERMINAL_UNDECODABLE


def test_the_report_separates_equal_one_step_and_far():
    row = lambda name, scale: agreement.HeadRow(  # noqa: E731
        identifier=name,
        filename=name,
        stored_hundredths=12650,
        scale_name=scale,
        folder_path=None,
    )
    heads = {"same": ("08A", 126), "near": ("09A", 126), "relative": ("08B", 126), "wide": ("02A", 126)}
    rows = [row(name, "8A") for name in heads]
    found = agreement.compare(rows, head_of=lambda r: heads[r.identifier])
    assert found.key[agreement.KEY_EQUAL] == 1
    assert found.key[agreement.KEY_DIFFERS] == 3
    assert found.as_dict()["key_distance"] == {agreement.KEY_ONE_STEP: 2, agreement.KEY_FAR: 1}
    text = agreement.format_report(found, title="t")
    assert "key one step: 2" in text and "key far: 1" in text


def test_the_recorded_distance_sums_to_the_recorded_differs():
    recorded = detect.head_agreement()
    assert sum(recorded["key_distance"].values()) == recorded["key"]["differs"]
