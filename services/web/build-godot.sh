#!/usr/bin/env bash
set -euo pipefail
WEB="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$WEB/../.." && pwd)"
test -f "$ROOT/navigator/project.godot" || { echo 'Godot source unavailable: enable source files outside the service root'; exit 1; }
VERSION=4.4.1
CACHE="${GODOT_WEB_CACHE:-$WEB/.godot-build-cache}"
mkdir -p "$CACHE"
BASE="https://github.com/godotengine/godot-builds/releases/download/$VERSION-stable"
EDITOR="$CACHE/Godot_v$VERSION-stable_linux.x86_64"
TEMPLATES="${XDG_DATA_HOME:-$HOME/.local/share}/godot/export_templates/$VERSION.stable"
mkdir -p "$TEMPLATES"
if [ ! -x "$EDITOR" ]; then
  curl --fail --location --retry 3 --max-time 240 "$BASE/Godot_v$VERSION-stable_linux.x86_64.zip" -o "$CACHE/editor.zip"
  unzip -o "$CACHE/editor.zip" -d "$CACHE"
  chmod +x "$EDITOR"
  rm -f "$CACHE/editor.zip"
fi
if [ ! -s "$TEMPLATES/web_nothreads_release.zip" ] || [ ! -s "$TEMPLATES/web_nothreads_debug.zip" ]; then
  curl --fail --location --retry 3 --max-time 480 "$BASE/Godot_v$VERSION-stable_export_templates.tpz" -o "$CACHE/templates.tpz"
  unzip -j -o "$CACHE/templates.tpz" 'templates/web_nothreads_release.zip' 'templates/web_nothreads_debug.zip' -d "$TEMPLATES"
  rm -f "$CACHE/templates.tpz"
fi
"$EDITOR" --version
printf "4.4.1.stable\n" > "$TEMPLATES/version.txt"
for template in web_nothreads_debug.zip web_nothreads_release.zip; do
  unzip -tq "$TEMPLATES/$template"
  unzip -Z1 "$TEMPLATES/$template" | head -20
done
OUT="$WEB/public/godot"
mkdir -p "$OUT"
"$EDITOR" --headless --path "$ROOT/navigator" --editor --import > "$CACHE/import.log" 2>&1 || { cat "$CACHE/import.log"; exit 1; }
cat "$CACHE/import.log"
if grep -E 'SCRIPT ERROR|Parse Error' "$CACHE/import.log"; then exit 1; fi
"$EDITOR" --headless --verbose --path "$ROOT/navigator" --export-release Web "$OUT/index.html" > "$CACHE/export.log" 2>&1 || { cat "$CACHE/export.log"; exit 1; }
cat "$CACHE/export.log"
if grep -E 'SCRIPT ERROR|Parse Error|Failed to export' "$CACHE/export.log"; then exit 1; fi
for f in index.html index.js index.wasm index.pck; do test -s "$OUT/$f"; done
sha256sum "$OUT/index.wasm" "$OUT/index.pck"
du -h "$OUT/"*

# Second export is the actual application. The original navigator is retained as a research workbench.
if [[ "${POSSIBLY_NATIVE_UNIVERSE:-1}" == 1 ]]; then
  python3 "$ROOT/tools/build_stellar_world.py"
  UNIVERSE="$WEB/public/universe"
  mkdir -p "$UNIVERSE"
  "$EDITOR" --headless --path "$ROOT/universe" --editor --import > "$CACHE/universe-import.log" 2>&1 || { cat "$CACHE/universe-import.log"; exit 1; }
  cat "$CACHE/universe-import.log"
  if grep -E 'SCRIPT ERROR|Parse Error|Shader compilation failed' "$CACHE/universe-import.log"; then exit 1; fi
  "$EDITOR" --headless --path "$ROOT/universe" --export-release Web "$UNIVERSE/index.html" > "$CACHE/universe-export.log" 2>&1 || { cat "$CACHE/universe-export.log"; exit 1; }
  cat "$CACHE/universe-export.log"
  if grep -E 'SCRIPT ERROR|Parse Error|Failed to export' "$CACHE/universe-export.log"; then exit 1; fi
  for f in index.html index.js index.wasm index.pck; do test -s "$UNIVERSE/$f"; done
  sha256sum "$UNIVERSE/index.wasm" "$UNIVERSE/index.pck"
fi
