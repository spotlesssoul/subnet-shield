"""Command-line interface: python -m subnet_shield [options]"""
from __future__ import annotations

import argparse
import sys

from .detectors import analyze
from .report import report_html, report_json, report_text
from .scenarios import SCENARIOS, run_scenario


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="subnet-shield",
        description="Simulate Bittensor subnet incentive gaming and detect it. "
                    "Synthetic local data only; no live chain connection.",
    )
    parser.add_argument("--scenario", choices=SCENARIOS, default="mixed",
                        help="attack scenario to simulate (default: mixed)")
    parser.add_argument("--tempos", type=int, default=30,
                        help="number of tempos to simulate (default: 30)")
    parser.add_argument("--seed", type=int, default=42,
                        help="deterministic RNG seed (default: 42)")
    parser.add_argument("--json", action="store_true", help="emit JSON report")
    parser.add_argument("--html", metavar="PATH",
                        help="also write a standalone HTML dashboard to PATH")
    args = parser.parse_args(argv)

    subnet = run_scenario(args.scenario, tempos=args.tempos, seed=args.seed)
    findings = analyze(subnet)
    print(report_json(args.scenario, subnet, findings) if args.json
          else report_text(args.scenario, subnet, findings))
    if args.html:
        with open(args.html, "w", encoding="utf-8") as fh:
            fh.write(report_html(args.scenario, subnet, findings))
        print(f"\nDashboard written to {args.html}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
