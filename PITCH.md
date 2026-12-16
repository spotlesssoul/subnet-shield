# Subnet Shield — pitch draft (Track 2: Tools & Infrastructure)

**Problem.** Subnet emissions flow through validator weights, so the
cheapest way to earn is often to game the weights, not to do the work:
copy another validator's weights, collude to boost your own miners,
run Sybil clones of one miner, or go lazy and collect anyway. Subnet
owners see weight matrices and miner outputs — but spotting gaming in
them by eye does not scale.

**Solution.** Subnet Shield is a local simulator + detector suite. It
models a subnet (miners, validators, per-tempo weight/output history),
injects each gaming strategy as a labeled scenario, and detects it
from observable signals only: lagged weight-vector cosine similarity
(weight-copying), subset-vs-median weight ratios (collusion rings),
output-series correlation (Sybil clones), and zero-variance behavior
(lazy actors). Every finding ships with a 0–100 risk score and the
concrete evidence behind it, in text, JSON, or an HTML dashboard.

**Proof.** Deterministic, dependency-free Python. Ground-truth tests:
the honest baseline stays clean (0 false positives across 20 seeds)
while every injected attack is flagged (20/20 seeds per scenario).
`python3 -m subnet_shield --scenario mixed` shows all four attack
classes caught in one run.

**Honest scope.** Synthetic data only — no live-chain claims yet.
Thresholds are simulation-tuned starting points; the roadmap is
read-only metagraph ingestion and per-subnet calibration so owners
can triage real weight history with the same detectors.

**Why Track 2.** It is tooling for subnet owners and validators:
infrastructure that protects emission integrity across every subnet,
not a single subnet's product.
