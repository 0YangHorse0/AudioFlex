"""QtMultimedia player with instant A/B switching (original / processed)."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QTimer, Signal
from PySide6.QtMultimedia import QAudio, QAudioFormat, QAudioSink, QMediaDevices
from scipy.signal import resample_poly


@dataclass(frozen=True)
class PlaybackConfig:
    """A format the audio device actually supports."""
    rate: int
    channels: int
    int16: bool

    def qformat(self) -> QAudioFormat:
        f = QAudioFormat()
        f.setSampleRate(self.rate)
        f.setChannelCount(self.channels)
        f.setSampleFormat(QAudioFormat.SampleFormat.Int16 if self.int16 else QAudioFormat.SampleFormat.Float)
        return f


def pick_config(sr: int, channels: int) -> PlaybackConfig:
    """Picks a device format (call from the main thread). If the track's sample rate is not
    supported (e.g. 96 kHz), plays at the device's native rate with resampling."""
    dev = QMediaDevices.defaultAudioOutput()
    ch = min(channels, 2)
    for rate in (sr, dev.preferredFormat().sampleRate() or 48000):
        for int16 in (False, True):
            cfg = PlaybackConfig(rate, ch, int16)
            if dev.isFormatSupported(cfg.qformat()):
                return cfg
    return PlaybackConfig(dev.preferredFormat().sampleRate() or 48000, ch, True)


def to_pcm(audio: np.ndarray, sr: int, cfg: PlaybackConfig) -> bytes:
    """audio[ch, n] float32 → bytes for the device. Safe to call from a background thread."""
    x = audio
    if x.shape[0] > cfg.channels:  # multichannel → stereo / mono
        x = x[: cfg.channels] if cfg.channels == 2 else x.mean(axis=0, keepdims=True)
    elif x.shape[0] < cfg.channels:
        x = np.repeat(x, cfg.channels, axis=0)
    if cfg.rate != sr:
        fr = Fraction(cfg.rate, sr).limit_denominator(1000)
        x = resample_poly(x, fr.numerator, fr.denominator, axis=1).astype(np.float32)
    inter = np.ascontiguousarray(x.T)
    if cfg.int16:
        return (np.clip(inter, -1, 1) * 32767).astype(np.int16).tobytes()
    return inter.astype(np.float32, copy=False).tobytes()


class Player(QObject):
    positionChanged = Signal(float)  # seconds
    stateChanged = Signal(bool)      # playing or not

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data: dict[str, QByteArray] = {}
        self._gain = {"A": 1.0, "B": 1.0}
        self._source = "B"
        self._cfg: PlaybackConfig | None = None
        self._sink: QAudioSink | None = None
        self._buf: QBuffer | None = None
        self._start_sec = 0.0
        self._duration = 0.0
        self._timer = QTimer(self, interval=33, timeout=self._tick)

    # --- data
    def load(self, cfg: PlaybackConfig, duration: float) -> None:
        self.stop()
        self._data.clear()
        self._cfg, self._duration = cfg, duration

    def set_pcm(self, key: str, pcm: bytes) -> None:
        """key: 'A' = original, 'B' = processed. If this source is playing now,
        playback continues seamlessly from the same position."""
        playing, pos = self.is_playing(), self.position()
        self._data[key] = QByteArray(pcm)
        if playing and key == self._source:
            self.play(pos)

    def set_gains(self, a: float, b: float) -> None:
        """Per-source volume 0..1 (for loudness-matched A/B comparison)."""
        self._gain = {"A": float(np.clip(a, 0, 1)), "B": float(np.clip(b, 0, 1))}
        if self._sink is not None:
            self._sink.setVolume(self._gain[self._source])

    @property
    def source(self) -> str:
        return self._source

    @property
    def duration(self) -> float:
        return self._duration

    def set_source(self, key: str) -> None:
        if key == self._source:
            return
        playing, pos = self.is_playing(), self.position()
        self._source = key
        if playing and key in self._data:
            self.play(pos)
        elif playing:
            self.pause()

    # --- transport
    def play(self, start: float | None = None) -> None:
        data = self._data.get(self._source)
        if data is None or self._cfg is None:
            return
        start = self.position() if start is None else start
        if start >= self._duration - 0.05:
            start = 0.0
        self._teardown()
        fmt = self._cfg.qformat()
        self._buf = QBuffer(self)
        self._buf.setData(data)  # QByteArray is shared, not copied
        self._buf.open(QIODevice.OpenModeFlag.ReadOnly)
        self._buf.seek(int(start * self._cfg.rate) * fmt.bytesPerFrame())
        self._start_sec = start
        self._sink = QAudioSink(QMediaDevices.defaultAudioOutput(), fmt, self)
        self._sink.setBufferSize(int(self._cfg.rate * 0.12) * fmt.bytesPerFrame())  # ~120 ms: snappy A/B switching
        self._sink.setVolume(self._gain[self._source])
        self._sink.stateChanged.connect(self._on_state)
        self._sink.start(self._buf)
        self._timer.start()
        self.stateChanged.emit(True)

    def pause(self) -> None:
        pos = self.position()
        self._teardown()
        self._start_sec = pos
        self.stateChanged.emit(False)
        self.positionChanged.emit(pos)

    def stop(self) -> None:
        self._teardown()
        self._start_sec = 0.0
        self.stateChanged.emit(False)
        self.positionChanged.emit(0.0)

    def seek(self, sec: float) -> None:
        sec = float(np.clip(sec, 0, self._duration))
        if self.is_playing():
            self.play(sec)
        else:
            self._start_sec = sec
            self.positionChanged.emit(sec)

    def is_playing(self) -> bool:
        return self._sink is not None

    def position(self) -> float:
        if self._sink is None:
            return self._start_sec
        return min(self._duration, self._start_sec + self._sink.processedUSecs() / 1e6)

    # --- internals
    def _teardown(self) -> None:
        self._timer.stop()
        if self._sink is not None:
            self._sink.stateChanged.disconnect(self._on_state)
            self._sink.stop()
            self._sink.deleteLater()
            self._sink = None
        if self._buf is not None:
            self._buf.close()
            self._buf.deleteLater()
            self._buf = None

    def _tick(self) -> None:
        self.positionChanged.emit(self.position())

    def _on_state(self, state) -> None:
        # Idle also happens on a brief buffer underrun (while the CPU is busy processing),
        # so only stop if playback really reached the end of the data.
        if state == QAudio.State.IdleState and self._buf is not None and self._buf.atEnd():
            self.stop()
