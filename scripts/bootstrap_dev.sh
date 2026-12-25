#!/usr/bin/env bash
# Rebuild the locked local validation environment (mirrors the Expert Release Gate CI).
# Usage: scripts/bootstrap_dev.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
VENV="$ROOT/.venv/ecae-python"

"$PYTHON_BIN" -m venv --clear "$VENV"
"$VENV/bin/python" -m pip install --quiet --upgrade pip
"$VENV/bin/python" -m pip install --quiet -r "$ROOT/requirements-dev.txt"

"$VENV/bin/python" - <<'PY'
import jsonschema, yaml, cryptography
print("validation deps ok:", jsonschema.__version__, yaml.__version__, cryptography.__version__)
PY
echo "bootstrap done: $VENV/bin/python"