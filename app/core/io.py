"""Audio loading and saving. Internal format: float32, shape (channels, samples).

WAV, FLAC, OGG, MP3 and AIFF go through pedalboard. M4A, AAC, Opus and WMA go through
PyAV, which bundles the FFmpeg libraries, so nothing has to be installed separately.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from pedalboard.io import AudioFile

NATIVE_READ = {".wav", ".flac", ".ogg", ".mp3", ".aiff", ".aif"}
NATIVE_WRITE = {".wav", ".flac", ".ogg", ".mp3"}
SUPPORTED_EXT = NATIVE_READ | {".m4a", ".aac", ".opus", ".wma"}

DEFAULT_QUALITY = {".mp3": "320 kbps", ".ogg": "256 kbps"}
AV_CODEC = {".m4a": "aac", ".aac": "aac", ".opus": "libopus", ".wma": "wmav2"}
AV_BITRATE = 256_000


def load_audio(path: str | Path) -> tuple[np.ndarray, int]:
    """Returns (audio[ch, n] float32, sample_rate)."""
    path = Path(path)
    if path.suffix.lower() in NATIVE_READ:
        try:
            with AudioFile(str(path)) as f:
                return f.read(f.frames).astype(np.float32), int(f.samplerate)
        except Exception:  # noqa: BLE001 — e.g. a mislabeled file: let FFmpeg have a go
            pass
    return _av_load(path)


def save_audio(path: str | Path, audio: np.ndarray, sr: int, *, quality: str | float | None = None) -> None:
    """Saves wav/flac/ogg/mp3 with pedalboard, m4a/aac/opus/wma with PyAV."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXT or ext in (".aiff", ".aif"):
        raise ValueError(f"Unsupported output format: {ext or '(no extension)'}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if ext in NATIVE_WRITE:
        q = quality if quality is not None else DEFAULT_QUALITY.get(ext)
        kwargs = {"quality": q} if q is not None else {}
        with AudioFile(str(path), "w", sr, audio.shape[0], **kwargs) as f:
            f.write(audio.astype(np.float32))
        return
    _av_save(path, audio, sr, AV_CODEC[ext])


def _av_load(path: Path) -> tuple[np.ndarray, int]:
    import av

    chunks, sr = [], None
    with av.open(str(path)) as container:
        stream = next((s for s in container.streams if s.type == "audio"), None)
        if stream is None:
            raise ValueError("the file has no audio track")
        resampler = av.AudioResampler(format="fltp")  # planar float, keeps the layout and rate
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                sr = out.sample_rate
                chunks.append(out.to_ndarray())
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray())
    if not chunks or sr is None:
        raise ValueError("the file contains no audio")
    return np.ascontiguousarray(np.concatenate(chunks, axis=1), dtype=np.float32), int(sr)


def _av_save(path: Path, audio: np.ndarray, sr: int, codec: str) -> None:
    import av

    channels = audio.shape[0]
    if codec == "libopus" and channels > 2:
        audio, channels = audio[:2], 2
    layout = {1: "mono", 2: "stereo"}.get(channels) or av.AudioLayout(channels).name
    rates = av.Codec(codec, "w").audio_rates  # e.g. Opus takes only 8/12/16/24/48 kHz
    rate = sr if not rates or sr in rates else min(rates, key=lambda r: (r < sr, abs(r - sr)))
    with av.open(str(path), "w") as container:
        stream = container.add_stream(codec, rate=rate, layout=layout)
        stream.bit_rate = AV_BITRATE
        resampler = av.AudioResampler(format=stream.codec_context.format.name, layout=layout, rate=rate,
                                      frame_size=stream.codec_context.frame_size or None)
        x = np.ascontiguousarray(np.clip(audio, -1, 1), dtype=np.float32)
        step = 1 << 16
        for start in range(0, x.shape[1], step):
            frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(x[:, start:start + step]), format="fltp",
                                               layout=layout)
            frame.sample_rate = sr
            for out in resampler.resample(frame):
                container.mux(stream.encode(out))
        for out in resampler.resample(None):
            container.mux(stream.encode(out))
        container.mux(stream.encode(None))
