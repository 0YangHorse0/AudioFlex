#!/usr/bin/env bash
# Adds AudioFlex to your applications menu (no root needed). Run it from the unpacked folder.
# To remove: ./install.sh --uninstall
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"

if [[ "${1:-}" == "--uninstall" ]]; then
  rm -f "$APPS/audioflex.desktop" "$ICONS/audioflex.png"
  echo "AudioFlex removed from the menu. You can now delete this folder."
  exit 0
fi

mkdir -p "$APPS" "$ICONS"
cp "$DIR/audioflex.png" "$ICONS/audioflex.png"
cat > "$APPS/audioflex.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=AudioFlex
GenericName=Audio Enhancer
Comment=Noise reduction, EQ, compression and mastering
Exec="$DIR/AudioFlex" %f
Icon=audioflex
Terminal=false
Categories=AudioVideo;Audio;
MimeType=audio/mpeg;audio/x-wav;audio/wav;audio/flac;audio/ogg;audio/mp4;audio/aac;audio/x-aiff;
StartupWMClass=audioflex
DESKTOP
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" || true
echo "AudioFlex added to your applications menu."
