#!/bin/bash
# Harbor verifier entry point (runs after the agent phase; /tests is injected at verification time).
set -uo pipefail

TESTS_DIR="${TESTS_DIR:-/tests}"
APP_DIR="${APP_DIR:-/app}"
LOGS_DIR="${LOGS_DIR:-/logs/verifier}"
mkdir -p "$LOGS_DIR"

python3 "$TESTS_DIR/verify/run.py" \
  --tests-dir "$TESTS_DIR" \
  --submission "$APP_DIR/submission" \
  --reward-file "$LOGS_DIR/reward.txt" \
  --metrics-out "$LOGS_DIR/metrics.json" 2>&1 | tee "$LOGS_DIR/verifier.log"

exit 0
