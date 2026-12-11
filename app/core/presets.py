"""Processing chain presets (plain dicts, stored as JSON)."""
from __future__ import annotations

import copy
import json
import os
import re
import sys
from pathlib import Path


def _config_dir() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "AudioFlex"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "AudioFlex"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "audioflex"


USER_DIR = _config_dir() / "presets"
_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}

# The processing order is defined in chain.py; presets only hold parameters.
BUILTIN: dict[str, dict] = {
    "master": {  # "Auto master": a gentle all-round setting for music
        "hum_hz": None,
        "denoise": None,
        "declick": False,
        "eq": {"highpass": 25, "bands": [
            {"type": "lowshelf", "freq": 100, "gain_db": 1.0, "q": 0.7},
            {"type": "peak", "freq": 300, "gain_db": -1.5, "q": 1.0},
            {"type": "highshelf", "freq": 9000, "gain_db": 1.5, "q": 0.7},
        ]},
        "clarity": 0.25,
        "compressor": {"threshold_db": -18, "ratio": 2.0, "attack_ms": 20, "release_ms": 200},
        "bass_enhance": 0.2,
        "stereo_width": 1.1,
        "loudness": {"target_lufs": -14.0},
        "limiter": {"ceiling_db": -1.0},
    },
    "bass_boost": {
        "eq": {"highpass": 20, "bands": [
            {"type": "lowshelf", "freq": 90, "gain_db": 5.0, "q": 0.7},
            {"type": "peak", "freq": 60, "gain_db": 2.0, "q": 1.0},
        ]},
        "bass_enhance": 0.4,
        "loudness": {"target_lufs": -14.0},
        "limiter": {"ceiling_db": -1.0},
    },
    "vocal": {
        "eq": {"highpass": 80, "bands": [
            {"type": "peak", "freq": 250, "gain_db": -2.0, "q": 1.0},
            {"type": "peak", "freq": 3000, "gain_db": 2.5, "q": 1.0},
            {"type": "highshelf", "freq": 10000, "gain_db": 2.0, "q": 0.7},
        ]},
        "clarity": 0.4,
        "compressor": {"threshold_db": -20, "ratio": 3.0, "attack_ms": 10, "release_ms": 120},
        "loudness": {"target_lufs": -16.0},
        "limiter": {"ceiling_db": -1.0},
    },
    "restore_old": {  # old recordings: hiss, hum, crackle
        "hum_hz": 50,
        "denoise": {"strength": 0.7},
        "declick": True,
        "eq": {"highpass": 40, "lowpass": 14000, "bands": []},
        "clarity": 0.3,
        "compressor": {"threshold_db": -22, "ratio": 1.8},
        "loudness": {"target_lufs": -16.0},
        "limiter": {"ceiling_db": -1.0},
    },
    "loudness_only": {
        "loudness": {"target_lufs": -14.0},
        "limiter": {"ceiling_db": -1.0},
    },
}


def get_preset(name: str) -> dict:
    if name in BUILTIN:
        return copy.deepcopy(BUILTIN[name])
    p = USER_DIR / f"{name}.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    raise KeyError(f"Preset not found: {name}")


def list_presets() -> list[str]:
    user = sorted(p.stem for p in USER_DIR.glob("*.json") if p.stem not in BUILTIN) if USER_DIR.exists() else []
    return [*BUILTIN, *user]


def check_preset_name(name: str) -> str | None:
    """Returns why a preset name cannot be used, or None if it is fine."""
    if not name.strip():
        return "The name is empty."
    if name in BUILTIN:
        return "That name belongs to a built-in preset. Choose another one."
    if name.split(".")[0].upper() in _RESERVED:
        return "That name is reserved by Windows. Choose another one."
    if _BAD_NAME.search(name) or name.strip(". ") != name or len(name) > 100:
        return 'The name cannot contain < > : " / \\ | ? * or start or end with a dot or space.'
    return None


def save_user_preset(name: str, preset: dict) -> Path:
    problem = check_preset_name(name)
    if problem:
        raise ValueError(problem)
    USER_DIR.mkdir(parents=True, exist_ok=True)
    p = USER_DIR / f"{name}.json"
    p.write_text(json.dumps(preset, ensure_ascii=False, indent=2), encoding="utf-8")
    return p
