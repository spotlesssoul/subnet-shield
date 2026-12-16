"""Incentive-gaming detectors over a simulated subnet snapshot.

Each detector returns per-actor evidence with a 0-100 risk score and
human-readable reasons. Thresholds are tuned on the synthetic
scenarios in this repo; they are starting points for real subnet
data, not calibrated production values (see README limitations).
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field

from .model import Subnet


@dataclass
class Finding:
    actor: str            # "miner:3" / "validator:7"
    detector: str
    score: float          # 0-100
    reasons: list[str] = field(default_factory=list)

    @property
    def severity(self) -> str:
        if self.score >= 75:
            return "high"
        if self.score >= 45:
            return "medium"
        return "low"


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def pearson(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or len(a) < 3:
        return 0.0
    ma, mb = statistics.fmean(a), statistics.fmean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = math.sqrt(sum((x - ma) ** 2 for x in a))
    db = math.sqrt(sum((y - mb) ** 2 for y in b))
    if da == 0 or db == 0:
        return 0.0
    return num / (da * db)


def detect_weight_copying(subnet: Subnet, threshold: float = 0.995) -> list[Finding]:
    """Flag validators whose weight vector is a near-exact copy of
    another validator's previous-tempo vector (lagged copy), which
    honest independent measurement noise does not produce."""
    findings = []
    for v in subnet.validators:
        if len(v.weight_history) < 2:
            continue
        best_sim, best_src = 0.0, None
        for other in subnet.validators:
            if other.uid == v.uid or len(other.weight_history) < 2:
                continue
            sim = cosine(v.weights, other.weight_history[-2])
            if sim > best_sim:
                best_sim, best_src = sim, other.uid
        if best_sim >= threshold:
            score = min(100.0, 60 + (best_sim - threshold) * 8000)
            findings.append(Finding(
                actor=f"validator:{v.uid}", detector="weight_copying",
                score=round(score, 1),
                reasons=[f"cosine {best_sim:.5f} vs validator:{best_src} "
                         f"previous-tempo weights (threshold {threshold})"],
            ))
    return findings


def detect_collusion(subnet: Subnet, boost_threshold: float = 3.0) -> list[Finding]:
    """Flag miners whose weight from a small validator subset is far
    above what the median validator assigns (ring boosting), and the
    validators doing the boosting."""
    findings = []
    n_val = len(subnet.validators)
    for miner in subnet.miners:
        weights = [v.weights[miner.uid] for v in subnet.validators if v.weights]
        if len(weights) < 4:
            continue
        median_w = statistics.median(weights)
        top = sorted(weights, reverse=True)[: max(2, n_val // 3)]
        top_mean = statistics.fmean(top)
        if median_w > 0 and top_mean / median_w >= boost_threshold and top_mean > 0.03:
            ratio = top_mean / median_w
            findings.append(Finding(
                actor=f"miner:{miner.uid}", detector="collusion_boost",
                score=round(min(100.0, 40 + ratio * 8), 1),
                reasons=[f"top-validator mean weight {top_mean:.4f} is "
                         f"{ratio:.1f}x the median validator weight {median_w:.4f}"],
            ))
    # Validators whose weight mass on boosted miners is an outlier.
    boosted = {int(f.actor.split(":")[1]) for f in findings}
    if boosted:
        for v in subnet.validators:
            mass = sum(v.weights[uid] for uid in boosted)
            peers = [sum(o.weights[uid] for uid in boosted)
                     for o in subnet.validators if o.uid != v.uid]
            peer_median = statistics.median(peers) if peers else 0.0
            if mass > 0.15 and peer_median > 0 and mass / peer_median >= 2.5:
                findings.append(Finding(
                    actor=f"validator:{v.uid}", detector="collusion_ring",
                    score=round(min(100.0, 45 + (mass / peer_median) * 10), 1),
                    reasons=[f"weight mass {mass:.3f} on boosted miners "
                             f"{sorted(boosted)}, {mass / peer_median:.1f}x peer median"],
                ))
    return findings


def detect_sybil(subnet: Subnet, threshold: float = 0.97) -> list[Finding]:
    """Flag miner clusters whose output series are near-perfectly
    correlated — clones of one work product, unlike independent miners."""
    findings = []
    flagged: dict[int, list[int]] = {}
    for i, a in enumerate(subnet.miners):
        for b in subnet.miners[i + 1:]:
            corr = pearson(a.outputs, b.outputs)
            if corr >= threshold:
                flagged.setdefault(a.uid, []).append(b.uid)
                flagged.setdefault(b.uid, []).append(a.uid)
    for uid, peers in sorted(flagged.items()):
        findings.append(Finding(
            actor=f"miner:{uid}", detector="sybil_clone",
            score=round(min(100.0, 55 + len(peers) * 12), 1),
            reasons=[f"output correlation >= {threshold} with miners {sorted(peers)}"],
        ))
    return findings


def detect_lazy(subnet: Subnet) -> list[Finding]:
    """Flag constant-output miners and validators that never update."""
    findings = []
    for miner in subnet.miners:
        if len(miner.outputs) >= 5 and statistics.pstdev(miner.outputs) < 1e-9:
            findings.append(Finding(
                actor=f"miner:{miner.uid}", detector="lazy_miner", score=70.0,
                reasons=[f"identical output {miner.outputs[0]:.2f} for "
                         f"{len(miner.outputs)} tempos (zero variance)"],
            ))
    for v in subnet.validators:
        if len(v.weight_history) >= 5:
            changes = [
                1 - cosine(v.weight_history[i], v.weight_history[i - 1])
                for i in range(1, len(v.weight_history))
            ]
            if max(changes) < 1e-9:
                findings.append(Finding(
                    actor=f"validator:{v.uid}", detector="lazy_validator",
                    score=65.0,
                    reasons=[f"weight vector unchanged for "
                             f"{len(v.weight_history)} tempos"],
                ))
    return findings


DETECTORS = (detect_weight_copying, detect_collusion, detect_sybil, detect_lazy)


def analyze(subnet: Subnet) -> list[Finding]:
    findings: list[Finding] = []
    for detector in DETECTORS:
        findings.extend(detector(subnet))
    return sorted(findings, key=lambda f: -f.score)


def risk_by_actor(findings: list[Finding]) -> dict[str, float]:
    """Combine findings per actor: max score plus a small bonus per
    additional independent detector, capped at 100."""
    by_actor: dict[str, list[Finding]] = {}
    for f in findings:
        by_actor.setdefault(f.actor, []).append(f)
    risk = {}
    for actor, fs in by_actor.items():
        base = max(f.score for f in fs)
        bonus = 5 * (len({f.detector for f in fs}) - 1)
        risk[actor] = round(min(100.0, base + bonus), 1)
    return dict(sorted(risk.items(), key=lambda kv: -kv[1]))
