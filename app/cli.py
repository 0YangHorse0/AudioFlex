"""Command line: python -m app.cli input [output] --preset master"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core.chain import process
from .core.io import SUPPORTED_EXT, load_audio, save_audio
from .core.loudness import measure_lufs, peak_db
from .core.presets import get_preset, list_presets


def _process_file(src: Path, dst: Path, preset: dict) -> None:
    if dst.resolve() == src.resolve():
        raise SystemExit(f"Refusing: the output would overwrite the source file {src}")
    audio, sr = load_audio(src)
    out = process(audio, sr, preset)
    save_audio(dst, out, sr)
    print(f"{src.name} → {dst.name}: {measure_lufs(audio, sr):.1f} → {measure_lufs(out, sr):.1f} LUFS, "
          f"peak {peak_db(audio):.1f} → {peak_db(out):.1f} dB")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="audioflex", description="Clean up, EQ, compress and master audio files")
    ap.add_argument("input", nargs="?", help="audio file or folder")
    ap.add_argument("output", nargs="?", help="output file or folder (default: next to the input, with an _enhanced suffix)")
    ap.add_argument("-p", "--preset", default="master", help="preset name (default: master, see --list-presets)")
    ap.add_argument("-f", "--format", default=None, help="output format when processing a folder: wav, flac, mp3, ogg, m4a")
    ap.add_argument("--list-presets", action="store_true", help="list available presets and exit")
    a = ap.parse_args(argv)

    if a.list_presets:
        print("\n".join(list_presets()))
        return 0
    if not a.input:
        ap.error("an input file or folder is required")

    try:
        preset = get_preset(a.preset)
    except (KeyError, ValueError) as e:
        ap.error(f"{e.args[0] if e.args else e}. Available: {', '.join(list_presets())}")
    src = Path(a.input)
    if not src.exists():
        ap.error(f"not found: {src}")
    if src.is_dir():  # batch mode
        dst_dir = Path(a.output) if a.output else src / "enhanced"
        files = sorted(p for p in src.iterdir() if p.suffix.lower() in SUPPORTED_EXT)
        if not files:
            print("No audio files found in the folder", file=sys.stderr)
            return 1
        stems = [f.stem for f in files]
        for f in files:
            ext = f".{a.format}" if a.format else f.suffix
            # with a shared output format, track.wav and track.mp3 must not overwrite each other
            name = f.stem if stems.count(f.stem) == 1 or not a.format else f"{f.stem}_{f.suffix[1:].lower()}"
            _process_file(f, dst_dir / f"{name}{ext}", preset)
    else:
        dst = Path(a.output) if a.output else src.with_name(f"{src.stem}_enhanced{src.suffix}")
        _process_file(src, dst, preset)
    return 0


if __name__ == "__main__":
    sys.exit(main())
