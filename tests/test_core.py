import numpy as np
import pytest

from app.core.chain import process
from app.core.effects.denoise import declick, remove_hum
from app.core.effects.stereo import stereo_width
from app.core.io import load_audio, save_audio
from app.core.loudness import measure_lufs, peak_db
from app.core.presets import BUILTIN, get_preset

SR = 44100


def tone(freqs, seconds=5, amp=0.1, channels=2):
    t = np.arange(int(SR * seconds)) / SR
    x = sum(np.sin(2 * np.pi * f * t) for f in freqs) * amp / len(freqs)
    return np.tile(x.astype(np.float32), (channels, 1))


def band_db(x, f, width=20):
    spec = np.abs(np.fft.rfft(x[0]))
    freqs = np.fft.rfftfreq(x.shape[1], 1 / SR)
    return 20 * np.log10(spec[(freqs > f - width) & (freqs < f + width)].max() + 1e-12)


@pytest.mark.parametrize("target", [-14.0, -16.0, -23.0])
def test_loudness_target(target):
    rng = np.random.default_rng(0)
    x = (rng.standard_normal((2, SR * 6)) * 0.05).astype(np.float32)
    out = process(x, SR, {"loudness": {"target_lufs": target}, "limiter": {"ceiling_db": -1.0}})
    assert abs(measure_lufs(out, SR) - target) < 0.5
    assert peak_db(out) <= -0.9


def test_limiter_prevents_clipping():
    x = tone([100, 1000, 5000], amp=0.9)
    out = process(x, SR, {"loudness": {"target_lufs": -8.0}, "limiter": {"ceiling_db": -1.0}})
    assert peak_db(out) <= -0.9


def test_eq_highpass_cuts_lows():
    x = tone([50, 1000])
    out = process(x, SR, {"eq": {"highpass": 200, "bands": []}})
    assert band_db(out, 50) < band_db(x, 50) - 15
    assert abs(band_db(out, 1000) - band_db(x, 1000)) < 1.5


def test_hum_removal():
    x = tone([50, 1000])
    out = remove_hum(x, SR, 50)
    assert band_db(out, 50, 2) < band_db(x, 50, 2) - 20


def test_declick_removes_spike():
    x = tone([440], amp=0.2)
    clean = x.copy()
    x[0, 20000] = 0.95
    out = declick(x)
    assert abs(out[0, 20000] - clean[0, 20000]) < 0.1


def test_stereo_width():
    rng = np.random.default_rng(1)
    x = rng.standard_normal((2, 1000)).astype(np.float32) * 0.1
    mono = stereo_width(x, 0.0)
    assert np.allclose(mono[0], mono[1], atol=1e-6)
    assert np.allclose(stereo_width(x, 1.0), x)


def test_mono_input_survives_all_presets():
    x = tone([440, 2000], channels=1)
    for name in BUILTIN:
        out = process(x, SR, get_preset(name))
        assert out.shape == x.shape and np.isfinite(out).all()


def test_denoise_reduces_noise_and_keeps_tone():
    rng = np.random.default_rng(2)
    clean = np.concatenate([np.zeros((2, SR)), tone([440], seconds=4, amp=0.3)], axis=1)  # 1 s of silence, then a tone
    x = clean + (rng.standard_normal(clean.shape) * 0.02).astype(np.float32)
    out = process(x, SR, {"denoise": {"strength": 0.9}})
    pause = slice(0, SR)
    assert out[0, pause].std() < 0.4 * x[0, pause].std()  # noise in the pause dropped by at least 8 dB
    seg = slice(2 * SR, 4 * SR)
    assert band_db(out[:, seg], 440, 5) > band_db(x[:, seg], 440, 5) - 2.0  # tone preserved (loss < 2 dB)


@pytest.mark.parametrize("ext", [".wav", ".flac", ".mp3", ".ogg", ".m4a", ".aac", ".opus", ".wma"])
def test_roundtrip_formats(tmp_path, ext):
    x = tone([440])
    p = tmp_path / f"a{ext}"
    save_audio(p, x, SR)
    y, sr = load_audio(p)
    assert sr == (48000 if ext == ".opus" else SR)  # Opus always decodes at 48 kHz
    assert y.shape[0] == 2 and abs(y.shape[1] / sr - x.shape[1] / SR) < 0.12


@pytest.mark.parametrize("sr", [44100, 48000, 96000, 11025, 44123])
def test_fast_lufs_matches_pyloudnorm(sr):
    import pyloudnorm as pyln
    rng = np.random.default_rng(5)
    t = np.arange(sr * 7) / sr
    x = np.stack([np.sin(2 * np.pi * 300 * t) * (0.1 + 0.4 * (t > 3)), rng.standard_normal(t.size) * 0.05])
    x[:, : sr] = 0  # leading silence exercises the gating
    ref = pyln.Meter(sr).integrated_loudness(x.T)
    assert abs(measure_lufs(x.astype(np.float32), sr) - ref) < 0.01


def test_engine_cache_matches_fresh_processing():
    from app.core.chain import Engine
    x = tone([100, 1000, 6000], amp=0.4)
    eng = Engine(x, SR)
    a = get_preset("master")
    eng.process(a)
    b = dict(a, loudness={"target_lufs": -16.0})
    c = dict(b, eq={"highpass": 60, "bands": []})
    for p in (b, c, a):
        assert np.allclose(eng.process(p), process(x, SR, p), atol=1e-6)


@pytest.mark.parametrize("ext,sr", [(".opus", 44100), (".m4a", 44123), (".m4a", 96000)])
def test_encoders_handle_unusual_rates_and_mono(tmp_path, ext, sr):
    t = np.arange(sr * 2) / sr
    x = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)[None, :]
    p = tmp_path / f"m{ext}"
    save_audio(p, x, sr)
    y, sr2 = load_audio(p)
    assert y.shape[0] == 1 and np.isfinite(y).all()
    assert abs(y.shape[1] / sr2 - 2.0) < 0.1  # same duration, whatever rate the encoder chose
    assert 0.15 < np.abs(y).max() < 0.4


def test_unsupported_output_format(tmp_path):
    with pytest.raises(ValueError):
        save_audio(tmp_path / "x.txt", tone([440]), SR)


def test_clarity_lifts_presence_and_cuts_mud():
    from app.core.effects.clarity import clarity
    x = tone([300, 1000, 3500])
    out = clarity(x, SR, 1.0)
    assert band_db(out, 300) < band_db(x, 300) - 1.5
    assert band_db(out, 3500) > band_db(x, 3500) + 1.5
    assert abs(band_db(out, 1000) - band_db(x, 1000)) < 1.0
    assert np.isfinite(out).all() and out.dtype == np.float32


def test_clarity_off_is_identity():
    x = tone([440])
    assert np.array_equal(process(x, SR, {"clarity": 0}), process(x, SR, {}))
