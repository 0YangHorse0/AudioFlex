"""Loudness (LUFS, ITU-R BS.1770-4) and peak measurement.

A vectorized implementation: matches pyloudnorm but is many times faster (pyloudnorm
loops over every 400 ms block in Python), and loudness is measured on every edit.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pyloudnorm as pyln
from scipy.signal import sosfilt, tf2sos

CHANNEL_GAINS = (1.0, 1.0, 1.0, 1.41, 1.41)


@lru_cache(maxsize=8)
def _k_weighting(sr: int) -> np.ndarray:
    """K-weighting filter coefficients for this sample rate (taken from pyloudnorm)."""
    sos = [tf2sos(f.b * f.passband_gain, f.a) for f in pyln.Meter(sr)._filters.values()]
    return np.vstack(sos)


def block_powers(audio: np.ndarray, sr: int, block_s: float = 0.4, step_s: float = 0.1) -> np.ndarray:
    """Channel-weighted power of the K-filtered signal in 400 ms blocks with a 100 ms step."""
    n = audio.shape[1]
    if n < int(block_s * sr):
        return np.empty(0)
    y = sosfilt(_k_weighting(sr).astype(np.float32), audio.astype(np.float32, copy=False), axis=1)
    y *= y
    num = int(np.round((n / sr - block_s) / step_s)) + 1
    seg = step_s * sr
    per_block = int(round(block_s / step_s))
    if float(seg).is_integer():
        # sums over 100 ms segments (float64 for precision); a block = 4 adjacent segments
        seg = int(seg)
        sums = np.add.reduceat(y, np.arange(0, n, seg), axis=1, dtype=np.float64)
        need = num + per_block - 1
        if sums.shape[1] < need:
            sums = np.pad(sums, ((0, 0), (0, need - sums.shape[1])))
        c = np.concatenate([np.zeros((sums.shape[0], 1)), np.cumsum(sums, axis=1)], axis=1)
        z = (c[:, per_block:per_block + num] - c[:, :num]) / (block_s * sr)
    else:  # non-integer step in samples: generic path via a cumulative sum
        csum = np.concatenate([np.zeros((audio.shape[0], 1)), np.cumsum(y, axis=1, dtype=np.float64)], axis=1)
        j = np.arange(num)
        lo = (block_s * j * (step_s / block_s) * sr).astype(np.int64)
        hi = np.minimum((block_s * (j * (step_s / block_s) + 1) * sr).astype(np.int64), n)
        z = (csum[:, hi] - csum[:, lo]) / (block_s * sr)
    g = np.array([CHANNEL_GAINS[min(i, 4)] for i in range(audio.shape[0])])[:, None]
    return (g * z).sum(axis=0)


def lufs_from_powers(p: np.ndarray) -> float:
    if p.size == 0:
        return float("-inf")
    with np.errstate(divide="ignore"):
        lj = -0.691 + 10 * np.log10(p)
    p1 = p[lj > -70.0]
    if p1.size == 0:
        return float("-inf")
    rel = -0.691 + 10 * np.log10(p1.mean()) - 10.0
    p2 = p[(lj > -70.0) & (lj > rel)]
    return float(-0.691 + 10 * np.log10(p2.mean())) if p2.size else float("-inf")


def measure_lufs(audio: np.ndarray, sr: int) -> float:
    """Integrated loudness. -inf for silence or signals shorter than 400 ms."""
    return lufs_from_powers(block_powers(audio, sr))


def peak_db(audio: np.ndarray) -> float:
    p = float(np.max(np.abs(audio))) if audio.size else 0.0
    return 20 * np.log10(p) if p > 0 else float("-inf")


def gain_to_target(audio: np.ndarray, sr: int, target_lufs: float) -> float:
    """Gain in dB needed to reach target_lufs (0 for silence)."""
    cur = measure_lufs(audio, sr)
    return 0.0 if not np.isfinite(cur) else target_lufs - cur
