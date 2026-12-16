"""Subnet Shield — Bittensor subnet incentive-gaming simulator + detectors.

Synthetic, local, deterministic. Built for the Bittensor Global
Hackathon, Track 2 (Tools & Infrastructure).
"""
from .detectors import Finding, analyze, risk_by_actor
from .scenarios import SCENARIOS, run_scenario

__all__ = ["Finding", "analyze", "risk_by_actor", "SCENARIOS", "run_scenario"]
__version__ = "0.1.0"
