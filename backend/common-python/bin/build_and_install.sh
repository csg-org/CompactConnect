#!/bin/bash
# Assemble the runtime tree, build the local common-lambdas wheel and sdist, then install the wheel.
set -euo pipefail

cd "$(dirname "$0")/.."
python3 bin/assemble_runtime.py
python3 -m build --outdir dist
python3 -m pip install --force-reinstall --no-deps dist/common_lambdas-0.1.0-py3-none-any.whl
