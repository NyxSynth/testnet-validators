# Testnet-v2 Genesis Validator `gentx/` Registration

Independent infrastructure operators can register for the **NyxSynth Testnet-v2 30-Day Multi-Operator Soak** by opening a Pull Request adding `gentx/gentx-<your-node-id>.json` generated offline via:

```bash
python run_bcp.py gentx-create \
  --chain-id nyxsynth-testnet-2 \
  --node-id <your-node-id> \
  --seed-file ./hsm/seed.key \
  --wallet-file ./operator.keystore.json \
  --stake 5000 \
  --commission-bps 800 \
  --region <your-region> \
  --p2p-endpoint <your-public-ip>:9100 \
  --out ./gentx-<your-node-id>.json
```

## Compliance & SLA Notice
- Zero private seed material is ever exported by `gentx-create`.
- Testnet `NYX` has **zero monetary value** and is non-transferable.
- Top-performing independent operators meeting objective technical SLAs (`>= 99%` 30-day uptime, zero double-signs, timely upgrade execution) qualify for merit-based Genesis Validator set admission and non-custodial Foundation stake delegation at Mainnet genesis.
