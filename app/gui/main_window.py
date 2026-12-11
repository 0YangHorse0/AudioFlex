"""AudioFlex main window: loading, processing settings, A/B player, plots, export."""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QMainWindow,
                               QMessageBox, QProgressBar, QPushButton, QScrollArea, QStackedWidget, QToolButton,
                               QVBoxLayout, QWidget)

from ..core.io import save_audio
from ..core.presets import check_preset_name, get_preset, list_presets, save_user_preset
from . import theme
from .icons import app_icon, app_pixmap, icon
from .player import Player, pick_config, to_pcm
from .widgets import (Card, DropZone, EqBand, ParamSlider, Segmented, SpectrumView, StatTile, Toggle,
                      WaveformView, WheelGuard, label)
from .worker import Loaded, Processed, Worker

APP_NAME = "AudioFlex"
MOD = "⌘" if sys.platform == "darwin" else "Ctrl+"  # how the primary shortcut modifier is shown
EQ_BANDS = [("lowshelf", 80, "80"), ("peak", 250, "250"), ("peak", 1000, "1k"),
            ("peak", 4000, "4k"), ("highshelf", 10000, "10k")]
LOUDNESS = [("−9 LUFS · loud, club", -9.0), ("−14 LUFS · Spotify, YouTube", -14.0),
            ("−16 LUFS · Apple Music, podcasts", -16.0), ("−23 LUFS · TV and radio (EBU R128)", -23.0)]
PRESET_NAMES = {"master": "Auto master", "bass_boost": "Bass boost", "vocal": "Vocal focus",
                "restore_old": "Restore old recordings", "loudness_only": "Loudness only"}
AUDIO_FILTER = "Audio (*.wav *.flac *.mp3 *.ogg *.m4a *.aac *.opus *.aiff *.aif);;All files (*)"


class _Emitter(QObject):
    done = Signal(object)
    failed = Signal(str)


def run_in_thread(fn, on_done, on_fail) -> None:
    """Short background task (exporting a file) that reports back on the main thread."""
    em = _Emitter()
    em.done.connect(on_done)
    em.failed.connect(on_fail)
    _keep.add(em)

    def body():
        try:
            em.done.emit(fn())
        except Exception as e:  # noqa: BLE001 — show the user any error
            em.failed.emit(str(e))
        finally:
            QTimer.singleShot(0, lambda: _keep.discard(em))

    threading.Thread(target=body, daemon=True).start()


_keep: set[_Emitter] = set()


def _fmt_time(sec: float) -> str:
    return f"{int(sec // 60)}:{int(sec % 60):02d}"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.resize(1360, 860)
        self.setMinimumSize(1060, 680)
        self.setAcceptDrops(True)

        self.path: Path | None = None
        self.sr = 44100
        self.orig = None             # Analysis of the original
        self.result: Processed | None = None
        self._gen = 0                # id of the latest processing request
        self._t0: dict[int, float] = {}
        self._busy = False
        self._saving = False

        self.player = Player(self)
        self.worker = Worker(self)
        self.worker.loaded.connect(self._on_loaded)
        self.worker.processed.connect(self._on_processed)
        self.worker.failed.connect(self._on_failed)
        self.worker.busyChanged.connect(self._on_busy)
        self.worker.start()
        self.debounce = QTimer(self, singleShot=True, interval=220, timeout=self.reprocess)

        self._build()
        self.player.positionChanged.connect(self._on_position)
        self.player.stateChanged.connect(self._on_play_state)
        self.load_preset("master", process=False)
        self._update_actions()
        self.drop.button.setFocus()

    # ================================================================== UI construction
    def _build(self):
        root = QWidget(objectName="root")
        v = QVBoxLayout(root)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(self._build_header())
        self.progress = QProgressBar(objectName="busy")
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(2)
        self.progress.setRange(0, 1)
        v.addWidget(self.progress)

        self.stack = QStackedWidget()
        empty = QWidget()
        ev = QVBoxLayout(empty)
        ev.setContentsMargins(48, 40, 48, 48)
        self.drop = DropZone()
        self.drop.openRequested.connect(self.open_file)
        ev.addWidget(self.drop)
        self.stack.addWidget(empty)
        self.stack.addWidget(self._build_workspace())
        v.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        for key, fn in (("Space", self.toggle_play), ("A", lambda: self.set_source("A")),
                        ("B", lambda: self.set_source("B")), ("Home", lambda: self.player.seek(0)),
                        ("Ctrl+O", self.open_file), ("Ctrl+S", self.export)):
            act = QAction(self)
            act.setShortcut(QKeySequence(key))
            act.triggered.connect(fn)
            self.addAction(act)

    def _build_header(self) -> QWidget:
        header = QFrame(objectName="header")
        h = QHBoxLayout(header)
        h.setContentsMargins(18, 10, 18, 10)
        h.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(app_pixmap(56))
        logo.setScaledContents(True)
        logo.setFixedSize(28, 28)
        h.addWidget(logo)
        h.addWidget(label(APP_NAME, "brand"))
        h.addSpacing(18)

        self.chip = QFrame(objectName="chip")
        c = QHBoxLayout(self.chip)
        c.setContentsMargins(10, 5, 12, 5)
        c.setSpacing(8)
        note = QLabel()
        note.setPixmap(icon("music", theme.MUTED).pixmap(16, 16))
        c.addWidget(note)
        self.file_name = label("", "title")
        self.file_meta = label("", "small")
        c.addWidget(self.file_name)
        c.addWidget(self.file_meta)
        self.chip.hide()
        h.addWidget(self.chip)
        h.addStretch(1)

        self.busy_label = label("", "muted")
        h.addWidget(self.busy_label)
        h.addSpacing(6)
        self.open_btn = QPushButton(icon("folder"), "  Open")
        self.open_btn.setToolTip(f"Open an audio file ({MOD}O)")
        self.open_btn.clicked.connect(self.open_file)
        self.export_btn = QPushButton(icon("save", "#ffffff"), "  Export")
        self.export_btn.setObjectName("primary")
        self.export_btn.setToolTip(f"Export the processed file ({MOD}S)")
        self.export_btn.clicked.connect(self.export)
        for b in (self.open_btn, self.export_btn):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # no focus ring after a mouse click
            b.setIconSize(QSize(16, 16))
            h.addWidget(b)
        return header

    def _build_workspace(self) -> QWidget:
        ws = QWidget()
        h = QHBoxLayout(ws)
        h.setContentsMargins(16, 16, 16, 16)
        h.setSpacing(16)

        # ---------------- left column: settings
        panel = QWidget()
        col = QVBoxLayout(panel)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(12)
        changed = self._changed

        card = Card("Preset", "A starting point. Fine-tune it to taste")
        self.preset_box = QComboBox()
        self.preset_box.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fill_presets()
        self.preset_box.activated.connect(self._preset_chosen)
        card.add(self.preset_box)
        row = QHBoxLayout()
        save_p = QPushButton(icon("plus", theme.MUTED), " Save as…", objectName="flat")
        save_p.clicked.connect(self.save_preset)
        reset_p = QPushButton(icon("reset", theme.MUTED), " Reset", objectName="flat")
        reset_p.setToolTip("Restore the selected preset's settings")
        reset_p.clicked.connect(lambda: self.load_preset(self._preset_key))
        for b in (save_p, reset_p):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            row.addWidget(b)
        row.addStretch(1)
        card.add(layout=row)
        col.addWidget(card)

        self.denoise_card = Card("Noise reduction", "Removes hiss and background noise. The quietest part of the track is used as the noise sample",
                                 switch=False)
        self.denoise = ParamSlider("Strength", 0, 1, 0.05, 0.6, lambda x: f"{x * 100:.0f}%",
                                   "Higher removes more noise but risks a metallic sound")
        self.denoise_card.add(self.denoise)
        col.addWidget(self.denoise_card)

        card = Card("Restoration", "For old recordings, tapes and vinyl")
        card.add(label("Mains hum", "muted"))
        self.hum = Segmented(["Off", "50 Hz", "60 Hz"])
        self.hum.setToolTip("50 Hz: Europe, most of Asia, Africa and Australia. 60 Hz: North America")
        card.add(self.hum)
        row = QHBoxLayout()
        row.addWidget(label("Remove clicks and crackle", "muted"))
        row.addStretch(1)
        self.declick = Toggle()
        row.addWidget(self.declick)
        card.add(layout=row)
        col.addWidget(card)

        self.eq_card = Card("Equalizer", "Double-click a band to reset it to 0", switch=True)
        bands = QHBoxLayout()
        bands.setSpacing(4)
        self.bands = [EqBand(lbl) for _, _, lbl in EQ_BANDS]
        for b in self.bands:
            bands.addWidget(b)
        self.eq_card.add(layout=bands)
        self.highpass = ParamSlider("High-pass", 0, 200, 5, 0, lambda x: "off" if x == 0 else f"{x:.0f} Hz",
                                    "Removes rumble and mud below the cutoff")
        self.lowpass = ParamSlider("Low-pass", 4, 20, 0.5, 20, lambda x: "off" if x >= 20 else f"{x:g} kHz",
                                   "Removes hiss above the cutoff")
        self.eq_card.add(self.highpass)
        self.eq_card.add(self.lowpass)
        col.addWidget(self.eq_card)

        card = Card("Clarity", "Brings vocals and instruments forward: less mud, more presence and air")
        self.clarity = ParamSlider("Amount", 0, 1, 0.05, 0, lambda x: "off" if x == 0 else f"{x * 100:.0f}%",
                                   "Cuts low-mid muddiness, lifts presence and adds high harmonics.\n"
                                   "Higher values sound brighter; too much can sound harsh")
        card.add(self.clarity)
        col.addWidget(card)

        self.comp_card = Card("Compressor", "Evens out loud and quiet parts", switch=True)
        self.comp_thr = ParamSlider("Threshold", -40, 0, 1, -18, lambda x: f"{x:.0f} dB",
                                    "Audio louder than the threshold is compressed")
        self.comp_ratio = ParamSlider("Ratio", 1, 8, 0.1, 2, lambda x: f"{x:.1f} : 1")
        self.comp_card.add(self.comp_thr)
        self.comp_card.add(self.comp_ratio)
        col.addWidget(self.comp_card)

        card = Card("Width and bass")
        self.width_s = ParamSlider("Stereo width", 0, 2, 0.05, 1, lambda x: f"{x * 100:.0f}%",
                                   "100% = as in the original, 0% = mono, above 100% = wider")
        self.bass = ParamSlider("Bass enhancer", 0, 1, 0.05, 0, lambda x: "off" if x == 0 else f"{x * 100:.0f}%",
                                "Adds harmonics to the bass so it can be heard even on small speakers")
        card.add(self.width_s)
        card.add(self.bass)
        col.addWidget(card)

        self.loud_card = Card("Loudness", "Match streaming platform standards and prevent clipping",
                              switch=True)
        self.loud = QComboBox()
        self.loud.setCursor(Qt.CursorShape.PointingHandCursor)
        for name, _ in LOUDNESS:
            self.loud.addItem(name)
        self.ceiling = ParamSlider("Peak ceiling", -6, 0, 0.1, -1, lambda x: f"{x:.1f} dB",
                                   "Maximum peak level. −1 dB leaves headroom for MP3/AAC")
        self.loud_card.add(self.loud)
        self.loud_card.add(self.ceiling)
        col.addWidget(self.loud_card)
        col.addStretch(1)

        for c in (self.denoise_card, self.eq_card, self.comp_card, self.loud_card):
            c.toggled.connect(changed)
        self.declick.toggled.connect(changed)
        self.hum.changed.connect(changed)
        self.loud.currentIndexChanged.connect(changed)
        for w in (self.denoise, self.highpass, self.lowpass, *self.bands, self.clarity, self.comp_thr, self.comp_ratio,
                  self.width_s, self.bass, self.ceiling):
            w.valueChanged.connect(changed)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(panel)
        scroll.setFixedWidth(372)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        WheelGuard(scroll).install(panel)
        h.addWidget(scroll)

        # ---------------- right column: player, meters, plots
        right = QVBoxLayout()
        right.setSpacing(12)

        transport = QFrame(objectName="card")
        t = QHBoxLayout(transport)
        t.setContentsMargins(14, 10, 16, 10)
        t.setSpacing(10)
        self.play_btn = QToolButton(objectName="play")
        self.play_btn.setFixedSize(48, 48)
        self.play_btn.setIcon(icon("play", "#ffffff"))
        self.play_btn.setIconSize(QSize(22, 22))
        self.play_btn.setToolTip("Play / pause (Space)")
        self.play_btn.clicked.connect(self.toggle_play)
        self.stop_btn = QToolButton(objectName="icon")
        self.stop_btn.setIcon(icon("stop", theme.MUTED))
        self.stop_btn.setIconSize(QSize(18, 18))
        self.stop_btn.setToolTip("Stop (back to start)")
        self.stop_btn.clicked.connect(self.player.stop)
        for b in (self.play_btn, self.stop_btn):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            t.addWidget(b)
        self.time_label = label("0:00 / 0:00", "mono")
        t.addWidget(self.time_label)
        t.addStretch(1)
        self.ab = Segmented(["A · Original", "B · Processed"], 1)
        self.ab.setToolTip("Compare with the A and B keys")
        self.ab.setFixedWidth(280)
        self.ab.changed.connect(lambda i: self.set_source("AB"[i]))
        t.addWidget(self.ab)
        t.addSpacing(10)
        self.match = Toggle(True)
        self.match.setToolTip("Play A and B at the same loudness.\n"
                              "Louder always sounds better, so this keeps the comparison fair.\n"
                              "Does not affect the exported file.")
        self.match.toggled.connect(lambda _: self._apply_match())
        t.addWidget(self.match)
        t.addWidget(label("Match\nloudness", "small"))
        right.addWidget(transport)

        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        self.tile_lufs = StatTile("LOUDNESS", "LUFS", "Average perceived loudness of the track")
        self.tile_peak = StatTile("PEAK LEVEL", "dB", "Highest signal level. Above 0 means distortion")
        self.tile_plr = StatTile("DYNAMICS (PLR)", "dB", "Difference between peak level and loudness.\n"
                                                        "Higher sounds more lively, lower sounds denser and louder")
        for w in (self.tile_lufs, self.tile_peak, self.tile_plr):
            tiles.addWidget(w)
        right.addLayout(tiles)

        self.wave = WaveformView()
        self.wave.seekRequested.connect(self.player.seek)
        right.addWidget(self._plot_card("Waveform", "click to seek", self.wave), 3)
        self.spec = SpectrumView()
        right.addWidget(self._plot_card("Spectrum", "frequency balance", self.spec), 2)
        hint = label(f"Space: play/pause  ·  A / B: compare  ·  Home: back to start  ·  {MOD}S: export", "small")
        right.addWidget(hint, 0, Qt.AlignmentFlag.AlignHCenter)
        h.addLayout(right, 1)
        return ws

    def _plot_card(self, title: str, sub: str, plot) -> QFrame:
        card = QFrame(objectName="card")
        v = QVBoxLayout(card)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(4)
        head = QHBoxLayout()
        head.addWidget(label(title, "title"))
        head.addWidget(label(sub, "small"))
        head.addStretch(1)
        legend = QLabel(f"<span style='color:{theme.ORIGINAL}'>●</span> <span style='color:{theme.MUTED}'>Original</span>"
                        f"&nbsp;&nbsp;&nbsp;<span style='color:{theme.ACCENT}'>●</span> "
                        f"<span style='color:{theme.MUTED}'>Processed</span>")
        legend.setProperty("role", "small")
        head.addWidget(legend)
        v.addLayout(head)
        v.addWidget(plot, 1)
        return card

    # ================================================================== presets
    def _fill_presets(self):
        self.preset_box.clear()
        self.preset_box.addItem("Custom", None)
        for key in list_presets():
            self.preset_box.addItem(PRESET_NAMES.get(key, key), key)
        self._preset_key = "master"

    def _preset_chosen(self, index: int):
        key = self.preset_box.itemData(index)
        if not key:
            return
        try:
            self.load_preset(key)
        except Exception as e:  # noqa: BLE001 — a hand-edited or damaged preset file
            self._loading_preset = False
            QMessageBox.warning(self, "Preset", f"Could not load the preset “{key}”.\n\n{e}")
            self.preset_box.setCurrentIndex(0)

    def load_preset(self, key: str, process: bool = True):
        p = get_preset(key)
        self._preset_key = key
        self._loading_preset = True
        dn = p.get("denoise")
        self.denoise_card.set_on(bool(dn))
        self.denoise.set_value((dn or {}).get("strength", 0.6))
        self.hum.set_index({None: 0, 50: 1, 60: 2}.get(p.get("hum_hz"), 0))
        self.declick.setChecked(bool(p.get("declick")))
        eq = p.get("eq") or {}
        self.eq_card.set_on(bool(eq))
        self.highpass.set_value(eq.get("highpass") or 0)
        self.lowpass.set_value((eq.get("lowpass") or 20000) / 1000)
        gains = [0.0] * len(EQ_BANDS)
        for b in eq.get("bands", []):  # preset band → nearest slider
            i = int(np.argmin([abs(np.log(b["freq"] / f)) for _, f, _ in EQ_BANDS]))
            gains[i] += b["gain_db"]
        for s, gdb in zip(self.bands, gains):
            s.set_value(float(np.clip(gdb, -12, 12)))
        self.clarity.set_value(p.get("clarity") or 0.0)
        c = p.get("compressor")
        self.comp_card.set_on(bool(c))
        self.comp_thr.set_value((c or {}).get("threshold_db", -18))
        self.comp_ratio.set_value((c or {}).get("ratio", 2))
        self.width_s.set_value(p.get("stereo_width") or 1.0)
        self.bass.set_value(p.get("bass_enhance") or 0.0)
        target = (p.get("loudness") or {}).get("target_lufs")
        self.loud_card.set_on(target is not None)
        targets = [v for _, v in LOUDNESS]
        self.loud.blockSignals(True)
        self.loud.setCurrentIndex(int(np.argmin([abs(v - (target or -14.0)) for v in targets])))
        self.loud.blockSignals(False)
        self.ceiling.set_value((p.get("limiter") or {}).get("ceiling_db", -1.0))
        self._loading_preset = False
        i = self.preset_box.findData(key)
        self.preset_box.setCurrentIndex(max(i, 0))
        if process:
            self.reprocess()

    def current_preset(self) -> dict:
        eq_on = self.eq_card.is_on()
        hp, lp = self.highpass.value(), self.lowpass.value()
        bands = [{"type": t, "freq": f, "gain_db": b.value(), "q": 0.7 if t != "peak" else 1.0}
                 for (t, f, _), b in zip(EQ_BANDS, self.bands) if b.value() != 0]
        loud_on = self.loud_card.is_on()
        return {
            "hum_hz": [None, 50, 60][self.hum.index()],
            "denoise": {"strength": self.denoise.value()} if self.denoise_card.is_on() else None,
            "declick": self.declick.isChecked(),
            "eq": {"highpass": hp or None, "lowpass": None if lp >= 20 else lp * 1000, "bands": bands}
            if eq_on else None,
            "clarity": self.clarity.value(),
            "compressor": {"threshold_db": self.comp_thr.value(), "ratio": self.comp_ratio.value(),
                           "attack_ms": 20, "release_ms": 200} if self.comp_card.is_on() else None,
            "stereo_width": self.width_s.value(),
            "bass_enhance": self.bass.value(),
            "loudness": {"target_lufs": LOUDNESS[self.loud.currentIndex()][1]} if loud_on else None,
            "limiter": {"ceiling_db": self.ceiling.value()} if loud_on else None,
        }

    def save_preset(self):
        name, ok = QInputDialog.getText(self, "Save preset", "Preset name:")
        name = name.strip()
        if not ok or not name:
            return
        problem = check_preset_name(name)
        if problem:
            QMessageBox.warning(self, "Save preset", problem)
            return
        try:
            save_user_preset(name, self.current_preset())
        except OSError as e:
            QMessageBox.critical(self, "Save preset", f"Could not save the preset.\n\n{e}")
            return
        self._fill_presets()
        self._preset_key = name
        self.preset_box.setCurrentIndex(self.preset_box.findData(name))

    def _changed(self, *_):
        if getattr(self, "_loading_preset", False):
            return
        self.preset_box.setCurrentIndex(0)  # "Custom"
        if self.orig is not None:
            self.debounce.start()
            self._update_actions()  # Export stays disabled until the result is up to date
            self.busy_label.setText("Updating…")

    # ================================================================== files
    def open_file(self):
        start = str(self.path.parent if self.path else Path.home())
        path, _ = QFileDialog.getOpenFileName(self, "Open audio file", start, AUDIO_FILTER)
        if path:
            self.load(Path(path))

    def load(self, path: Path):
        self.player.stop()
        self.busy_label.setText(f"Opening {path.name}…")
        self.worker.request_load(path)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self.drop.set_hover(True)

    def dragLeaveEvent(self, e):
        self.drop.set_hover(False)

    def dropEvent(self, e):
        self.drop.set_hover(False)
        urls = [u for u in e.mimeData().urls() if u.isLocalFile()]
        if urls:
            self.load(Path(urls[0].toLocalFile()))

    def export(self):
        if not self._can_export():
            return
        default = str(self.path.with_name(f"{self.path.stem} (AudioFlex).wav"))
        path, flt = QFileDialog.getSaveFileName(
            self, "Export result", default,
            "WAV, lossless (*.wav);;FLAC, lossless and smaller (*.flac);;"
            "MP3, 320 kbps (*.mp3);;OGG Vorbis (*.ogg);;M4A / AAC (*.m4a)")
        if not path:
            return
        out = Path(path)
        if not out.suffix:
            out = out.with_suffix("." + flt.split("*.")[-1].rstrip(")"))
        if out.exists() and out.resolve() == self.path.resolve():
            QMessageBox.warning(self, "Export", "The source file cannot be overwritten. Choose a different name.")
            return
        audio, sr = self.result.audio, self.sr
        self._saving = True
        self._update_actions()
        self.busy_label.setText(f"Exporting {out.name}…")
        run_in_thread(lambda: save_audio(out, audio, sr),
                      lambda _: self._saved(out), lambda err: self._save_failed(err))

    def _saved(self, out: Path):
        self._saving = False
        self._update_actions()
        self.busy_label.setText(f"✓ Exported {out.name}")

    def _save_failed(self, err: str):
        self._saving = False
        self._update_actions()
        self.busy_label.setText("")
        QMessageBox.critical(self, "Could not export", err)

    # ================================================================== processing
    def reprocess(self):
        if self.orig is None:
            return
        self._gen += 1
        self._t0[self._gen] = time.perf_counter()
        self.worker.request_process(self._gen, self.current_preset())
        self._update_actions()

    def _on_loaded(self, ld: Loaded):
        self.path, self.sr, self.orig, self.result = ld.path, ld.sr, ld.analysis, None
        dur = ld.audio.shape[1] / ld.sr
        cfg = pick_config(ld.sr, ld.audio.shape[0])
        self.worker.set_playback(cfg)
        self.player.load(cfg, dur)
        self.player.set_pcm("A", to_pcm(ld.audio, ld.sr, cfg))
        ch = {1: "mono", 2: "stereo"}.get(ld.audio.shape[0], f"{ld.audio.shape[0]} ch")
        self.file_name.setText(ld.path.name if len(ld.path.name) < 48 else ld.path.name[:45] + "…")
        self.file_name.setToolTip(str(ld.path))
        self.file_meta.setText(f"{_fmt_time(dur)}  ·  {ld.sr / 1000:g} kHz  ·  {ch}")
        self.chip.show()
        self.setWindowTitle(f"{ld.path.name} — {APP_NAME}")
        self.wave.display(ld.analysis)
        self.spec.display(ld.analysis)
        self._update_tiles()
        self._on_position(0.0)
        self.stack.setCurrentIndex(1)
        self.reprocess()

    def _on_processed(self, res: Processed):
        if res.gen != self._gen:  # settings changed while this was computing; wait for the fresh result
            return
        self.result = res
        if res.pcm is not None:
            self.player.set_pcm("B", res.pcm)
        self.wave.display(self.orig, res.analysis)
        self.spec.display(self.orig, res.analysis)
        self._update_tiles()
        self._apply_match()
        took = time.perf_counter() - self._t0.pop(res.gen, time.perf_counter())
        self._t0 = {g: t for g, t in self._t0.items() if g > res.gen}
        self.busy_label.setText(f"✓ Done in {took:.1f} s")
        self._update_actions()

    def _on_failed(self, title: str, text: str):
        self.busy_label.setText("")
        QMessageBox.warning(self, title, text)

    def _on_busy(self, busy: bool):
        self._busy = busy
        self.progress.setRange(0, 0 if busy else 1)
        if busy and self.orig is not None and not self.busy_label.text().startswith("Opening"):
            self.busy_label.setText("Processing…")
        self._update_actions()

    def _can_export(self) -> bool:
        return (self.result is not None and self.result.gen == self._gen and not self._saving
                and not self.debounce.isActive())

    def _update_actions(self):
        loaded = self.orig is not None
        self.export_btn.setEnabled(self._can_export())
        self.export_btn.setToolTip(f"Export the processed file ({MOD}S)" if self._can_export()
                                   else "Wait for processing to finish")
        for w in (self.play_btn, self.stop_btn, self.ab):
            w.setEnabled(loaded)

    def _update_tiles(self):
        a = self.orig
        b = self.result.analysis if self.result else None
        self.tile_lufs.set(a.lufs if a else None, b.lufs if b else None)
        self.tile_peak.set(a.peak if a else None, b.peak if b else None)
        plr = lambda x: (x.peak - x.lufs) if x and np.isfinite(x.lufs) else None  # noqa: E731
        self.tile_plr.set(plr(a), plr(b))

    def _apply_match(self):
        """Loudness-matched A/B: turns down the louder source (playback only)."""
        a, b = self.orig, self.result.analysis if self.result else None
        if not (self.match.isChecked() and a and b and np.isfinite(a.lufs) and np.isfinite(b.lufs)):
            self.player.set_gains(1.0, 1.0)
            return
        d = b.lufs - a.lufs
        self.player.set_gains(1.0 if d >= 0 else 10 ** (d / 20), 10 ** (-d / 20) if d >= 0 else 1.0)

    # ================================================================== player
    def toggle_play(self):
        if self.orig is None:
            return
        self.player.pause() if self.player.is_playing() else self.player.play()

    def set_source(self, key: str):
        if self.orig is None:
            return
        self.ab.set_index("AB".index(key))
        self.player.set_source(key)

    def _on_play_state(self, playing: bool):
        self.play_btn.setIcon(icon("pause" if playing else "play", "#ffffff"))

    def _on_position(self, sec: float):
        self.wave.set_position(sec)
        self.time_label.setText(f"{_fmt_time(sec)} / {_fmt_time(self.player.duration)}")

    def closeEvent(self, e):
        self.player.stop()
        self.worker.stop()
        super().closeEvent(e)
