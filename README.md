# NyxSynth External Validator Onboarding Kit (Multi-Operator Soak Test)

This kit lets independent infrastructure operators join the **NyxSynth Public Testnet** in under 2 minutes with an isolated anti-slashing signer enclave (`bcp/hsm.py`) — **zero NDA required** for the public testnet binary.

## Verified Public Container Image (Zero Private Docs / Zero Web Assets)
- **Tags:** `ghcr.io/nyxsynth/bcp-node:validator-v2.0.2`, `:testnet-v2`, `:sha-74707fdcc93c` (public anonymous `HTTP 200` pull)
- **Source Commit SHA:** `74707fdcc93cbc68ff21c054521e0653ba0295db` (tag `validator-v2.0.2`)
- **Pinned OCI Index Digest:** `sha256:bce066f4b62ba3738476cfef8bc65a1527f5c52a28fac904cd08e22955de1556`
- **`linux/amd64` Manifest Digest:** `sha256:96ecb8182e389a58904db74bc1f7a0679019e1f96ec33132b9aaf8fc7c7a907f`
- **OCI Attestation Manifest Digest:** `sha256:ace8f42876bc6415d079b829153264208fab422c959109e45f77c3b2ee98f3b2`
- **Keyless Sigstore Cosign Signature Tag:** `sha256-bce066f4b62ba3738476cfef8bc65a1527f5c52a28fac904cd08e22955de1556.sig` (`sha256:ba0f9b3f0ec64dcef5c0c8d3c38f6b273ef46d9b7bcc330e51f658bf5df819e1`)
- **Includes (v2.0.2 pre-genesis fixes):** Genesis `body.pki.nodes` pinning and strict mode (BitNordic), consensus payload binding validation in `bcp/hsm.py` (BitNordic), Compose `ENTRYPOINT` cleanup and `127.0.0.1:8100` RPC bind (KonsorTech), `NYX_ADVERTISE_HOST` and genesis `p2p_endpoint` peer seeding (Indonode), plus all v2.0.1 zero-trust HSM proxy and bounded vote safeguards.
- **Network Labels:** The live 4-node reference cluster runs as **`nyxsynth-testnet-1`** (`explorer.nyxsynth.com`). Multi-operator soak genesis launches separately as **`nyxsynth-testnet-2`**.

```bash
# Verify keyless Sigstore signature (GitHub Actions OIDC)
cosign verify \
  --certificate-identity-regexp "^https://github.com/NyxSynth/nyxsynth-bcp/\.github/workflows/publish-validator-image\.yml@refs/tags/validator-v2\.0\.2$" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  ghcr.io/nyxsynth/bcp-node@sha256:bce066f4b62ba3738476cfef8bc65a1527f5c52a28fac904cd08e22955de1556

# Verify & pull pinned public validator image anonymously
docker pull ghcr.io/nyxsynth/bcp-node@sha256:bce066f4b62ba3738476cfef8bc65a1527f5c52a28fac904cd08e22955de1556
docker run --rm ghcr.io/nyxsynth/bcp-node@sha256:bce066f4b62ba3738476cfef8bc65a1527f5c52a28fac904cd08e22955de1556 --help
```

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
Because the image `ENTRYPOINT` is already `["python", "/app/run_bcp.py"]`, pass the subcommand directly when running via Docker (use `python run_bcp.py ...` only from a host Python checkout):
```bash
# 1. Generate offline dual-signed gentx (exports zero private keys)
docker run --rm -v "$(pwd):/work" -w /work \
  ghcr.io/nyxsynth/bcp-node@sha256:bce066f4b62ba3738476cfef8bc65a1527f5c52a28fac904cd08e22955de1556 \
  gentx-create \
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
docker run --rm -v "$(pwd):/work" -w /work \
  ghcr.io/nyxsynth/bcp-node@sha256:bce066f4b62ba3738476cfef8bc65a1527f5c52a28fac904cd08e22955de1556 \
  genesis-cosign \
  --genesis ./genesis/genesis.json \
  --node-id "$NYX_NODE_ID" \
  --seed-file ./hsm/seed.key \
  --out "./cosig-${NYX_NODE_ID}.json"
```

To boot with the sealed genesis file, place it at `./genesis/genesis.json` (already mounted read-only to `/genesis`) and set `NYX_GENESIS_FILE=/genesis/genesis.json` in `.env`. Port `8100` (RPC/health) binds to `127.0.0.1` by default so only TCP `9100` is exposed publicly.

## Anti-Slashing & Key Isolation
- Validator signing keys and double-sign watermarks live inside the isolated `nyx-hsm-enclave` container (`./hsm`), separate from the main validator node state (`nyx_val_data`).
- Testnet `NYX` has zero monetary value and is non-transferable.
