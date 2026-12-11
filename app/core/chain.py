"""Processing chain: restoration → EQ → clarity → compressor → stereo/bass → loudness → limiter.

Engine caches intermediate results: if only the loudness changed, noise reduction and
EQ are not recomputed. This is what keeps live tweaking fast.
"""
from __future__ import annotations

import json

import numpy as np
from pedalboard import Pedalboard

from .effects.clarity import clarity
from .effects.denoise import declick, remove_hum, spectral_denoise
from .effects.dynamics import build_compressor, limit
from .effects.eq import apply_cuts, build_eq
from .effects.stereo import bass_enhance, stereo_width
from .loudness import gain_to_target

RESTORE_KEYS = ("declick", "hum_hz", "denoise")
TONE_KEYS = ("eq", "clarity", "compressor", "bass_enhance", "stereo_width")


def _key(preset: dict, keys: tuple[str, ...]) -> str:
    return json.dumps({k: preset.get(k) for k in keys}, sort_keys=True, default=str)


def restore(x: np.ndarray, sr: int, preset: dict) -> np.ndarray:
    if preset.get("declick"):
        x = declick(x)
    if preset.get("hum_hz"):
        x = remove_hum(x, sr, float(preset["hum_hz"]))
    if preset.get("denoise"):
        dn = preset["denoise"]
        x = spectral_denoise(x, sr, dn.get("strength", 0.6), dn.get("noise_region"))
    return x


def tone(x: np.ndarray, sr: int, preset: dict) -> np.ndarray:
    eq = preset.get("eq") or {}
    if eq.get("highpass") or eq.get("lowpass"):
        x = apply_cuts(x, sr, eq.get("highpass"), eq.get("lowpass"))
    if eq.get("bands"):
        x = Pedalboard(build_eq(eq))(x, sr)
    if preset.get("clarity"):
        x = clarity(x, sr, float(preset["clarity"]))
    if preset.get("compressor"):
        x = Pedalboard([build_compressor(preset["compressor"])])(x, sr)
    if preset.get("bass_enhance"):
        x = bass_enhance(x, sr, float(preset["bass_enhance"]))
    if preset.get("stereo_width") not in (None, 1.0):
        x = stereo_width(x, float(preset["stereo_width"]))
    return x


def finalize(x: np.ndarray, sr: int, preset: dict) -> np.ndarray:
    """Loudness + limiter. The limiter shaves peaks and lowers LUFS slightly, so we
    iterate: gain → limit → correct (up to 4 passes, 0.1 dB tolerance)."""
    ceiling = (preset.get("limiter") or {}).get("ceiling_db")
    target = (preset.get("loudness") or {}).get("target_lufs")
    y = x
    if target is not None:
        total = 0.0
        for _ in range(4):
            g = gain_to_target(y, sr, target)
            total += g
            y = x * np.float32(10 ** (total / 20))
            if ceiling is not None:
                y = limit(y, sr, ceiling)
            if abs(g) < 0.1:
                break
    elif ceiling is not None:
        y = limit(y, sr, ceiling)
    return np.clip(y, -1.0, 1.0).astype(np.float32)


class Engine:
    """Processes one track, caching each stage. Not thread-safe: call from one thread only."""

    def __init__(self, audio: np.ndarray, sr: int):
        self.audio = audio.astype(np.float32, copy=False)
        self.sr = sr
        self._restored: tuple[str, np.ndarray] | None = None
        self._toned: tuple[str, np.ndarray] | None = None

    def process(self, preset: dict) -> np.ndarray:
        rk = _key(preset, RESTORE_KEYS)
        if self._restored is None or self._restored[0] != rk:
            self._restored = (rk, restore(self.audio, self.sr, preset))
            self._toned = None
        tk = rk + _key(preset, TONE_KEYS)
        if self._toned is None or self._toned[0] != tk:
            self._toned = (tk, tone(self._restored[1], self.sr, preset))
        return finalize(self._toned[1], self.sr, preset)


def process(audio: np.ndarray, sr: int, preset: dict) -> np.ndarray:
    """One-shot processing (CLI, tests). Returns a new array (channels, samples)."""
    return Engine(audio, sr).process(preset)
