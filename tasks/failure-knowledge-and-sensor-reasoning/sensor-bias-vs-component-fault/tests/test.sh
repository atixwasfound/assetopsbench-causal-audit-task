#!/usr/bin/env bash
set -euo pipefail

OUTPUT_PATH="${OUTPUT_PATH:-/app/output/diagnosis.json}"
VERIFIER_LOG_DIR="${VERIFIER_LOG_DIR:-/logs/verifier}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

mkdir -p "${VERIFIER_LOG_DIR}"
DIAGNOSTICS_PATH="${VERIFIER_LOG_DIR}/diagnostics.json"
REWARD_PATH="${VERIFIER_LOG_DIR}/reward.txt"

python3 "${SCRIPT_DIR}/verify.py" "${OUTPUT_PATH}" "${DIAGNOSTICS_PATH}"
python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); open(sys.argv[2], "w").write(str(int(d["reward"])) + "\n")' \
  "${DIAGNOSTICS_PATH}" "${REWARD_PATH}"
