"""Background processing thread. "Latest request wins": while a job runs, new edits do
not queue up; only the most recent one runs next. Everything heavy (loading, processing,
analysis, preparing audio for the player) happens here, not in the window."""
from __future__ import annotations

import threading
import traceback
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QThread, Signal

from ..core.analysis import Analysis, analyze
from ..core.chain import Engine
from ..core.io import load_audio
from .player import PlaybackConfig, to_pcm


@dataclass
class Loaded:
    path: Path
    audio: np.ndarray
    sr: int
    analysis: Analysis


@dataclass
class Processed:
    gen: int
    audio: np.ndarray
    analysis: Analysis
    pcm: bytes | None


class Worker(QThread):
    loaded = Signal(object)          # Loaded
    processed = Signal(object)       # Processed
    failed = Signal(str, str)        # title, error text
    busyChanged = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cond = threading.Condition()
        self._load: Path | None = None
        self._job: tuple[int, dict] | None = None
        self._quit = False
        self._engine: Engine | None = None
        self._cfg: PlaybackConfig | None = None

    # --- called from the main thread
    def request_load(self, path: Path) -> None:
        with self._cond:
            self._load, self._job = path, None
            self._cond.notify()

    def request_process(self, gen: int, preset: dict) -> None:
        with self._cond:
            self._job = (gen, preset)
            self._cond.notify()

    def set_playback(self, cfg: PlaybackConfig) -> None:
        with self._cond:
            self._cfg = cfg

    def stop(self) -> None:
        with self._cond:
            self._quit = True
            self._cond.notify()
        self.wait(15000)

    # --- thread body
    def run(self) -> None:
        while True:
            with self._cond:
                while not (self._quit or self._load or self._job):
                    self._cond.wait()
                if self._quit:
                    return
                load, job = self._load, self._job
                self._load = None
                if load is None:
                    self._job = None
                cfg = self._cfg
            self.busyChanged.emit(True)
            try:
                if load is not None:
                    self._do_load(load)
                else:
                    self._do_process(*job, cfg)
            finally:
                with self._cond:
                    idle = not (self._load or self._job)
                if idle:
                    self.busyChanged.emit(False)

    def _do_load(self, path: Path) -> None:
        try:
            audio, sr = load_audio(path)
            if audio.shape[1] == 0:
                raise ValueError("the file contains no audio")
            self._engine = Engine(audio, sr)
            self.loaded.emit(Loaded(path, audio, sr, analyze(audio, sr)))
        except Exception as e:
            self._engine = None
            traceback.print_exc()
            self.failed.emit("Could not open the file", f"{path.name}\n\n{e}")

    def _do_process(self, gen: int, preset: dict, cfg: PlaybackConfig | None) -> None:
        if self._engine is None:
            return
        try:
            out = self._engine.process(preset)
            pcm = to_pcm(out, self._engine.sr, cfg) if cfg else None
            self.processed.emit(Processed(gen, out, analyze(out, self._engine.sr), pcm))
        except Exception as e:
            traceback.print_exc()
            self.failed.emit("Processing error", str(e))
