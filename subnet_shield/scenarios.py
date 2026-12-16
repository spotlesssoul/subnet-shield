"""Simulation engine + attack scenarios.

Each scenario starts from the same honest baseline and injects one
class of incentive gaming, so detectors can be evaluated against a
known ground truth:

- honest:        no gaming (negative control)
- weight_copy:   one validator copies another's previous-tempo weights
- collusion:     a ring of validators boosts a set of weak miners
- sybil:         one operator runs several clone miners
- lazy:          a miner returns constant output; a validator never
                 updates its weights
- mixed:         weight_copy + collusion + sybil + lazy together
"""
from __future__ import annotations

import random

from .model import Miner, Subnet, Validator, build_subnet, normalize

SCENARIOS = ("honest", "weight_copy", "collusion", "sybil", "lazy", "mixed")


def _miner_output(miner: Miner, rng: random.Random, shared_noise: dict) -> float:
    if miner.kind == "lazy":
        return 0.30  # constant, effort-free output
    if miner.kind == "sybil" and miner.group is not None:
        # Clones share the operator's single work product: identical
        # noise draw per group per tempo (keyed by tempo via caller).
        noise = shared_noise[miner.group]
        return max(0.0, min(1.0, miner.quality + noise))
    return max(0.0, min(1.0, miner.quality + rng.gauss(0, 0.05)))


def _honest_weights(subnet: Subnet, rng: random.Random) -> list[float]:
    # Validators observe miner output with independent measurement noise.
    observed = []
    for miner in subnet.miners:
        latest = miner.outputs[-1] if miner.outputs else miner.quality
        observed.append(max(0.0, latest + rng.gauss(0, 0.04)) ** 2)
    return normalize(observed)


def _colluder_weights(subnet: Subnet, rng: random.Random, ring_miners: set[int]) -> list[float]:
    base = _honest_weights(subnet, rng)
    boosted = list(base)
    for uid in ring_miners:
        boosted[uid] += 0.18  # ring members inflate each other's miners
    return normalize(boosted)


def run_scenario(name: str, tempos: int = 30, seed: int = 42) -> Subnet:
    if name not in SCENARIOS:
        raise ValueError(f"unknown scenario {name!r}; choose from {SCENARIOS}")
    subnet, rng = build_subnet(seed=seed)

    ring_miners: set[int] = set()
    if name in ("weight_copy", "mixed"):
        copier = subnet.validators[-1]
        copier.kind = "copier"
        copier.copies = 0
    if name in ("collusion", "mixed"):
        # Three weakest miners are the ring's own; three validators collude.
        weakest = sorted(subnet.miners, key=lambda m: m.quality)[:3]
        ring_miners = {m.uid for m in weakest}
        for v in subnet.validators[1:4]:
            v.kind = "colluder"
            v.ring = 0
    if name in ("sybil", "mixed"):
        # Four clone miners appended by one operator, same latent quality.
        base_uid = len(subnet.miners)
        for i in range(4):
            subnet.miners.append(
                Miner(uid=base_uid + i, quality=0.62, kind="sybil", group=0)
            )
    if name in ("lazy", "mixed"):
        subnet.miners[5].kind = "lazy"
        subnet.validators[-2].kind = "lazy"

    for _ in range(tempos):
        shared_noise = {0: rng.gauss(0, 0.05)}
        for miner in subnet.miners:
            miner.outputs.append(_miner_output(miner, rng, shared_noise))
        for validator in subnet.validators:
            if validator.kind == "copier" and validator.copies is not None:
                source = subnet.validators[validator.copies]
                if len(source.weight_history) >= 2:
                    # Source already published this tempo; a copier can
                    # only mirror the previous tempo's vector.
                    prev = source.weight_history[-2]
                    copied = [max(0.0, w + rng.gauss(0, 0.0002)) for w in prev]
                    validator.weight_history.append(normalize(copied))
                else:
                    validator.weight_history.append(_honest_weights(subnet, rng))
            elif validator.kind == "colluder":
                validator.weight_history.append(
                    _colluder_weights(subnet, rng, ring_miners)
                )
            elif validator.kind == "lazy" and validator.weight_history:
                validator.weight_history.append(list(validator.weight_history[-1]))
            else:
                validator.weight_history.append(_honest_weights(subnet, rng))
        subnet.tempos += 1
    return subnet
