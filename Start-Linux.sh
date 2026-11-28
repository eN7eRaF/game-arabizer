#!/bin/bash
HERE="$(cd "$(dirname "$0")" && pwd)"
SUP="$HOME/.local/share/game-arabizer"
PY="$SUP/runtime/python/bin/python3"
for c in /etc/ssl/certs/ca-certificates.crt /etc/pki/tls/certs/ca-bundle.crt /etc/ssl/ca-bundle.pem /etc/ssl/cert.pem; do [ -f "$c" ] && export SSL_CERT_FILE="$c" && break; done
say() { command -v notify-send >/dev/null && notify-send "معرّب الألعاب" "$1"; echo "$1"; }
if [ ! -x "$PY" ]; then
  say "يتم تجهيز البرنامج لأول مرة فقط، انتظر دقيقة..."
  case "$(uname -m)" in aarch64|arm64) T=aarch64-unknown-linux-gnu;; *) T=x86_64-unknown-linux-gnu;; esac
  mkdir -p "$SUP/runtime"
  URL="https://github.com/astral-sh/python-build-standalone/releases/download/20261026/cpython-3.12.16+20261026-$T-install_only.tar.gz"
  ( curl -L --fail --retry 3 -s -o "$SUP/py.tar.gz" "$URL" || wget -q -O "$SUP/py.tar.gz" "$URL" ) && tar -xzf "$SUP/py.tar.gz" -C "$SUP/runtime"
  rm -f "$SUP/py.tar.gz"
  if [ ! -x "$PY" ]; then
    command -v zenity >/dev/null && zenity --error --text="تعذّر التجهيز. تأكد من اتصالك بالإنترنت ثم أعد المحاولة."
    say "Setup failed. Check your internet connection."; exit 1
  fi
  mkdir -p "$SUP/app" && cp "$HERE/arabizer.py" "$SUP/app/"
  D="[Desktop Entry]\nType=Application\nName=Game Arabizer\nName[ar]=معرّب الألعاب\nExec=\"$PY\" \"$SUP/app/arabizer.py\"\nIcon=accessories-dictionary\nTerminal=false\nCategories=Utility;Game;\n"
  mkdir -p "$HOME/.local/share/applications"
  printf "$D" > "$HOME/.local/share/applications/game-arabizer.desktop"
  DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
  if [ -d "$DESK" ]; then printf "$D" > "$DESK/game-arabizer.desktop"; chmod +x "$DESK/game-arabizer.desktop"; gio set "$DESK/game-arabizer.desktop" metadata::trusted true 2>/dev/null; fi
fi
cp "$HERE/arabizer.py" "$SUP/app/" 2>/dev/null
if ! "$PY" -c "import PySide6" >/dev/null 2>&1; then
  say "يتم تثبيت مكونات الواجهة لأول مرة فقط (حوالي 100 ميغابايت)..."
  "$PY" -m pip install --disable-pip-version-check -q PySide6-Essentials
fi
exec "$PY" "$HERE/arabizer.py"
