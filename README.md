# NyxSynth External Validator Onboarding Kit (Multi-Operator Soak Test)

This kit lets independent infrastructure operators join the **NyxSynth Public Testnet** in under 2 minutes with an isolated anti-slashing signer enclave (`bcp/hsm.py`) — **zero NDA required** for the public testnet binary.

## Hardware Requirements
- **CPU:** 2 vCPU minimum (x86_64 or ARM64; 4 vCPU recommended)
- **RAM:** 4 GB minimum (8 GB recommended)
- **Disk:** 40 GB SSD minimum (with daily SQLite compaction enabled)
- **Network:** Open TCP `9100` (P2P gossip); keep `8100` (RPC/health) behind reverse proxy or firewall

## 1-Command Startup
```bash
export NYX_NODE_ID="org-region-val-01"
bash join-testnet.sh
```
`join-testnet.sh` automatically generates your local `0600` PQ identity seed (`./hsm/seed.key`) and `NYX_HSM_SECRET` in `.env`, starts `nyx-hsm-enclave` + `nyx-validator`, and verifies `/health` on port `8100`.

## Verify Health & Peer Mesh
```bash
curl -s http://127.0.0.1:8100/health
```
Live cluster status is visible on [explorer.nyxsynth.com](https://explorer.nyxsynth.com/).

## Offline Multi-Party Genesis Ceremony Commands
```bash
# 1. Generate offline dual-signed gentx (exports zero private keys)
python run_bcp.py gentx-create \
  --chain-id nyxsynth-testnet-2 \
  --node-id "$NYX_NODE_ID" \
  --seed-file ./hsm/seed.key \
  --wallet-file ./operator.keystore.json \
  --stake 5000 \
  --commission-bps 800 \
  --region eu-west \
  --p2p-endpoint "YOUR_IP:9100" \
  --out "./gentx-${NYX_NODE_ID}.json"

# 2. Co-sign assembled genesis.json offline
python run_bcp.py genesis-cosign \
  --genesis ./genesis.json \
  --node-id "$NYX_NODE_ID" \
  --seed-file ./hsm/seed.key \
  --out "./cosig-${NYX_NODE_ID}.json"
```

## Anti-Slashing & Key Isolation
- Validator signing keys and double-sign watermarks live inside the isolated `nyx-hsm-enclave` container (`./hsm`), separate from the main validator node state (`nyx_val_data`).
- Testnet `NYX` has zero monetary value and is non-transferable.
