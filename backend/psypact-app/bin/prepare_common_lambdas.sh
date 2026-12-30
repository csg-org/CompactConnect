#!/bin/bash
# Build the local common-lambdas wheel and copy it into the common layer entry.
# When the package is public, stop building and vendoring this wheel.
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
COMMON_PYTHON="$(cd "$APP_DIR/../common-python" && pwd)"
WHEEL_NAME="common_lambdas-0.1.0-py3-none-any.whl"

python3 "$COMMON_PYTHON/bin/assemble_runtime.py"
python3 -c 'import build' 2>/dev/null || python3 -m pip install build
(
  cd "$COMMON_PYTHON"
  python3 -m build --outdir dist
)
mkdir -p "$APP_DIR/lambdas/python/common"
cp "$COMMON_PYTHON/dist/$WHEEL_NAME" "$APP_DIR/lambdas/python/common/$WHEEL_NAME"
