#!/usr/bin/env bash
set -euo pipefail

RPC_URL="${NYX_RPC_URL:-http://127.0.0.1:8100}"

echo "Checking NyxSynth node at ${RPC_URL} ..."

HEALTH_JSON="$(curl -fsS --max-time 5 "${RPC_URL}/health")"
echo "[OK] /health reachable"

VAL_JSON="$(curl -fsS --max-time 5 "${RPC_URL}/validators")"
echo "[OK] /validators reachable"

METRICS_LINES="$(curl -fsS --max-time 5 "${RPC_URL}/metrics" | wc -l | tr -d ' ')"
echo "[OK] /metrics reachable (${METRICS_LINES} lines)"

python3 - "${HEALTH_JSON}" "${VAL_JSON}" <<'PY'
import json, sys

health = json.loads(sys.argv[1])
vals = json.loads(sys.argv[2])

height = health.get("height", health.get("block_height", "unknown"))
node_id = health.get("node_id", health.get("id", "unknown"))
chain_id = health.get("chain_id", "unknown")
active = vals.get("active", [])
slashed = vals.get("slashed", [])

print(f"Node ID:           {node_id}")
print(f"Chain ID:          {chain_id}")
print(f"Committed Height:  {height}")
print(f"Active Validators: {len(active)}")
print(f"Slashed Set:       {len(slashed)}")
PY
