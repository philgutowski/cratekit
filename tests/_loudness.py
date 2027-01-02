"""What ffmpeg prints for one measure pass of ``crate master`` (U1253), for the stand-ins.

The shape is a real run's: ebur128's figure so far on every frame, on stdout, and
on stderr its summary at one decimal, then astats' peak and its counts.
"""

from __future__ import annotations

from cratekit.modules.tools.mastering import CommandResult

_FRAME = (
    "frame:{n:<4} pts:{pts:<7} pts_time:{seconds:g}\n"
    "lavfi.r128.M=-18.100\nlavfi.r128.S=-18.200\n"
    "lavfi.r128.I={loudness:.3f}\nlavfi.r128.LRA={spread:.3f}\n"
    "lavfi.r128.LRA.low=-22.000\nlavfi.r128.LRA.high=-17.000\n"
)
_SUMMARY = (
    "[Parsed_ebur128_0 @ 0x2] Summary:\n\n"
    "  Integrated loudness:\n    I:         {loudness:5.1f} LUFS\n    Threshold: -30.0 LUFS\n\n"
    "  Loudness range:\n    LRA:       {spread:5.1f} LU\n    Threshold: -40.0 LUFS\n"
    "    LRA low:   -22.0 LUFS\n    LRA high:  -17.0 LUFS\n"
    "[Parsed_astats_4 @ 0x1] Overall\n[Parsed_astats_4 @ 0x1] Peak level dB: {peak}\n"
    "[Parsed_astats_4 @ 0x1] Number of NaNs: 0.000000\n"
    "[Parsed_astats_4 @ 0x1] Number of Infs: 0.000000\n"
)


def measured(loudness: float, spread: float, peak: float | str) -> CommandResult:
    """One whole report: an opening frame, 3 LU quieter so far, and the last."""
    frames = (
        _FRAME.format(n=0, pts=0, seconds=0, loudness=loudness - 3.0, spread=0.0),
        _FRAME.format(n=1, pts=4410, seconds=0.1, loudness=loudness, spread=spread),
    )
    told = f"{peak:.6f}" if isinstance(peak, float) else peak
    return CommandResult(
        returncode=0, stdout="".join(frames),
        stderr=_SUMMARY.format(loudness=loudness, spread=spread, peak=told),
    )
