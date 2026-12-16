"""Text, JSON, and standalone-HTML reporting for detector findings."""
from __future__ import annotations

import html
import json

from .detectors import Finding, risk_by_actor
from .model import Subnet


def report_dict(scenario: str, subnet: Subnet, findings: list[Finding]) -> dict:
    return {
        "tool": "subnet-shield",
        "data": "synthetic local simulation (no live chain data)",
        "scenario": scenario,
        "tempos": subnet.tempos,
        "miners": len(subnet.miners),
        "validators": len(subnet.validators),
        "risk_by_actor": risk_by_actor(findings),
        "findings": [
            {
                "actor": f.actor,
                "detector": f.detector,
                "score": f.score,
                "severity": f.severity,
                "reasons": f.reasons,
            }
            for f in findings
        ],
    }


def report_json(scenario: str, subnet: Subnet, findings: list[Finding]) -> str:
    return json.dumps(report_dict(scenario, subnet, findings), indent=2)


def report_text(scenario: str, subnet: Subnet, findings: list[Finding]) -> str:
    lines = [
        f"Subnet Shield — scenario={scenario} tempos={subnet.tempos} "
        f"miners={len(subnet.miners)} validators={len(subnet.validators)}",
        "Data: synthetic local simulation (no live chain data)",
        "",
    ]
    if not findings:
        lines.append("No gaming signals above threshold. ✅")
        return "\n".join(lines)
    lines.append("Risk by actor:")
    for actor, score in risk_by_actor(findings).items():
        lines.append(f"  {actor:<16} {score:>5.1f}/100")
    lines.append("")
    lines.append("Findings:")
    for f in findings:
        lines.append(f"  [{f.severity:>6}] {f.actor:<16} {f.detector:<18} {f.score:>5.1f}")
        for reason in f.reasons:
            lines.append(f"           - {reason}")
    return "\n".join(lines)


def report_html(scenario: str, subnet: Subnet, findings: list[Finding]) -> str:
    risk = risk_by_actor(findings)
    rows = "\n".join(
        f"<tr><td>{html.escape(f.actor)}</td><td>{html.escape(f.detector)}</td>"
        f"<td>{f.score:.1f}</td><td>{f.severity}</td>"
        f"<td>{html.escape('; '.join(f.reasons))}</td></tr>"
        for f in findings
    ) or '<tr><td colspan="5">No gaming signals above threshold.</td></tr>'
    bars = "\n".join(
        f'<div class="bar"><span>{html.escape(actor)}</span>'
        f'<div class="track"><div class="fill" style="width:{score:.0f}%"></div></div>'
        f"<b>{score:.1f}</b></div>"
        for actor, score in risk.items()
    ) or "<p>No actor above threshold.</p>"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Subnet Shield — {html.escape(scenario)}</title>
<style>
body{{font-family:system-ui,sans-serif;margin:2rem;background:#0f1420;color:#e8ecf4}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #334;padding:.4rem .6rem;text-align:left}}
.bar{{display:flex;align-items:center;gap:.6rem;margin:.3rem 0}}
.bar span{{width:9rem}}.track{{flex:1;background:#223;height:1rem;border-radius:.3rem}}
.fill{{background:#e5534b;height:100%;border-radius:.3rem}}
small{{color:#9aa7bd}}
</style></head><body>
<h1>🛡️ Subnet Shield</h1>
<p>Scenario <b>{html.escape(scenario)}</b> · {subnet.tempos} tempos ·
{len(subnet.miners)} miners · {len(subnet.validators)} validators<br>
<small>Synthetic local simulation — no live chain data.</small></p>
<h2>Risk by actor</h2>{bars}
<h2>Findings</h2>
<table><tr><th>Actor</th><th>Detector</th><th>Score</th><th>Severity</th><th>Evidence</th></tr>
{rows}</table>
</body></html>
"""
