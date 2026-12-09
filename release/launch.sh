#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export POSSIBLY_PYTHON="${POSSIBLY_PYTHON:-$(command -v python3)}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"
exec "${GODOT_BIN:-godot}" --path "$ROOT/navigator" --rendering-method gl_compatibility "$@"
