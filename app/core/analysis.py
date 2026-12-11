"""Data for the plots and meters. Computed on the background thread."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .loudness import measure_lufs, peak_db


@dataclass
class Analysis:
    lufs: float
    peak: float
    env_t: np.ndarray      # time, s
    env_lo: np.ndarray
    env_hi: np.ndarray
    spec_f: np.ndarray     # Hz
    spec_db: np.ndarray


def envelope(audio: np.ndarray, sr: int, points: int = 2400):
    """Min/max envelope of the mono mix, for fast drawing of long tracks."""
    mono = audio.mean(axis=0)
    step = max(1, mono.size // points)
    m = mono[: (mono.size // step) * step].reshape(-1, step)
    return np.arange(m.shape[0]) * step / sr, m.min(axis=1), m.max(axis=1)


def spectrum(audio: np.ndarray, sr: int, nfft: int = 8192, frames: int = 160):
    """Average spectrum over evenly spaced frames (faster than Welch over the whole
    track and visually identical)."""
    mono = audio.mean(axis=0)
    if mono.size < nfft:
        mono = np.pad(mono, (0, nfft - mono.size))
    starts = np.linspace(0, mono.size - nfft, min(frames, max(1, mono.size // (nfft // 2)))).astype(np.int64)
    win = np.hanning(nfft).astype(np.float32)
    seg = mono[starts[:, None] + np.arange(nfft)] * win
    power = (np.abs(np.fft.rfft(seg, axis=1)) ** 2).mean(axis=0) / (win ** 2).sum() / sr * 2
    f = np.fft.rfftfreq(nfft, 1 / sr)
    keep = f >= 20
    f, db = f[keep], 10 * np.log10(power[keep] + 1e-15)
    # smooth on a log grid (~1/12 octave): a readable curve instead of "grass"
    grid = np.geomspace(20, min(20000, sr / 2), 400)
    edges = np.sqrt(grid[:-1] * grid[1:])
    idx = np.searchsorted(f, edges)
    out = np.array([db[a:b].mean() if b > a else np.interp(g, f, db)
                    for a, b, g in zip(np.r_[0, idx], np.r_[idx, f.size], grid)])
    return grid, out


def analyze(audio: np.ndarray, sr: int) -> Analysis:
    t, lo, hi = envelope(audio, sr)
    f, db = spectrum(audio, sr)
    return Analysis(measure_lufs(audio, sr), peak_db(audio), t, lo, hi, f, db)
