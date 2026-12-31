#!/usr/bin/env bash
set -euo pipefail

NODE_ID="${NYX_NODE_ID:-ext-val-$(hostname -s 2>/dev/null | tr -cd 'a-zA-Z0-9-' | head -c 16 || echo 01)}"
CHAIN_ID="${NYX_CHAIN_ID:-nyxsynth-testnet-2}"
P2P_SEEDS="${NYX_P2P_SEEDS:-platform.nyxsynth.com:9100}"

mkdir -p ./hsm
chmod 700 ./hsm

if [ ! -f ./hsm/seed.key ]; then
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 32 > ./hsm/seed.key
  else
    python3 -c 'import secrets; print(secrets.token_hex(32))' > ./hsm/seed.key
  fi
  chmod 600 ./hsm/seed.key
  echo "[OK] Generated new 0600 PQ validator seed at ./hsm/seed.key"
fi

if [ ! -f .env ]; then
  if command -v openssl >/dev/null 2>&1; then
    HSM_SECRET="$(openssl rand -hex 24)"
  else
    HSM_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
  fi
  cat > .env <<EOF
NYX_NODE_ID=${NODE_ID}
NYX_CHAIN_ID=${CHAIN_ID}
NYX_P2P_SEEDS=${P2P_SEEDS}
NYX_HSM_SECRET=${HSM_SECRET}
NYX_COMMISSION_BPS=800
EOF
  chmod 600 .env
  echo "[OK] Wrote 0600 .env for node '${NODE_ID}' on '${CHAIN_ID}'"
fi

docker compose -f docker-compose.validator.yml up -d
echo "[OK] Containers started. Checking local health on http://127.0.0.1:8100/health ..."
sleep 3
curl -s http://127.0.0.1:8100/health || echo "[INFO] Node still initializing — run 'docker logs -f nyx-ext-validator' to follow sync."
echo ""
