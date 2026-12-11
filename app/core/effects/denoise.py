"""Noise reduction, mains hum removal and click removal."""
from __future__ import annotations

import numpy as np
import scipy.fft as sfft
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import uniform_filter
from scipy.signal import get_window, iirnotch, medfilt, sosfilt, tf2sos


def quietest_segment(audio: np.ndarray, sr: int, seconds: float = 0.5) -> np.ndarray:
    """The quietest stretch of the track, used to estimate the noise profile."""
    n = min(int(seconds * sr), audio.shape[1])
    hop = max(1, n // 2)
    mono = audio.mean(axis=0)
    best, best_rms = 0, np.inf
    for i in range(0, max(1, audio.shape[1] - n + 1), hop):
        rms = float(np.sqrt(np.mean(mono[i:i + n] ** 2)))
        if rms < best_rms:
            best, best_rms = i, rms
    return audio[:, best:best + n]


def _stft_db(x: np.ndarray, win: np.ndarray, hop: int) -> np.ndarray:
    n = win.size
    if x.size < n:
        x = np.pad(x, (0, n - x.size))
    frames = sliding_window_view(x, n)[::hop]
    return 20 * np.log10(np.abs(sfft.rfft(frames * win, axis=1, workers=-1)) + 1e-10)


def _gate_channel(x: np.ndarray, noise: np.ndarray, strength: float, n_fft: int, n_std: float) -> np.ndarray:
    """Spectral gate: bins below the noise threshold (mean + n_std·σ of the noise sample)
    are attenuated; the mask is smoothed over time and frequency to avoid musical noise."""
    hop = n_fft // 4
    win = get_window("hann", n_fft).astype(np.float32)
    nd = _stft_db(noise.astype(np.float32), win, hop)
    thresh = (nd.mean(axis=0) + n_std * nd.std(axis=0)).astype(np.float32)

    total = x.size + 2 * n_fft
    total += (-total) % hop
    xp = np.zeros(total, np.float32)
    xp[n_fft:n_fft + x.size] = x
    frames = sliding_window_view(xp, n_fft)[::hop]
    nframes = frames.shape[0]
    k = n_fft // hop
    out = np.zeros((nframes + k - 1, hop), np.float32)
    wsum = np.zeros_like(out)
    w2 = (win * win).reshape(k, hop)
    ctx, batch = 3, 4096  # context frames around each batch, for smoothing the mask over time
    for a in range(0, nframes, batch):
        b = min(a + batch, nframes)
        a0, b0 = max(0, a - ctx), min(nframes, b + ctx)
        spec = sfft.rfft(frames[a0:b0] * win, axis=1, workers=-1)
        mask = (20 * np.log10(np.abs(spec) + 1e-10) > thresh).astype(np.float32)
        mask = uniform_filter(mask, size=(5, 9), mode="nearest")
        spec *= 1.0 - strength * (1.0 - mask)
        y = (sfft.irfft(spec, n=n_fft, axis=1, workers=-1).astype(np.float32) * win)[a - a0:a - a0 + (b - a)]
        y = y.reshape(b - a, k, hop)
        for j in range(k):  # overlap-add: part j of frame i lands in segment i+j
            out[a + j:b + j] += y[:, j]
            wsum[a + j:b + j] += w2[j]
    res = (out / np.maximum(wsum, 1e-6)).ravel()
    return res[n_fft:n_fft + x.size]


def spectral_denoise(audio: np.ndarray, sr: int, strength: float = 0.6,
                     noise_region: tuple[float, float] | None = None, n_std: float = 1.5) -> np.ndarray:
    """Spectral noise reduction.

    strength 0..1: how much to attenuate the noise. The noise profile comes from
    noise_region (seconds, e.g. the silence before the music starts) or, if not given,
    from the quietest stretch. Without a noise sample the music itself would count as
    noise and sustained notes would be cut.
    """
    if noise_region:
        a, b = (int(t * sr) for t in noise_region)
        noise = audio[:, a:b]
    else:
        noise = quietest_segment(audio, sr)
    n_fft = 2048 if sr <= 48000 else 4096
    strength = float(np.clip(strength, 0, 1))
    return np.stack([_gate_channel(audio[c], noise[c], strength, n_fft, n_std)
                     for c in range(audio.shape[0])]).astype(np.float32)


def remove_hum(audio: np.ndarray, sr: int, mains_hz: float = 50.0, harmonics: int = 4, q: float = 30.0) -> np.ndarray:
    """Narrow notch filters at 50/60 Hz and harmonics (one cascade, one pass over the signal)."""
    sections = []
    for k in range(1, harmonics + 1):
        f = mains_hz * k
        if f >= sr / 2 * 0.95:
            break
        b, a = iirnotch(f, q, fs=sr)
        sections.append(tf2sos(b, a))
    if not sections:
        return audio
    return sosfilt(np.vstack(sections), audio, axis=1).astype(np.float32)


def declick(audio: np.ndarray, threshold: float = 6.0, window: int = 5) -> np.ndarray:
    """Replaces outliers (clicks) with the local median. threshold: how many times the
    typical (MAD) deviation a sample must exceed to count as a click."""
    out = audio.copy()
    for ch in range(out.shape[0]):
        x = out[ch]
        med = medfilt(x, window)
        diff = np.abs(x - med)
        mad = np.median(diff) + 1e-9
        bad = diff > threshold * mad * 1.4826 + 0.02  # the absolute floor protects quiet passages
        x[bad] = med[bad]
    return out
