"""Numerical faithfulness guardrail + fallback (spec 6.2/6.3)."""

import re

NUM_RE = re.compile(r"(?<![a-zA-Z_])\b\d+(?:\.\d+)?\b")
ALLOW = {0, 1, 2, 3, 7, 10, 14, 16, 22, 24, 30, 90, 100, 365, 2016, 2017, 2018, 2024, 2026}


def collect_numbers(obj) -> list[float]:
    out = []
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            out.extend(collect_numbers(v))
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            out.extend(collect_numbers(v))
    return out


def verify(output: str, context: dict, tol: float = 0.05) -> bool:
    valid = collect_numbers(context) + list(ALLOW)
    for m in NUM_RE.findall(output):
        n = float(m)
        if not any(abs(n - t) <= tol for t in valid):
            return False
    return True


def fallback(c: dict) -> str:
    m, u, s = (
        c.get("metrics", {}),
        c.get("conformal_uncertainty", {}),
        c.get("category_breakdown", {}),
    )
    top = (
        max(s.items(), key=lambda kv: kv[1].get("co2e", 0))
        if s
        else ("transport", {"percentage": 0})
    )
    return (
        f"Your estimated footprint for {c.get('calculation_date')} is {m.get('final_hybrid_co2e')} kg CO2e. "
        f"Based on Central Electricity Authority (v22.0) and ARAI standards, your deterministic baseline is {m.get('baseline_co2e')} kg CO2e, "
        f"with a machine-learning contextual adjustment of {m.get('ml_residual_applied')} kg CO2e. "
        f"With 90% confidence, your true emissions lie between {u.get('lower_bound')} and {u.get('upper_bound')} kg CO2e. "
        f"The top emission driver was {top[0]}, accounting for {top[1].get('percentage')}% of total emissions."
    )


AUDIT_PROMPT = """[SYSTEM POLICY: AUDIT & EXPLANATION ONLY]
You are a Lead Carbon Metrology Auditor (GHG Protocol Scope 3).
CRITICAL: ARITHMETIC IS FORBIDDEN. Never recompute numbers. Every number MUST exist verbatim in JSON DATA CONTEXT.
Explain PRIMARY DRIVER + 90% CONFORMAL INTERVAL. Cite CEA v22.0, ARAI, IFCT provenance.
JSON DATA CONTEXT:\n{{CONTEXT}}\nUSER QUERY:\n{{QUERY}}\nAUDITOR EXPLANATION:"""
