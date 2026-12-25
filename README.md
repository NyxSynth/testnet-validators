# NyxSynth External Validator & Node Operator Kit

[![Live Block Height](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fexplorer.nyxsynth.com%2Fapi%2Foverview&query=%24.state.height&label=Live_Testnet_Block&color=2d7dff)](https://explorer.nyxsynth.com/) ![Fixed Supply](https://img.shields.io/badge/Mainnet_Cap-1B_NYX_%7C_0%25_Inflation-29d398?style=flat) ![Zero NDA](https://img.shields.io/badge/Testnet_Binary-Zero_NDA_%7C_GHCR-29d398?style=flat) ![Specs](https://img.shields.io/badge/Min_Spec-2_vCPU_%7C_4GB_RAM_%7C_40GB_SSD-090c14?style=flat)

This open MIT kit lets independent infrastructure operators across Asia-Pacific, Africa, Latin America, MENA, Europe, and North America join the **NyxSynth Public Testnet** in under 2 minutes with an isolated anti-slashing signer enclave (`bcp/hsm.py`) and zero NDA required.

For deposit/withdrawal RPC specs, Prometheus monitoring, deterministic 1-block finality, and cold-signing architecture, see [EXCHANGE_AND_OPERATOR_GUIDE.md](EXCHANGE_AND_OPERATOR_GUIDE.md).

## Hardware Requirements
- **CPU:** 2 vCPU minimum (`x86_64` or `ARM64`; 4 vCPU recommended)
- **RAM:** 4 GB minimum (8 GB recommended)
- **Disk:** 40 GB SSD minimum (with daily SQLite compaction enabled)
- **Network:** Open TCP `9100` (P2P gossip); keep `8100` (RPC/health) behind a reverse proxy or firewall

## 1-Command Startup
```bash
export NYX_NODE_ID="org-region-val-01"
bash join-testnet.sh
```
`join-testnet.sh` automatically generates your local `0600` post-quantum identity seed (`./hsm/seed.key`) and `NYX_HSM_SECRET` in `.env`, starts `nyx-hsm-enclave` + `nyx-validator`, and checks `/health` on port `8100`.

## Verify Health, Sync & Peer Mesh
```bash
bash verify-node.sh
```
Or query directly:
```bash
curl -s http://127.0.0.1:8100/health
curl -s http://127.0.0.1:8100/validators
```
Live cluster status and monetary policy metrics are visible at [explorer.nyxsynth.com](https://explorer.nyxsynth.com/) and [explorer.nyxsynth.com/api/monetary-policy](https://explorer.nyxsynth.com/api/monetary-policy).

## Offline Multi-Party Genesis Ceremony Commands
Use your regional tag (for example `ap-northeast`, `ap-southeast`, `me-central`, `af-west`, `af-south`, `sa-east`, `eu-west`, or `us-east`):

```bash
# 1. Generate offline dual-signed gentx (exports zero private keys)
python run_bcp.py gentx-create \
  --chain-id nyxsynth-testnet-2 \
  --node-id "$NYX_NODE_ID" \
  --seed-file ./hsm/seed.key \
  --wallet-file ./operator.keystore.json \
  --stake 5000 \
  --commission-bps 800 \
  --region ap-northeast \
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
- Validator signing keys and double-sign watermarks live inside the isolated `nyx-hsm-enclave` container (`./hsm`), completely separate from the main validator node state (`nyx_val_data`).
- Testnet `NYX` has zero monetary value and is strictly non-transferable.
- Questions or gentx submissions: open a PR in `gentx/` or email `contact@nyxsynth.com`.

## Machine-Readable Context
- `llms.txt`: https://platform.nyxsynth.com/llms.txt
- Python SDK & MCP Server (PyPI, zero dependencies): `pip install nyxsynth-mcp` (https://pypi.org/project/nyxsynth-mcp/)
