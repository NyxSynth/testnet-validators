# NyxSynth (`NYX`) Node Operator & Exchange Integration Guide

This guide documents the exact node RPC surface, finality guarantees, native asset specification, and signing architecture for institutional validators, custodians, and exchange engineering teams integrating **NyxSynth (`NYX`)**.

---

## 1. Native Asset & Monetary Policy Specification

Live machine-readable endpoint: `https://explorer.nyxsynth.com/api/monetary-policy`

| Parameter | Mainnet Specification | Notes |
| :--- | :--- | :--- |
| **Ticker / Asset** | `NYX` | Native Layer-1 utility and AI-agent settlement asset |
| **Fixed Genesis Supply** | `1,000,000,000 NYX` | `0%` inflation (`inflation_bps = 0`), no minting admin key |
| **Mainnet Precision** | `9` decimals (`nNYX`) | `1 NYX = 1,000,000,000 nNYX`; max `10^18` fits signed `int64` |
| **Ongoing Fee Split** | `70%` validator / `20%` permanent burn / `10%` treasury | Enforced deterministically in consensus (`7000 / 2000 / 1000` bps) |
| **Address Format** | Self-certified `bcp1...` | Derived from post-quantum public key hash |
| **Post-Quantum Signatures** | NIST FIPS 204 (`ML-DSA-65`) + FIPS 203 (`ML-KEM-768`) + FIPS 205 (`SLH-DSA`) | Zero-dependency Go 1.27 reference verifier in `NyxSynth/nyxsynth-pqc-x402-bench` |
| **Ledger Transparency** | 100% transparent public ledger | Zero privacy-coin or transaction-obfuscation features |

*Note: Public Testnet v1 operates with zero-value test tokens (`6` decimals `uNYX`). Mainnet genesis (`nyxsynth-mainnet-1`) uses pure `int64` `9`-decimal `nNYX` accounting.*

---

## 2. Consensus & Finality Guarantees

- **Deterministic 1-Block BFT Finality:** NyxSynth uses a formally verified Byzantine Fault Tolerant consensus protocol (checked across `12,192` TLA+ states with `0` safety violations).
- **Deposit Confirmation Depth:** Once a block commits with `>= 2f + 1` active validator signatures, finality is deterministic with no probabilistic chain reorganizations. Exchanges typically credit deposits after `1` to `3` committed blocks once verified by their own local node.
- **Double-Sign Protection:** Validator keys run inside a dedicated `nyx-hsm-enclave` container (port `9400` on an internal-only Docker bridge) backed by persistent SQLite signing watermarks (`/hsm/hsm_watermarks.db`).

---

## 3. Node HTTP / JSON-RPC Reference (Port `8100`)

Keep port `8100` bound to localhost or behind an authenticated reverse proxy. Do not expose unauthenticated write routes to the public internet.

### Read-Only Indexing & Monitoring Endpoints

| Method & Path | Purpose | Auth Required |
| :--- | :--- | :--- |
| `GET /health` (or `/state`) | Node liveness, current height, peer count, chain ID, and sync snapshot | No |
| `GET /metrics` | Prometheus `text/plain; version=0.0.4` telemetry for Grafana/Alertmanager | No |
| `GET /validators` | Active validator set, slashed set, PKI pins, and dynamic join/exit counters | No |
| `GET /peers/dht` | P2P mesh and Kademlia DHT peer summary | No |
| `GET /account/<bcp1_address>` | Balance, nonce, and account state for a `bcp1...` address | No |
| `GET /mandate/<mandate_id>` | Agent spending-cap mandate status, remaining allowance, and revocation state | No |
| `GET /explorer/blocks?limit=20` | Recent committed block summaries (`limit` `1` to `50`) | No |
| `GET /explorer/block/<height>` | Full committed block summary by integer height (`>= 1`) | No |
| `GET /explorer/txs?limit=25` | Recent committed transactions (`limit` `1` to `100`) | No |
| `GET /explorer/tx/<tx_id>` | Transaction lookup by canonical transaction ID | No |
| `GET /economics` | Live burned supply, treasury balance, and fee-split counters | No |
| `GET /blocks?from=1&limit=100` | Paginated full block stream for bulk archival indexers | Node Auth |
| `GET /snapshot` | Signed state snapshot export for fast recovery | Node Auth |

### Signed Transaction Broadcast Endpoint

| Method & Path | Purpose | Auth Model |
| :--- | :--- | :--- |
| `POST /tx/signed` | Broadcast an externally signed `bcp1...` transaction (`{"tx": {...}, "auth": {...}}`) | Cryptographically authenticated via sender's `ML-DSA-65` signature |

Offline cold-storage wallets sign canonical transaction payloads on air-gapped hardware and submit only the signed JSON envelope to `POST /tx/signed`. Private keys never leave the signing boundary.

---

## 4. Recommended Exchange / Custodian Topology

1. **Public P2P Sentry / Sync Node:** Runs `nyx-validator` (non-validating sync mode or sentry) with TCP `9100` open for P2P gossip and port `8100` accessible only over private VPC networking.
2. **Deposit Indexer Worker:** Polls `GET /health` for latest committed height, walks sequential heights via `GET /explorer/block/<height>`, verifies recipient `bcp1...` deposit addresses, and cross-checks `GET /explorer/tx/<tx_id>`.
3. **Offline Withdrawal Signer:** Builds unsigned transfer payloads inside the hot coordinator, passes them to an air-gapped `ML-DSA-65` signer, and broadcasts via `POST /tx/signed`.
4. **Monitoring & Alerting:** Scrape `GET /metrics` with Prometheus every `15s` and alert if block height stalls for more than `30s` or active peer count drops below `2`.

---

## 5. Quick Local Verification

After running `bash join-testnet.sh`, run:

```bash
bash verify-node.sh
```

For validator onboarding, genesis ceremony coordination, or exchange integration questions, reach our engineering team asynchronously at `contact@nyxsynth.com`.

## Machine-Readable Discovery & SDK Endpoints

- **x402 Payment Discovery Manifest:** `https://platform.nyxsynth.com/.well-known/x402` and `https://explorer.nyxsynth.com/.well-known/x402`
- **Google A2A Agent Card:** `https://platform.nyxsynth.com/.well-known/agent.json` and `https://explorer.nyxsynth.com/.well-known/agent.json`
- **LLM Context (`llms.txt`):** `https://platform.nyxsynth.com/llms.txt` and `https://explorer.nyxsynth.com/llms.txt`
- **OpenAPI 3.1 Spec:** `https://platform.nyxsynth.com/api/openapi.json`
- **Zero-Dependency Python HTTP 402 SDK + MCP Server (`v0.2.7`):** `pip install nyxsynth-mcp` (`https://pypi.org/project/nyxsynth-mcp/`)
- **Browser Red-Team & SQLite WAL Crash-Recovery Sandbox:** `https://platform.nyxsynth.com/arena`
