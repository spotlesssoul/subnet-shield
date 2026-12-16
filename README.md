# 🛡️ Subnet Shield

**Simulator + detector for Bittensor subnet incentive gaming.**
Built for the Bittensor Global Hackathon — Track 2 (Tools & Infrastructure)
by spotlesssoul.

Subnet emissions reward miners through validator weights. That creates
well-known gaming strategies. Subnet Shield models a subnet locally,
injects those strategies as labeled scenarios, and detects them from
the same signals a subnet owner can observe: validator weight vectors
over time and miner output series.

## What it detects

| Detector | Signal |
|---|---|
| `weight_copying` | A validator's weight vector is a near-exact copy (cosine ≥ 0.995) of another validator's previous-tempo vector — honest independent measurement noise does not produce this |
| `collusion_boost` / `collusion_ring` | A miner's weight from a small validator subset is ≥ 3× the median validator's weight; ring validators carry outlier weight mass on the boosted miners |
| `sybil_clone` | Miner output series correlated ≥ 0.97 — clones of one work product, unlike independent miners |
| `lazy_miner` / `lazy_validator` | Zero-variance miner output, or a validator weight vector that never changes |

Every finding carries a 0–100 risk score, a severity band, and the
concrete evidence (similarities, ratios, correlations) behind it.

## Quick start

No dependencies — Python 3.10+ standard library only.

```bash
# Mixed attack scenario (all four gaming classes at once)
python3 -m subnet_shield --scenario mixed

# Negative control: honest subnet, expect no findings
python3 -m subnet_shield --scenario honest

# One attack at a time: weight_copy | collusion | sybil | lazy
python3 -m subnet_shield --scenario weight_copy

# Machine-readable report + standalone HTML dashboard
python3 -m subnet_shield --scenario mixed --json
python3 -m subnet_shield --scenario mixed --html dashboard.html

# Deterministic: same seed, same result
python3 -m subnet_shield --scenario mixed --seed 7 --tempos 50
```

## Tests

Ground-truth tests: each injected attack must be flagged, the honest
baseline must stay clean, output must be deterministic per seed.

```bash
python3 -m unittest discover -s tests -v
# Ran 11 tests ... OK
```

Across 20 seeds per scenario: honest baseline produced **0 false
positives**; every attack scenario produced findings on **20/20 seeds**
(measured 2026-12-16 on this codebase).

## How it works

1. **Model** (`subnet_shield/model.py`) — miners with latent quality,
   validators with stake, per-tempo output/weight history.
2. **Scenarios** (`subnet_shield/scenarios.py`) — an honest baseline
   plus one labeled gaming injection per scenario (`mixed` combines
   all four), so detectors are scored against known ground truth.
3. **Detectors** (`subnet_shield/detectors.py`) — pure functions over
   a subnet snapshot; per-actor risk combines independent detectors.
4. **Reports** (`subnet_shield/report.py`) — text, JSON, and a
   dependency-free HTML dashboard.

## Honest limitations

- **Synthetic data only.** This prototype does not connect to the
  Bittensor chain, testnet, or any live subnet, and makes no claim
  about real subnets. It proves the detection logic against labeled
  simulations, nothing more.
- Thresholds (0.995 cosine, 3× boost, 0.97 correlation) are tuned on
  these simulations. Real subnet data has different noise, stake
  distributions, and legitimate correlation (e.g. miners running the
  same open model), so thresholds need calibration before any
  operational use — findings are triage signals, not verdicts.
- Emission economics (Yuma consensus clipping, bonds, dividends) are
  intentionally out of scope for this prototype.

## Roadmap

- Ingest real metagraph/weight history (read-only) and calibrate
  thresholds per subnet.
- Lag analysis for weight-copying (who copies whom, how fast).
- Stake-weighted risk so a high-stake colluder outranks a dust one.
- Alerting for subnet owners when a detector crosses threshold.

## License

MIT
