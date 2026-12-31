# NyxSynth External Validator Onboarding Kit (Multi-Operator Soak Test)

This kit lets independent infrastructure operators join the **NyxSynth Public Testnet** in under 2 minutes with an isolated anti-slashing signer enclave (`bcp/hsm.py`) — **zero NDA required** for the public testnet binary.

## Verified Public Container Image (Zero Private Docs / Zero Web Assets)
- **Tags:** `ghcr.io/nyxsynth/bcp-node:validator-v2.0.3`, `:testnet-v2`, `:sha-b768bd598d9f` (public anonymous `HTTP 200` pull)
- **Source Commit SHA:** `b768bd598d9f04cea5f12c50751e450ab3e16278` (tag `validator-v2.0.3`)
- **Pinned OCI Index Digest:** `sha256:c0826910cc8c2e11027eb46baade47cee0ba5337deacdc8ba29f9137d13c01af`
- **`linux/amd64` Manifest Digest:** `sha256:2d89344e10461ca343f713f26004181fab6e9e9e19aa59f4384634da351cc7d0`
- **OCI Attestation Manifest Digest:** `sha256:cd59fad6912398ace5bcb59cdbcaf65b660b63ef3a1b758fc69753086ce0c6e2`
- **Keyless Sigstore Cosign Signature Tag:** `sha256-c0826910cc8c2e11027eb46baade47cee0ba5337deacdc8ba29f9137d13c01af.sig` (`sha256:a4bfbe313412fa16ac7249f3b035d6c2e3f0ca2be9e9746a9f0f68f95e3c550a`)
- **Includes (v2.0.3 pre-genesis fixes):** Exact phase-specific consensus payload key-set enforcement (`_PROPOSAL_KEYS`, `_VOTE_KEYS`, `_VC_KEYS`) in `bcp/hsm.py` closing missing `round_num` and `PROPOSAL`-as-`COMMIT` gaps (Indonode & BitNordic), auto-summed `genesis-assemble` total supply (`--total-supply`, defaults to exact sum of `gentx` stakes, e.g. `50,000 NYX` for 10 validators; BitCtrl), plus all v2.0.2 fixes (BitNordic PKI pinning, KonsorTech Compose/`127.0.0.1:8100`, Indonode `NYX_ADVERTISE_HOST` + genesis `p2p_endpoint` seeding).
- **Network Labels:** The live 4-node reference cluster runs as **`nyxsynth-testnet-1`** (`explorer.nyxsynth.com`). Multi-operator soak genesis launches separately as **`nyxsynth-testnet-2`**.

```bash
# Verify keyless Sigstore signature (GitHub Actions OIDC)
cosign verify \
  --certificate-identity-regexp "^https://github.com/NyxSynth/nyxsynth-bcp/\.github/workflows/publish-validator-image\.yml@refs/tags/validator-v2\.0\.3$" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  ghcr.io/nyxsynth/bcp-node@sha256:c0826910cc8c2e11027eb46baade47cee0ba5337deacdc8ba29f9137d13c01af

# Verify & pull pinned public validator image anonymously
docker pull ghcr.io/nyxsynth/bcp-node@sha256:c0826910cc8c2e11027eb46baade47cee0ba5337deacdc8ba29f9137d13c01af
docker run --rm ghcr.io/nyxsynth/bcp-node@sha256:c0826910cc8c2e11027eb46baade47cee0ba5337deacdc8ba29f9137d13c01af --help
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
# 0. Offline seed.key + encrypted operator keystore (without starting validator)
mkdir -p ./hsm && chmod 700 ./hsm
openssl rand -hex 32 > ./hsm/seed.key && chmod 600 ./hsm/seed.key
docker run --rm -v "$(pwd):/work" -w /work \
  ghcr.io/nyxsynth/bcp-node@sha256:c0826910cc8c2e11027eb46baade47cee0ba5337deacdc8ba29f9137d13c01af \
  wallet create --file ./operator.keystore.json

# 1. Generate offline dual-signed gentx (exports zero private keys)
docker run --rm -v "$(pwd):/work" -w /work \
  ghcr.io/nyxsynth/bcp-node@sha256:c0826910cc8c2e11027eb46baade47cee0ba5337deacdc8ba29f9137d13c01af \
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
  ghcr.io/nyxsynth/bcp-node@sha256:c0826910cc8c2e11027eb46baade47cee0ba5337deacdc8ba29f9137d13c01af \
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

## Rolling SQLite Compaction (Optional Daily Maintenance)
Validator state and full block history live in `/data/bcp.db` inside `nyx_val_data`. Over a 30-day soak, operators can run the included stdlib-only compactor (`compact-validator-db.py`), which preserves 100% of state tables plus genesis (`height <= 1`) and the latest `5,000` blocks, verifies row counts and `PRAGMA quick_check` before swapping, and restarts the validator cleanly once the DB exceeds `8.0 GiB`:
```bash
# Preview without stopping the validator
sudo python3 compact-validator-db.py --dry-run

# Daily cron at 03:30 UTC (only compacts once DB exceeds 8 GiB)
30 3 * * * /usr/bin/python3 /opt/nyx-validator/compact-validator-db.py --keep-blocks 5000 --min-gb 8.0 >> /var/log/nyx-compact.log 2>&1
```
Pass `--container`, `--db-path`, or `--health-url ""` if you customized Compose names or RPC bindings.
