"""Stereo width (mid/side) and bass enhancer."""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt


def stereo_width(audio: np.ndarray, width: float) -> np.ndarray:
    """width: 1.0 = unchanged, 0 = mono, >1 = wider. Mono files are left alone."""
    if audio.shape[0] != 2 or width == 1.0:
        return audio
    mid = (audio[0] + audio[1]) / 2
    side = (audio[0] - audio[1]) / 2 * width
    return np.stack([mid + side, mid - side]).astype(np.float32)


def bass_enhance(audio: np.ndarray, sr: int, amount: float, crossover_hz: float = 120.0) -> np.ndarray:
    """Adds harmonics to the low end (soft saturation): amount 0..1.

    Bass in music is essentially mono, so harmonics are computed from the channel sum
    and added to both channels: twice as fast, and the low end stays centered.
    """
    if amount <= 0:
        return audio
    mono = audio.mean(axis=0, dtype=np.float32)
    low = sosfilt(butter(4, crossover_hz, btype="low", fs=sr, output="sos"), mono)
    harm = np.tanh(low * 3.0) - low  # only the added harmonics
    harm = sosfilt(butter(2, crossover_hz * 4, btype="low", fs=sr, output="sos"), harm)
    return (audio + np.float32(amount) * harm.astype(np.float32)).astype(np.float32)
