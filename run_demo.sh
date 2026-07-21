#!/usr/bin/env sh
set -eu

PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$PROJECT_DIR"

PYTHON_BIN=${PYTHON_BIN:-python3}
if [ -x "$PROJECT_DIR/.venv/bin/python" ]; then
  DEMO_PYTHON="$PROJECT_DIR/.venv/bin/python"
else
  "$PYTHON_BIN" -m venv "$PROJECT_DIR/.venv"
  DEMO_PYTHON="$PROJECT_DIR/.venv/bin/python"
  "$DEMO_PYTHON" -m pip install --upgrade pip
  "$DEMO_PYTHON" -m pip install -e .
fi

export DEMO_MODE=true
export PHYSICAL_EXECUTION_ENABLED=false
export OPENAI_MODEL=${OPENAI_MODEL:-gpt-5.6-sol}
export PLOTTER_DATA_DIR=${PLOTTER_DATA_DIR:-$PROJECT_DIR/data}

if [ "${1:-}" = "--self-test" ]; then
  shift
  exec "$DEMO_PYTHON" -m app.demo --self-test "$@"
fi

exec "$DEMO_PYTHON" -m app.main "$@"

