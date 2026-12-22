"""U263: the ffmpeg half of the one decoder, which needs no librosa.

Needs numpy and ffmpeg only; every file is generated here. The librosa half is
``tests/test_analysis_decode_librosa.py``.
"""

from __future__ import annotations

import os
import struct
import wave
from pathlib import Path

import pytest

from cratekit.analysis import decode, vocals
from cratekit.core import binaries
from tests._containers import NATIVE_RATE, encode_m4a, ffmpeg, pcm16, write_wav

np = pytest.importorskip("numpy")


def _wav_header(fmt: bytes, data: bytes, *, between: bytes = b"") -> bytes:
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + between
    body += b"data" + struct.pack("<I", 0xFFFFFFFF) + data
    return b"RIFF" + struct.pack("<I", 0xFFFFFFFF) + body


def _fmt(tag: int, channels: int, rate: int, bits: int, *, sub: int | None = None) -> bytes:
    block = channels * bits // 8
    plain = struct.pack("<HHIIHH", tag, channels, rate, rate * block, block, bits)
    if sub is None:
        return plain
    return plain + struct.pack("<HHI", 22, bits, 0) + struct.pack("<H", sub) + bytes(14)


def test_a_float_wav_on_a_pipe_is_read_to_its_end_in_whole_frames():
    samples = np.arange(7, dtype="<f4")  # three stereo frames and a stray sample
    blob = _wav_header(_fmt(3, 2, 48000, 32), samples.tobytes())
    channels, rate, data = decode._parse_float_wav(blob)
    assert (channels, rate) == (2, 48000)
    assert np.array_equal(np.frombuffer(data, dtype="<f4"), samples[:6])


def test_the_extensible_header_and_a_chunk_before_the_data_are_read():
    samples = np.linspace(-1, 1, 12, dtype="<f4")
    listing = b"LIST" + struct.pack("<I", 5) + b"INFOx" + b"\x00"  # odd size, padded
    blob = _wav_header(_fmt(0xFFFE, 6, 44100, 32, sub=3), samples.tobytes(), between=listing)
    channels, rate, data = decode._parse_float_wav(blob)
    assert (channels, rate) == (6, 44100)
    assert np.array_equal(np.frombuffer(data, dtype="<f4"), samples)


@pytest.mark.parametrize(
    "blob",
    [
        b"",
        b"RIFX" + bytes(8),
        _wav_header(_fmt(1, 2, 44100, 16), bytes(8)),  # integer PCM, not float
        _wav_header(_fmt(0xFFFE, 2, 44100, 32, sub=1), bytes(8)),
        b"RIFF" + struct.pack("<I", 4) + b"WAVE",  # no data chunk
    ],
    ids=["empty", "not-riff", "pcm", "extensible-pcm", "no-data"],
)
def test_a_header_that_is_not_32_bit_float_is_refused(blob):
    with pytest.raises(decode.DecodeFailed):
        decode._parse_float_wav(blob)


@pytest.mark.parametrize("channels", [1, 2, 6])
def test_a_lossless_m4a_decodes_to_the_pcm_it_was_made_from(tmp_path, channels):
    """ALAC is lossless, so the samples are the 16 bit PCM over 32768, bit for bit."""
    pcm = pcm16(1.37, channels=channels, seed=channels)
    alac = encode_m4a(tmp_path, write_wav(tmp_path / "source.wav", pcm), "alac")
    native, rate = decode._ffmpeg_samples(alac)
    expected = pcm.astype(np.float32) / np.float32(32768)
    assert rate == NATIVE_RATE
    assert native.dtype == np.float32
    if channels == 1:
        assert native.shape == (pcm.shape[0],)
        assert np.array_equal(native, expected[:, 0])
    else:
        assert native.shape == (channels, pcm.shape[0])
        assert np.array_equal(native, expected.T)


def test_a_path_with_a_colon_is_read_as_a_file(tmp_path, monkeypatch):
    """ffmpeg reads ``name:rest`` as a protocol, so the name takes a ``file:`` prefix."""
    pcm = pcm16(0.5)
    encode_m4a(tmp_path, write_wav(tmp_path / "source.wav", pcm), "alac", name="Artist: Title.m4a")
    monkeypatch.chdir(tmp_path)
    native, _rate = decode._ffmpeg_samples(Path("Artist: Title.m4a"))
    assert native.shape == (2, pcm.shape[0])


def test_a_truncated_m4a_fails_rather_than_yielding_the_part_before_the_damage(tmp_path):
    whole = encode_m4a(tmp_path, write_wav(tmp_path / "source.wav", pcm16(3.0)), "aac")
    cut = tmp_path / "cut.m4a"
    cut.write_bytes(whole.read_bytes()[: whole.stat().st_size // 2])
    with pytest.raises(decode.DecodeFailed):
        decode._ffmpeg_samples(cut)


@pytest.mark.parametrize("codec", ["aac", "alac"])
def test_an_m4a_damaged_in_the_middle_fails_rather_than_yielding_its_first_half(
    tmp_path, codec
):
    """With the damage mid audio, ffmpeg 6.1 under ``-xerror`` exits 0 with the part
    before it on the pipe; the error it reports fails the decode."""
    source = write_wav(tmp_path / "source.wav", pcm16(12.0))
    whole = tmp_path / f"whole-{codec}.m4a"
    extra = ["-b:a", "192k"] if codec == "aac" else []
    ffmpeg("-i", str(source), "-c:a", codec, *extra, "-movflags", "+faststart", str(whole))
    data = bytearray(whole.read_bytes())
    middle = len(data) // 2
    data[middle : middle + 2000] = bytes(2000)
    damaged = tmp_path / f"damaged-{codec}.m4a"
    damaged.write_bytes(bytes(data))
    with pytest.raises(decode.DecodeFailed):
        decode._ffmpeg_samples(damaged)


def test_an_m4a_with_its_index_first_cut_inside_a_packet_fails(tmp_path):
    """A whole index promising audio the file lacks fails at 95 percent; a cut on a
    packet boundary decodes short unsaid, a residual of U263."""
    source = write_wav(tmp_path / "source.wav", pcm16(12.0))
    whole = tmp_path / "whole.m4a"
    ffmpeg("-i", str(source), "-c:a", "aac", "-movflags", "+faststart", str(whole))
    cut = tmp_path / "cut.m4a"
    cut.write_bytes(whole.read_bytes()[: int(whole.stat().st_size * 0.95)])
    with pytest.raises(decode.DecodeFailed):
        decode._ffmpeg_samples(cut)


def test_the_first_audio_stream_is_the_one_decoded(tmp_path):
    first = pcm16(1.0, seed=1)
    second = pcm16(1.0, seed=2)
    a = write_wav(tmp_path / "a.wav", first)
    b = write_wav(tmp_path / "b.wav", second)
    both = tmp_path / "both.m4a"
    ffmpeg("-i", str(a), "-i", str(b), "-map", "0:a", "-map", "1:a", "-c:a", "alac", str(both))
    native, _rate = decode._ffmpeg_samples(both)
    assert np.array_equal(native, (first.astype(np.float32) / np.float32(32768)).T)


@pytest.mark.parametrize(
    "cover, kind",
    [
        (b"RIFF\x00\x00\x00\x00WEBPVP8 " + bytes(64), "jpeg"),  # WebP labelled JPEG
        (b"GIF89a" + bytes(64), "jpeg"),
        (b"\x89PNG\r\n\x1a\n" + b"\xff" * 64, "png"),  # a PNG cut short
    ],
    ids=["webp-as-jpeg", "gif-as-jpeg", "broken-png"],
)
def test_a_cover_ffmpeg_cannot_read_leaves_a_whole_track_decodable(tmp_path, cover, kind):
    """A cover ffmpeg cannot read is logged as an error while the audio comes out
    whole; the downloader embeds whatever a cover URL returned, so it is a tag."""
    from mutagen import mp4

    pcm = pcm16(1.0)
    alac = encode_m4a(tmp_path, write_wav(tmp_path / "source.wav", pcm), "alac")
    tagged = mp4.MP4(str(alac))
    form = mp4.MP4Cover.FORMAT_JPEG if kind == "jpeg" else mp4.MP4Cover.FORMAT_PNG
    tagged["covr"] = [mp4.MP4Cover(cover, imageformat=form)]
    tagged.save()
    native, _rate = decode._ffmpeg_samples(alac)
    assert np.array_equal(native, (pcm.astype(np.float32) / np.float32(32768)).T)


def test_a_cover_complaint_is_dropped_and_an_audio_complaint_is_kept():
    said = (
        "[mjpeg @ 0x55] bits 255 is invalid\n"
        "[png @ 0x56] chunk too big\n"
        "[aac @ 0x57] channel element 0.0 is not allocated\n"
    )
    assert decode._audio_faults(said) == "[aac @ 0x57] channel element 0.0 is not allocated"
    assert decode._audio_faults("[mjpeg @ 0x55] No JPEG data found in image\n") == ""


def test_the_first_audio_stream_is_taken_even_when_another_is_the_default(tmp_path):
    """Without the map ffmpeg picks the default stream, here the second."""
    first = pcm16(1.0, channels=1, seed=3)
    second = pcm16(1.0, channels=2, seed=4)
    a = write_wav(tmp_path / "a.wav", first)
    b = write_wav(tmp_path / "b.wav", second)
    both = tmp_path / "both.m4a"
    ffmpeg(
        "-i", str(a), "-i", str(b), "-map", "0:a", "-map", "1:a", "-c:a", "alac",
        "-disposition:a:0", "0", "-disposition:a:1", "default", str(both),
    )
    native, _rate = decode._ffmpeg_samples(both)
    assert native.shape == (first.shape[0],)
    assert np.array_equal(native, first[:, 0].astype(np.float32) / np.float32(32768))


def test_an_ffmpeg_that_exits_non_zero_saying_nothing_fails(tmp_path, monkeypatch):
    """An ffmpeg that wrote a valid stream and then failed in silence is not trusted."""
    samples = np.linspace(-0.5, 0.5, 64, dtype="<f4")
    stream = tmp_path / "stream.wav"
    stream.write_bytes(_wav_header(_fmt(3, 2, 44100, 32), samples.tobytes()))
    fake = tmp_path / "ffmpeg"
    fake.write_text(f"#!/bin/sh\ncat '{stream}'\nexit 1\n")
    fake.chmod(0o755)
    monkeypatch.setenv(binaries.env_var("ffmpeg"), str(fake))
    with pytest.raises(decode.DecodeFailed):
        decode._ffmpeg_samples(tmp_path / "track.m4a")
    fake.write_text(f"#!/bin/sh\ncat '{stream}'\nexit 0\n")
    native, rate = decode._ffmpeg_samples(tmp_path / "track.m4a")
    assert rate == 44100 and np.array_equal(native, samples.reshape(-1, 2).T)


def test_a_file_that_is_not_audio_fails(tmp_path):
    junk = tmp_path / "junk.m4a"
    junk.write_bytes(b"not an audio file at all" * 40)
    with pytest.raises(decode.DecodeFailed):
        decode._ffmpeg_samples(junk)


def test_no_ffmpeg_raises_the_missing_decoder_and_runs_nothing(tmp_path, monkeypatch):
    ran: list[object] = []
    monkeypatch.setattr(binaries, "find", lambda name: None)
    monkeypatch.setattr(decode.subprocess, "run", lambda *a, **k: ran.append(a))
    with pytest.raises(decode.DecoderMissing) as caught:
        decode._ffmpeg_samples(tmp_path / "track.m4a")
    assert "ffmpeg" in str(caught.value)
    assert ran == []


def test_the_decoder_is_found_where_every_other_binary_is(tmp_path, monkeypatch):
    """The decode obeys the person's ffmpeg override, as doctor's ``binary.ffmpeg`` does."""
    asked: list[str] = []
    monkeypatch.setattr(binaries, "find", lambda name: asked.append(name))
    with pytest.raises(decode.DecoderMissing):
        decode._ffmpeg_samples(tmp_path / "track.m4a")
    assert asked == ["ffmpeg"]


def test_the_decode_writes_no_file(tmp_path, monkeypatch):
    """Nothing is written by the decode, beside the track or in ffmpeg's temporary
    directory, which is pointed at an empty one and read after."""
    source = tmp_path / "in"
    source.mkdir()
    alac = encode_m4a(source, write_wav(source / "source.wav", pcm16(1.0)), "alac")
    scratch = tmp_path / "tmp"
    scratch.mkdir()
    monkeypatch.setenv("TMPDIR", str(scratch))
    before = sorted(os.listdir(source))
    decode._ffmpeg_samples(alac)
    assert sorted(os.listdir(source)) == before
    assert os.listdir(scratch) == []



def test_the_vocal_pass_names_the_missing_decoder(monkeypatch):
    def missing(path):
        raise decode.DecoderMissing("track.m4a needs ffmpeg to decode")

    monkeypatch.setattr(vocals, "_VOCAL_MODEL", object())
    monkeypatch.setattr(vocals, "_VOCAL_COLUMNS", (0, 1, 2))
    monkeypatch.setattr(vocals, "_VOCAL_FAILED", False)
    monkeypatch.setattr(vocals, "_DECODER", missing)
    scored = vocals.analyse({"path": "track.m4a", "terminal": None})
    assert scored["vocal_active"] is False
    assert scored["vocal_reason"] == vocals.REASON_NO_DECODER == "vocal-no-decoder"
    assert scored["voxlevel"] is None


#: The smallest float32 subnormal, whose half is a tie that rounds to zero.
_TINY = np.float32(1.401298464324817e-45)


def _bits(values) -> list[str]:
    return [f"{int(v):08x}" for v in np.asarray(values, dtype=np.float32).view(np.uint32)]


@pytest.mark.parametrize("zero_after", [False, True], ids=["0.10-0.11", "1.0"])
def test_the_half_sum_of_two_channels_rounds_once_like_float64(zero_after):
    """Every value that is not a zero is the correctly rounded half sum, taken in
    float64 and rounded once; overflow, where float64 differs, is pinned below."""
    rng = np.random.default_rng(264)
    frames = 200_003  # odd, so no length is a power of two
    raw = np.frombuffer(rng.integers(0, 2**32, 2 * frames, dtype=np.uint32).tobytes(), "<f4")
    raw = raw.reshape(frames, 2)
    raw = raw[np.isfinite(raw).all(axis=1)]
    uniform = rng.uniform(-1, 1, (frames, 2)).astype(np.float32)
    stereo = np.concatenate([raw, uniform]).T  # channels first, a transposed view
    exact = stereo[0].astype(np.float64) + stereo[1]
    with np.errstate(over="ignore"):
        expected = (exact / 2).astype(np.float32)
        overflows = ~np.isfinite(exact.astype(np.float32))
    kept = stereo.copy()
    got = decode._mean_of_two(stereo, zero_after=zero_after)
    assert got.dtype == np.float32 and got.shape == (stereo.shape[1],)
    compared = (expected != 0) & ~overflows
    assert compared.sum() > 390_000
    assert np.array_equal(got[compared].view(np.uint32), expected[compared].view(np.uint32))
    assert np.array_equal(kept.view(np.uint32), stereo.view(np.uint32))  # the buffer is untouched


@pytest.mark.parametrize(
    ("left", "right", "before_1_0", "on_1_0"),
    [
        # numpy's add reduction starts from plus zero, so both minus zero is plus.
        (-0.0, -0.0, "00000000", "00000000"),
        (0.0, -0.0, "00000000", "00000000"),
        (-0.0, 0.0, "00000000", "00000000"),
        (0.5, -0.5, "00000000", "00000000"),
        # A half sum of minus the smallest subnormal is minus zero; librosa 1.0's is plus.
        (-_TINY, 0.0, "80000000", "00000000"),
        (-0.0, -_TINY, "80000000", "00000000"),
        (_TINY, -0.0, "00000000", "00000000"),
        # Three halves of the smallest subnormal is a tie, to the even two.
        (3 * _TINY, 0.0, "00000002", "00000002"),
        (-3 * _TINY, -0.0, "80000002", "80000002"),
        # An overflow past float32's largest, as librosa's reduction, refused after.
        (3e38, 3e38, "7f800000", "7f800000"),
        (-3e38, -3e38, "ff800000", "ff800000"),
    ],
)
def test_a_zero_takes_the_sign_each_measured_release_gives_it(left, right, before_1_0, on_1_0):
    """The sign of a zero and an overflow are where mixes differ; the bits were read
    from ``librosa.to_mono`` before 1.0 and on 1.0.0."""
    stereo = np.array([[left], [right]], dtype=np.float32)
    assert _bits(decode._mean_of_two(stereo, zero_after=False)) == [before_1_0]
    assert _bits(decode._mean_of_two(stereo, zero_after=True)) == [on_1_0]


@pytest.mark.parametrize(
    ("version", "rule"),
    [
        ("0.10.2", False),
        ("0.10.2.post1", False),
        ("0.11.0", False),
        ("1.0.0", True),
        ("1.0.1", None),
        ("1.0.0rc0", None),
        ("0.11.0rc1", None),
        ("1.1.0", None),
        ("2.0.0", None),
        ("0.12.0.dev0", None),
        ("0.9.2", None),
        ("", None),
    ],
)
def test_only_a_measured_release_takes_the_one_add(version, rule):
    """A release not measured, a patch or a pre release, is mixed by its own ``to_mono``."""
    assert decode._measured_zero_rule(version) is rule


class _Centred:
    """A librosa stand in and the decoder's seams, recording what ``centred`` asks of each (U344)."""

    def __init__(self, monkeypatch, *, length, opens=True):
        import sys
        import types

        self.loads: list[tuple] = []
        self.ffmpeg = 0
        stand_in = types.ModuleType("librosa")

        def get_duration(*, path):
            if isinstance(length, Exception):
                raise length
            return length

        stand_in.get_duration = get_duration
        monkeypatch.setitem(sys.modules, "librosa", stand_in)

        def load(path, rate, *, offset=0.0, duration=None):
            self.loads.append((path, rate, offset, duration))
            return "loaded", rate

        def asked(path):
            if isinstance(opens, Exception):
                raise opens
            return opens

        def ffmpeg_samples(path):
            self.ffmpeg += 1
            return np.arange(3000, dtype=np.float32)[None, :], 10  # 300 s at 10 Hz

        monkeypatch.setattr(decode, "load", load)
        monkeypatch.setattr(decode, "libsndfile_opens", asked)
        monkeypatch.setattr(decode, "_ffmpeg_samples", ffmpeg_samples)
        monkeypatch.setattr(decode, "_mono_at", lambda librosa, window, nr, r: window)


@pytest.mark.parametrize(
    ("length", "opens", "offset"),
    [
        pytest.param(300.0, True, 90.0, id="the-centre-of-a-file-is-one-windowed-load"),
        pytest.param(100.0, True, 0.0, id="shorter-than-the-window-reads-from-its-top"),
        pytest.param(RuntimeError("no length"), True, 0.0, id="a-failed-length-opens"),
        pytest.param(RuntimeError("no length"), RuntimeError("no soundfile"), 0.0, id="not-asked"),
    ],
)
def test_a_file_libsndfile_reads_is_one_windowed_load(monkeypatch, length, opens, offset):
    """Centred on the file's length where it is known, and read from the top where not."""
    seen = _Centred(monkeypatch, length=length, opens=opens)
    assert decode.centred("a.flac", 22050, 120.0) == ("loaded", 22050)
    assert seen.loads == [("a.flac", 22050, offset, 120.0)]
    assert seen.ffmpeg == 0


def test_a_file_only_ffmpeg_reads_is_decoded_once_and_its_centre_cut(monkeypatch):
    seen = _Centred(monkeypatch, length=RuntimeError("no length"), opens=False)
    window, rate = decode.centred("a.m4a", 22050, 120.0)
    assert rate == 22050
    assert seen.ffmpeg == 1 and seen.loads == []
    assert np.array_equal(np.asarray(window).ravel(), np.arange(900, 2100, dtype=np.float32))


# ── One digest of the decoded audio (U1198) ──────────────────────────────────
def _encoded(tmp_path, name: str, pcm, *extra: str) -> Path:
    source = write_wav(tmp_path / f"{name}.source.wav", pcm)
    out = tmp_path / name
    ffmpeg("-i", str(source), *extra, str(out))
    return out


def test_one_audio_has_one_digest_whatever_its_container_compression_and_tags(tmp_path):
    from cratekit.core import tags

    pcm = pcm16(1.0)
    fast = _encoded(tmp_path, "fast.flac", pcm, "-compression_level", "0")
    small = _encoded(tmp_path, "small.flac", pcm, "-compression_level", "12")
    assert tags.write_tags(small, {"title": "Sun Path", "artist": "Aurora Bloom"})
    alac = _encoded(tmp_path, "one.m4a", pcm, "-c:a", "alac")
    assert fast.read_bytes() != small.read_bytes()
    assert len({decode.pcm_digest(path) for path in (fast, small, alac)}) == 1


def test_another_sample_rate_or_channel_count_is_another_digest(tmp_path):
    pcm = pcm16(1.0)
    whole = _encoded(tmp_path, "whole.flac", pcm)
    off = pcm.copy()
    off[-1, 1] += 1
    sample = _encoded(tmp_path, "sample.flac", off)
    # The same sample values under another header: only the rate differs.
    rate = _encoded(tmp_path, "rate.flac", pcm, "-af", "asetrate=48000")
    mono = _encoded(tmp_path, "mono.flac", pcm.reshape(-1, 1))
    assert len({decode.pcm_digest(path) for path in (whole, sample, rate, mono)}) == 4


def test_a_24_bit_difference_below_16_bits_is_another_digest(tmp_path):
    """The digest is not taken at ffmpeg's own 16 bit default."""
    loud = _encoded(tmp_path, "a.flac", pcm16(1.0), "-sample_fmt", "s32")
    off = tmp_path / "b.flac"
    ffmpeg("-i", str(loud), "-af", "volume=0.999999:precision=double",
           "-sample_fmt", "s32", str(off))
    assert decode.pcm_digest(loud) != decode.pcm_digest(off)


#: The two refusals a damaged two second FLAC may bring, one per release (U1207):
#: ffmpeg 9.0.2 complains and exits 183, ffmpeg 6.1 drops the frame unsaid.
_DAMAGE_REFUSED = r"could not decode the file|its header declares 2\.000 s"


def test_a_flac_with_a_frame_ffmpeg_drops_unsaid_has_no_digest(tmp_path):
    """ffmpeg 6.1 exits 0 and says nothing over a zeroed stretch of a FLAC, so
    only the length its header declares shows it; ffmpeg 9.0.2 complains and
    exits 183, so the decode is refused before the lengths are compared. The
    stand in decoder below holds the length check on every release."""
    out = tmp_path / "whole.flac"
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=2", str(out))
    assert decode.pcm_digest(out)
    data = bytearray(out.read_bytes())
    middle = len(data) // 2
    data[middle : middle + 2000] = bytes(2000)
    damaged = tmp_path / "damaged.flac"
    damaged.write_bytes(bytes(data))
    with pytest.raises(decode.DecodeFailed, match=_DAMAGE_REFUSED):
        decode.pcm_digest(damaged)


def test_one_dropped_flac_frame_is_enough(tmp_path):
    """Far under a tenth of a second: where ffmpeg says nothing, as 6.1 does, only a
    header counting samples can show it."""
    out = tmp_path / "whole.flac"
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-frame_size", "576", str(out))
    assert decode.pcm_digest(out)
    data = bytearray(out.read_bytes())
    middle = len(data) // 2
    data[middle : middle + 40] = bytes(40)
    damaged = tmp_path / "damaged.flac"
    damaged.write_bytes(bytes(data))
    with pytest.raises(decode.DecodeFailed, match=_DAMAGE_REFUSED):
        decode.pcm_digest(damaged)


@pytest.mark.parametrize("ending", ["echo 'invalid residual' >&2", "exit 1"])
def test_a_whole_length_with_a_complaint_or_a_failing_exit_has_no_digest(
    tmp_path, monkeypatch, ending
):
    source = write_wav(tmp_path / "source.wav", pcm16(0.2))
    whole = tmp_path / "whole.wav"
    ffmpeg("-i", str(source), "-c:a", "pcm_s32le", "-bitexact", str(whole))
    script = f"cat '{whole}'; {ending}"
    monkeypatch.setattr(decode, "_command", lambda _path, _codec: ["sh", "-c", script])
    with pytest.raises(decode.DecodeFailed, match="could not decode the file"):
        decode.pcm_digest(source)


def test_a_file_cut_short_or_holding_no_sample_has_no_digest(tmp_path):
    whole = _encoded(tmp_path, "whole.flac", pcm16(2.0))
    cut = tmp_path / "cut.flac"
    cut.write_bytes(whole.read_bytes()[: whole.stat().st_size // 2])
    empty = tmp_path / "empty.wav"
    with wave.open(str(empty), "wb") as handle:
        handle.setparams((2, 2, NATIVE_RATE, 0, "NONE", ""))
    for path in (cut, empty):
        with pytest.raises(decode.DecodeFailed):
            decode.pcm_digest(path)


@pytest.mark.parametrize("codec", ["aac", "alac"])
def test_a_whole_m4a_has_a_digest_though_its_header_counts_padding(tmp_path, codec):
    source = write_wav(tmp_path / "source.wav", pcm16(1.5))
    assert decode.pcm_digest(encode_m4a(tmp_path, source, codec))


def test_a_decode_that_never_ends_is_killed_and_has_no_digest(tmp_path, monkeypatch):
    whole = _encoded(tmp_path, "whole.flac", pcm16(1.0))
    monkeypatch.setattr(decode, "_command", lambda _path, _codec: ["sleep", "30"])
    monkeypatch.setattr(decode, "DECODE_TIMEOUT_SECONDS", 0.05)
    with pytest.raises(decode.DecodeFailed, match="could not decode"):
        decode.pcm_digest(whole)


@pytest.mark.parametrize(("suffix", "short"), [("wav", 0.01), ("flac", 0.01), ("m4a", 0.3)])
def test_a_decode_shorter_than_its_header_has_no_digest(tmp_path, monkeypatch, suffix, short):
    """A counted header is held to the sample, a padded one to a tenth of a second.

    The decoder is a stand in that ends early and says nothing, so the check is
    reached whatever the installed ffmpeg says of a damaged file (U1207)."""
    source = write_wav(tmp_path / "source.wav", pcm16(1.0))
    if suffix == "m4a":
        source = encode_m4a(tmp_path, source, "aac")
    elif suffix == "flac":
        source = _encoded(tmp_path, "source.flac", pcm16(1.0))
    less = tmp_path / "less.out"
    ffmpeg("-i", str(write_wav(tmp_path / "less.wav", pcm16(1.0 - short))),
           "-c:a", "pcm_s32le", "-bitexact", "-f", "wav", str(less))
    monkeypatch.setattr(decode, "_command", lambda _path, _codec: ["cat", str(less)])
    with pytest.raises(decode.DecodeFailed, match="its header declares"):
        decode.pcm_digest(source)
