"""Ground-truth tests: each injected attack must be flagged, and the
honest baseline must stay clean (negative control)."""
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from subnet_shield import analyze, risk_by_actor, run_scenario  # noqa: E402
from subnet_shield.report import report_html, report_json, report_text  # noqa: E402


def actors(findings, detector=None):
    return {f.actor for f in findings if detector is None or f.detector == detector}


class TestScenarios(unittest.TestCase):
    def test_honest_baseline_is_clean(self):
        findings = analyze(run_scenario("honest"))
        self.assertEqual(findings, [], f"false positives: {findings}")

    def test_weight_copying_flagged(self):
        subnet = run_scenario("weight_copy")
        copier = next(v for v in subnet.validators if v.kind == "copier")
        findings = analyze(subnet)
        self.assertIn(f"validator:{copier.uid}", actors(findings, "weight_copying"))

    def test_collusion_flagged(self):
        subnet = run_scenario("collusion")
        findings = analyze(subnet)
        boosted = actors(findings, "collusion_boost")
        ring = actors(findings, "collusion_ring")
        self.assertTrue(boosted, "no boosted miner flagged")
        self.assertTrue(ring, "no ring validator flagged")
        colluders = {f"validator:{v.uid}" for v in subnet.validators
                     if v.kind == "colluder"}
        self.assertTrue(ring <= colluders, f"ring flags {ring} not subset of {colluders}")

    def test_sybil_clones_flagged(self):
        subnet = run_scenario("sybil")
        clones = {f"miner:{m.uid}" for m in subnet.miners if m.kind == "sybil"}
        flagged = actors(analyze(subnet), "sybil_clone")
        self.assertEqual(flagged, clones)

    def test_lazy_flagged(self):
        subnet = run_scenario("lazy")
        findings = analyze(subnet)
        self.assertIn("miner:5", actors(findings, "lazy_miner"))
        lazy_val = next(v for v in subnet.validators if v.kind == "lazy")
        self.assertIn(f"validator:{lazy_val.uid}", actors(findings, "lazy_validator"))

    def test_mixed_flags_every_attack_class(self):
        findings = analyze(run_scenario("mixed"))
        detectors = {f.detector for f in findings}
        self.assertTrue(
            {"weight_copying", "collusion_boost", "sybil_clone", "lazy_miner"}
            <= detectors,
            f"missing detector classes, got {detectors}",
        )

    def test_deterministic_seed(self):
        a = report_json("mixed", run_scenario("mixed", seed=7),
                        analyze(run_scenario("mixed", seed=7)))
        b = report_json("mixed", run_scenario("mixed", seed=7),
                        analyze(run_scenario("mixed", seed=7)))
        self.assertEqual(a, b)

    def test_risk_scores_bounded(self):
        for score in risk_by_actor(analyze(run_scenario("mixed"))).values():
            self.assertGreater(score, 0)
            self.assertLessEqual(score, 100)


class TestReports(unittest.TestCase):
    def test_json_report_shape(self):
        subnet = run_scenario("mixed")
        data = json.loads(report_json("mixed", subnet, analyze(subnet)))
        self.assertEqual(data["scenario"], "mixed")
        self.assertIn("synthetic", data["data"])
        self.assertTrue(data["findings"])

    def test_text_and_html_reports(self):
        subnet = run_scenario("honest")
        self.assertIn("No gaming signals", report_text("honest", subnet, []))
        page = report_html("mixed", run_scenario("mixed"),
                           analyze(run_scenario("mixed")))
        self.assertIn("Subnet Shield", page)
        self.assertIn("weight_copying", page)


class TestCLI(unittest.TestCase):
    def test_cli_json_and_html(self):
        root = os.path.join(os.path.dirname(__file__), "..")
        out = subprocess.run(
            [sys.executable, "-m", "subnet_shield", "--scenario", "sybil", "--json"],
            cwd=root, capture_output=True, text=True, check=True,
        )
        data = json.loads(out.stdout)
        self.assertEqual(data["scenario"], "sybil")
        self.assertTrue(any(f["detector"] == "sybil_clone" for f in data["findings"]))


if __name__ == "__main__":
    unittest.main()
