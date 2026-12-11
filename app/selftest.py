"""End-to-end check of a built app: `AudioFlex --selftest`.

Opens a generated track in the real window, runs every built-in preset, exports every
output format and prints SELFTEST OK. CI runs this on the packaged app for each OS.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np


def run(app, win) -> int:
    from .core.io import load_audio, save_audio
    from .core.presets import BUILTIN

    log_file = os.environ.get("AUDIOFLEX_SELFTEST_LOG")  # a windowed .exe has no stdout

    def log(msg: str) -> None:
        print(msg, flush=True)
        if log_file:
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(msg + "\n")

    def wait(cond, seconds: float = 60) -> bool:
        end = time.time() + seconds
        while time.time() < end and not cond():
            app.processEvents()
            time.sleep(0.01)
        return bool(cond())

    errors: list[str] = []
    win.worker.failed.connect(lambda title, text: errors.append(f"{title}: {text}"))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sr = 44100
        t = np.arange(sr * 4) / sr
        noise = np.random.default_rng(0).standard_normal((2, t.size)) * 0.01
        x = (np.sin(2 * np.pi * 220 * t) * 0.3 + noise).astype(np.float32)
        src = tmp / "selftest input.m4a"
        save_audio(src, x, sr)

        win.load(src)
        if not wait(lambda: win.orig is not None or errors):
            errors.append("timed out loading")
        for key in BUILTIN:
            if errors:
                break
            win.load_preset(key)
            if not wait(lambda: win._can_export() or errors):
                errors.append(f"timed out processing preset {key}")
        if not errors:
            log(f"[selftest] loaded and processed {len(BUILTIN)} presets")
            for ext in (".wav", ".flac", ".mp3", ".ogg", ".m4a", ".opus"):
                out = tmp / f"out{ext}"
                save_audio(out, win.result.audio, win.sr)
                y, _ = load_audio(out)
                if y.shape[0] != 2 or not np.isfinite(y).all():
                    errors.append(f"bad export {ext}")
            log("[selftest] exported wav, flac, mp3, ogg, m4a, opus")
        win.player.play()
        wait(lambda: False, 0.3)
        win.player.stop()

    for e in errors:
        log(f"[selftest] ERROR {e}")
    log("SELFTEST OK" if not errors else "SELFTEST FAILED")
    win.close()
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit("Run it through the app: AudioFlex --selftest")
