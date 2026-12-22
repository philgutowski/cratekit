"""Which librosa release the separation's percussive mask follows (U1175).

Apart from ``tests/test_analysis_separation.py``, which skips whole where the
analysis extra is absent, so this runs on every install.
"""

from __future__ import annotations

import pytest

from cratekit.analysis import separation


@pytest.mark.parametrize(
    ("version", "complement"),
    [("0.10.2.post1", False), ("0.11.0", False), ("1.0.0", False), ("1.0.1", True),
     ("1.0.2rc1", True), ("1.1", True), ("2", True), ("dev", True)],
)
def test_the_percussive_mask_follows_the_installed_release(version, complement):
    """U1175: librosa 1.0.1 takes a margin of one's percussive mask as the
    harmonic mask's complement, one bit off a second softmask."""
    assert separation.complements_the_percussive_mask(version) is complement

