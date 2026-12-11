<p align="center">
  <img src="packaging/icon.png" width="96" alt="AudioFlex icon">
</p>

<h1 align="center">AudioFlex</h1>

<p align="center">
  Make any track cleaner, fuller and louder, and hear the difference instantly.<br>
  Free desktop app for Windows, macOS and Linux.
</p>

<p align="center">
  <a href="https://github.com/0YangHorse0/AudioFlex/releases/latest"><b>⬇ Download the latest version</b></a>
</p>

<p align="center">
  <a href="https://github.com/0YangHorse0/AudioFlex/releases/latest"><img alt="Latest version" src="https://img.shields.io/github/v/release/0YangHorse0/AudioFlex?label=version"></a>
  <img alt="Windows, macOS, Linux" src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-5b6cff">
  <img alt="License GPL-3.0" src="https://img.shields.io/badge/license-GPL--3.0-informational">
</p>

![AudioFlex screenshot](docs/screenshot.png)

## What's new in 1.1

- **Clarity control.** A new *Clarity* slider brings vocals and instruments forward: it
  trims low-mid muddiness, lifts presence and adds a touch of high-frequency air. Set it
  anywhere from off to 100%. *Auto master*, *Vocal focus* and *Restore old recordings*
  now use it by default.
- **Scrolling fixed.** Scrolling the settings panel with the mouse wheel or trackpad no
  longer changes the preset, loudness target or a slider that happens to pass under the
  cursor. The wheel now only scrolls; change values by dragging, clicking or with the keyboard.

<img src="docs/clarity.png" width="356" alt="The Clarity setting">

## What it does

Drop in a song, podcast or old recording, pick a preset and tweak it while you listen.
Every change is processed in the background in a fraction of a second, and one key
switches between the original (**A**) and the result (**B**) at the same loudness, so you
hear what really changed rather than what just got louder.

- **Noise reduction**: removes hiss and background noise
- **Restoration**: removes 50/60 Hz mains hum, clicks and crackle from vinyl and tape
- **5-band equalizer** with high-pass and low-pass filters
- **Clarity**: adjustable presence and definition, from subtle polish to up-front vocals
- **Compressor** to even out loud and quiet parts
- **Stereo width** and a **bass enhancer** that makes bass audible on small speakers
- **Loudness matching** to Spotify / YouTube (−14 LUFS), Apple Music (−16), broadcast (−23) or club (−9) levels, with a true peak limiter that prevents clipping
- **Live meters and plots**: loudness, peak level and dynamics, plus before/after waveform and spectrum
- **Presets** that set every control at once: Auto master, Bass boost, Vocal focus, Restore old recordings, Loudness only, and your own
- **Formats**: opens MP3, WAV, FLAC, OGG, M4A, AAC, Opus, WMA and AIFF; exports WAV, FLAC, MP3 (320 kbps), OGG and M4A

Everything runs locally on your computer. Nothing is uploaded anywhere.

## Download and install

Go to the [**latest release**](https://github.com/0YangHorse0/AudioFlex/releases/latest) and download the file for your system:

| System | File |
| --- | --- |
| Windows 10 / 11 (64-bit) | `AudioFlex-Windows-x64.zip` |
| macOS 11+ on Apple Silicon (M1/M2/M3/M4) | `AudioFlex-macOS-AppleSilicon.dmg` |
| macOS 11+ on Intel | `AudioFlex-macOS-Intel.dmg` |
| Linux (x86-64) | `AudioFlex-Linux-x86_64.tar.gz` |

AudioFlex is not signed with a paid Apple or Microsoft developer certificate, so the first
launch shows a security warning. This is expected. Here is how to get past it.

### Windows

1. Unzip `AudioFlex-Windows-x64.zip` (right-click → **Extract All…**). Running it from inside the zip will not work.
2. Open the `AudioFlex` folder and double-click **AudioFlex.exe**.
3. If Windows shows "Windows protected your PC", click **More info** → **Run anyway**.

To make a desktop shortcut, right-click `AudioFlex.exe` → **Show more options** → **Send to** → **Desktop (create shortcut)**.

### macOS

1. Open the `.dmg` and drag **AudioFlex** into **Applications**.
2. Open AudioFlex from Applications. macOS will say it cannot verify the developer. Click **Done** (or **Cancel**).
3. Open **System Settings** → **Privacy & Security**, scroll down and click **Open Anyway** next to the AudioFlex message, then confirm.

If macOS says the app "is damaged and can't be opened", run this once in Terminal and open it again:

```bash
xattr -dr com.apple.quarantine /Applications/AudioFlex.app
```

### Linux

```bash
tar xzf AudioFlex-Linux-x86_64.tar.gz
cd AudioFlex
./AudioFlex            # run it
./install.sh           # optional: add AudioFlex to your applications menu
```

Built on Ubuntu 22.04. It runs on most distributions from 2022 onward (glibc 2.35+).
`./install.sh --uninstall` removes the menu entry.

## How to use it

1. **Open a file**: drag it onto the window or click **Open**.
2. **Pick a preset** that fits: *Auto master* is a good start for music, *Restore old recordings* for tapes and vinyl.
3. **Listen and compare**: press <kbd>Space</kbd> to play and <kbd>A</kbd> / <kbd>B</kbd> to switch between original and processed.
4. **Fine-tune**: every slider applies within a moment. Double-click any slider to reset it.
   If the mix sounds dull or muddy, raise **Clarity**; if it turns harsh, lower it.
5. **Export**: click **Export** (<kbd>Ctrl</kbd>+<kbd>S</kbd>, or <kbd>⌘</kbd>+<kbd>S</kbd> on Mac). The original file is never changed.

Save your own settings with **Save as…** under the preset list. The mouse wheel scrolls
the settings panel and never changes a control by accident.

| Key | Action |
| --- | --- |
| <kbd>Space</kbd> | Play / pause |
| <kbd>A</kbd> / <kbd>B</kbd> | Original / processed |
| <kbd>Home</kbd> | Back to start |
| <kbd>Ctrl</kbd>/<kbd>⌘</kbd> + <kbd>O</kbd> | Open a file |
| <kbd>Ctrl</kbd>/<kbd>⌘</kbd> + <kbd>S</kbd> | Export |

**Tip:** leave **Match loudness** on while comparing. Louder always sounds "better" to our
ears, and matching the levels makes the comparison honest. It affects playback only, not
the exported file.

## Run from source

You need Python 3.11 or newer.

```bash
git clone https://github.com/0YangHorse0/AudioFlex.git
cd AudioFlex
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[gui,dev]"

python -m app.main                 # start the app
python -m pytest                   # run the tests (audio engine and GUI)
```

There is also a command-line tool for batch processing:

```bash
python -m app.cli song.mp3                         # → song_enhanced.mp3 (Auto master)
python -m app.cli song.wav out.flac -p vocal       # pick a preset and output file
python -m app.cli "My Album/" -f flac              # process a whole folder into My Album/enhanced/
python -m app.cli --list-presets
```

### Building the apps

`python packaging/build.py` builds the app for the system you run it on (with
`pip install -r requirements-build.txt` first). The GitHub Actions workflow in
`.github/workflows/build.yml` builds and self-tests all four versions on every push, and
pushing a `v*` tag publishes them as a release:

```bash
git tag v1.1.1 && git push origin v1.1.1
```

## Project layout

```
app/core/      audio engine: loading/saving, effects, loudness, presets (no GUI code)
app/gui/       PySide6 interface: main window, player, widgets, theme
app/cli.py     command-line tool
tests/         pytest suite for the audio engine and the GUI
packaging/     PyInstaller build script, icon, Linux installer
```

## Upgrading from 1.0

Download the new version and replace the old one: on Windows replace the `AudioFlex`
folder, on macOS drag the new app into Applications and choose **Replace**, on Linux unpack
the new archive over the old one (run `./install.sh` again if you used it). Your saved
presets are kept. Presets saved with 1.0 open with Clarity off, so they sound exactly as before.

## License

AudioFlex is free software under the [GNU General Public License v3.0](LICENSE).
It is built on [pedalboard](https://github.com/spotify/pedalboard) (GPLv3),
[PySide6 / Qt](https://www.qt.io/qt-for-python) (LGPLv3), [PyAV](https://github.com/PyAV-Org/PyAV) / FFmpeg (LGPL),
[pyqtgraph](https://www.pyqtgraph.org/), [NumPy](https://numpy.org/), [SciPy](https://scipy.org/)
and [pyloudnorm](https://github.com/csteinmetz1/pyloudnorm).
