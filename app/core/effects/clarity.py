"""Clarity: makes a mix sound more defined and present (amount 0..1).

Three parts, all scaled by `amount`:
  - a gentle cut of the low-mid "mud" region around 300 Hz (up to −3 dB),
  - a broad presence lift around 3.5 kHz (up to +3 dB),
  - a high-frequency exciter: soft-saturated harmonics of the content above 2.5 kHz,
    high-passed so that only the newly added brightness is mixed in.
"""
from __future__ import annotations

import numpy as np
from pedalboard import Pedalboard, PeakFilter
from scipy.signal import butter, sosfilt


def clarity(audio: np.ndarray, sr: int, amount: float) -> np.ndarray:
    if amount <= 0:
        return audio
    amount = float(min(amount, 1.0))
    x = Pedalboard([PeakFilter(300, -3.0 * amount, 0.8), PeakFilter(3500, 3.0 * amount, 0.7)])(audio, sr)

    top = min(2500.0, sr / 2 * 0.8)
    high = sosfilt(butter(2, top, "highpass", fs=sr, output="sos"), x, axis=1)
    drive = 4.0
    harm = np.tanh(high * drive) / drive - high  # only the added harmonics
    harm = sosfilt(butter(2, min(5000.0, sr / 2 * 0.9), "highpass", fs=sr, output="sos"), harm, axis=1)
    return (x + np.float32(1.5 * amount) * harm.astype(np.float32)).astype(np.float32)
