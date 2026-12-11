"""Compressor and limiter."""
from __future__ import annotations

import numpy as np
from pedalboard import Compressor, Plugin
from scipy.ndimage import minimum_filter1d, uniform_filter1d


def build_compressor(cfg: dict) -> Plugin:
    return Compressor(
        threshold_db=cfg.get("threshold_db", -18.0),
        ratio=cfg.get("ratio", 2.0),
        attack_ms=cfg.get("attack_ms", 15.0),
        release_ms=cfg.get("release_ms", 150.0),
    )


def limit(audio: np.ndarray, sr: int, ceiling_db: float = -1.0, lookahead_ms: float = 8.0) -> np.ndarray:
    """Look-ahead peak limiter with linked channels. Peaks are guaranteed ≤ ceiling_db.

    Required gain per sample = min(1, ceiling/|peak|). A running minimum over a window L
    followed by a moving average over L ramps the gain down *before* each peak and never
    exceeds the required value (each averaged value ≤ the requirement at the center).
    """
    ceiling = 10 ** (ceiling_db / 20)
    peak = np.max(np.abs(audio), axis=0)
    need = np.minimum(1.0, ceiling / np.maximum(peak, 1e-12))
    if need.min() >= 1.0:
        return audio
    L = max(3, int(sr * lookahead_ms / 1000) | 1)  # odd window length
    gain = uniform_filter1d(minimum_filter1d(need, L, mode="nearest"), L, mode="nearest")
    gain = np.minimum(gain, need)  # guard against rounding error
    return (audio * gain.astype(np.float32)).astype(np.float32)
