#!/usr/bin/env bash
# Adds "Balasubramanian Chidambaram Chess" to the Games menu for the current user (no sudo needed).
set -e
APP="$(cd "$(dirname "$0")" && pwd)"
MENU="$HOME/.local/share/applications"

[ -f "$APP/chess.sh" ] && [ -f "$APP/chess4d.py" ] || { echo "chess.sh and chess4d.py must be beside this script."; exit 1; }
if grep -q "^GEMINI_API_KEY='PASTE_YOUR_KEY_HERE'" "$APP/chess.sh"; then
  echo "Add your Gemini key to $APP/chess.sh first."; exit 1
fi
chmod 700 "$APP/chess.sh"
mkdir -p "$MENU"

cat > "$APP/chess4d.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64">
<rect width="64" height="64" rx="8" fill="#e8dcc0"/>
<path d="M32 0h24a8 8 0 0 1 8 8v24H32zM0 32h32v32H8a8 8 0 0 1-8-8z" fill="#3f6f78"/>
<text x="32" y="48" font-size="46" text-anchor="middle" fill="#1b1b24">&#9822;</text>
</svg>
SVG

cat > "$MENU/chess4d.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Balasubramanian Chidambaram Chess
Comment=Play and learn chess with Gemini
Exec=bash "$APP/chess.sh"
Path=$APP
Icon=$APP/chess4d.svg
Terminal=false
Categories=Game;BoardGame;
DESKTOP

command -v update-desktop-database >/dev/null && update-desktop-database "$MENU" || true
echo "Done. Open the Games menu and click Balasubramanian Chidambaram Chess."
