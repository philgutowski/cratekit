"""How a track sounds, as the vocal network already describes it to itself (U1203).

The network the ``vocals`` extra carries ends in one layer that turns 2,048
numbers into its answers. Those numbers are what it made of the sound, whatever
the question, and its wrapper throws them away. :func:`vector` keeps them: it
reads what reaches that last layer, over a few windows spread through the
track, and averages them into one vector. No network is trained and none is
added; the model, its loader and its decoder are :mod:`cratekit.analysis.vocals`'.

A track that gives no vector has a reason, one of that module's, never a vector
of zeros. Layer: modules. It reads one audio file and writes nothing.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import numpy as np

from cratekit.analysis import vocals
from cratekit.analysis.vocal import MIN_CHUNK_SAMPLES, MODEL_SAMPLE_RATE

#: The windows heard of each track, spread evenly from its start to its end, so
#: a long track costs the network what a short one does.
WINDOWS = 6
WINDOW_SAMPLES = MODEL_SAMPLE_RATE * 10

#: What made a vector. A cache keeps it beside each one and reads no other's, so
#: changing the network, the layer or the windows above changes this too.
RECIPE = "cnn14-decision-max/last-hidden/6x10s/1"

#: The network's last layer, by the name its own code gives it.
LAST_LAYER = "fc_audioset"


def windows(samples: Any) -> list[np.ndarray]:
    """At most :data:`WINDOWS` even windows of ``samples``, whole when it is shorter
    than they are together, and padded to the shortest piece the network takes."""
    signal = np.asarray(samples, dtype=np.float32).reshape(-1)
    if signal.size <= WINDOWS * WINDOW_SAMPLES:
        pieces = [
            signal[start : start + WINDOW_SAMPLES]
            for start in range(0, max(signal.size, 1), WINDOW_SAMPLES)
        ]
    else:
        last = signal.size - WINDOW_SAMPLES
        pieces = [
            signal[start : start + WINDOW_SAMPLES]
            for start in (index * last // (WINDOWS - 1) for index in range(WINDOWS))
        ]
    return [
        np.pad(piece, (0, MIN_CHUNK_SAMPLES - piece.size))
        if piece.size < MIN_CHUNK_SAMPLES
        else piece
        for piece in pieces
    ]


@contextmanager
def _listening(model: Any) -> Iterator[list[np.ndarray]]:
    """Every array that reaches the network's last layer while this is open."""
    heard: list[np.ndarray] = []
    layer = getattr(getattr(model, "model", None), LAST_LAYER, None)
    if layer is None:
        raise ValueError(f"the vocal model has no {LAST_LAYER} layer to read before")

    def keep(_layer: Any, inputs: Any) -> None:
        heard.append(np.array(inputs[0].detach().cpu().numpy(), dtype=np.float64))

    handle = layer.register_forward_pre_hook(keep)
    try:
        yield heard
    finally:
        handle.remove()


def vector(model: Any, samples: Any) -> np.ndarray:
    """The mean of the network's last hidden layer over the track's windows."""
    with _listening(model) as heard:
        for piece in windows(samples):
            model.inference(piece[None, :])
    if not heard:
        raise ValueError("the vocal model answered without reaching its last layer")
    rows = np.concatenate([one.reshape(-1, one.shape[-1]) for one in heard], axis=0)
    mean = rows.mean(axis=0)
    if not np.isfinite(mean).all():
        raise ValueError("the vocal model gave a number that is not one")
    return mean


def hear(path: Any) -> tuple[np.ndarray | None, str]:
    """One file's vector, or None and why there is none, a reason of
    :mod:`cratekit.analysis.vocals`. The size is asked before anything is loaded."""
    from cratekit.analysis.decode import DecoderMissing

    if vocals.is_oversize(path):
        return None, vocals.REASON_AUDIO_TOO_LARGE
    model = vocals._load()
    if model is None:
        return None, vocals.REASON_MODEL_UNAVAILABLE
    try:
        samples = vocals._decode(path)
    except DecoderMissing:
        return None, vocals.REASON_NO_DECODER
    if samples is None:
        return None, vocals.REASON_AUDIO_UNDECODABLE
    try:
        return vector(model, samples), ""
    except Exception:  # noqa: BLE001 - one file's failure is its reason, never the run's
        return None, vocals.REASON_INFERENCE_FAILED


__all__ = ["RECIPE", "WINDOWS", "WINDOW_SAMPLES", "hear", "vector", "windows"]
