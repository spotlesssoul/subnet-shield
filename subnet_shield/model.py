"""Core data model for the Subnet Shield simulator.

Everything here is synthetic and local: no chain connection, no funds,
no real Bittensor data. The model mirrors the shape of a Bittensor
subnet closely enough to exercise incentive-gaming detectors:

- Miners produce an observable output score each tempo.
- Validators publish a weight vector over miners each tempo.
- Emissions would follow stake-weighted consensus of those weights;
  we only need the weight matrix and output history for detection.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field


@dataclass
class Miner:
    uid: int
    quality: float                 # latent true skill in [0, 1]
    kind: str = "honest"           # honest | sybil | lazy
    group: int | None = None       # sybil group id, if any
    outputs: list[float] = field(default_factory=list)


@dataclass
class Validator:
    uid: int
    stake: float
    kind: str = "honest"           # honest | copier | colluder | lazy
    copies: int | None = None      # validator uid being copied
    ring: int | None = None        # collusion ring id, if any
    weight_history: list[list[float]] = field(default_factory=list)

    @property
    def weights(self) -> list[float]:
        return self.weight_history[-1] if self.weight_history else []


@dataclass
class Subnet:
    miners: list[Miner]
    validators: list[Validator]
    tempos: int = 0

    def miner(self, uid: int) -> Miner:
        return self.miners[uid]

    def validator(self, uid: int) -> Validator:
        return self.validators[uid]


def normalize(vec: list[float]) -> list[float]:
    total = sum(vec)
    if total <= 0:
        return [0.0] * len(vec)
    return [v / total for v in vec]


def build_subnet(
    n_miners: int = 24,
    n_validators: int = 10,
    seed: int = 42,
) -> tuple[Subnet, random.Random]:
    """Create an all-honest baseline subnet with deterministic randomness."""
    rng = random.Random(seed)
    miners = [
        Miner(uid=i, quality=round(rng.uniform(0.15, 0.95), 4))
        for i in range(n_miners)
    ]
    validators = [
        Validator(uid=i, stake=round(rng.uniform(1_000, 50_000), 2))
        for i in range(n_validators)
    ]
    return Subnet(miners=miners, validators=validators), rng
