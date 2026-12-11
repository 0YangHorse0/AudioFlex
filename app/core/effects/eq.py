"""Equalizer: high/low cuts (Butterworth, 24 dB/oct) and parametric bands."""
from __future__ import annotations

import numpy as np
from pedalboard import HighShelfFilter, LowShelfFilter, PeakFilter, Plugin
from scipy.signal import butter, sosfilt


def apply_cuts(audio: np.ndarray, sr: int, highpass: float | None, lowpass: float | None, order: int = 4) -> np.ndarray:
    """High-pass / low-pass cuts. pedalboard's built-in filters are 1st order (6 dB/oct), too gentle for music."""
    x = audio
    if highpass:
        x = sosfilt(butter(order, highpass, "highpass", fs=sr, output="sos"), x, axis=1)
    if lowpass and lowpass < sr / 2:
        x = sosfilt(butter(order, lowpass, "lowpass", fs=sr, output="sos"), x, axis=1)
    return x.astype(np.float32)


def build_eq(cfg: dict) -> list[Plugin]:
    """Parametric bands only: [{type: peak|lowshelf|highshelf, freq, gain_db, q}]."""
    plugins: list[Plugin] = []
    for b in cfg.get("bands", []):
        kind, f, g = b.get("type", "peak"), b["freq"], b["gain_db"]
        q = b.get("q", 1.0)
        if kind == "peak":
            plugins.append(PeakFilter(f, g, q))
        elif kind == "lowshelf":
            plugins.append(LowShelfFilter(f, g, q))
        elif kind == "highshelf":
            plugins.append(HighShelfFilter(f, g, q))
        else:
            raise ValueError(f"Unknown EQ band type: {kind}")
    return plugins
