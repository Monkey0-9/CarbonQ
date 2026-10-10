"""Deterministic metrological baseline E_base = sum(A*EF), SE propagation."""

import math


def baseline(items: list[dict]) -> tuple[float, float, list[dict]]:
    total, var, prov = 0.0, 0.0, []
    for it in items:
        a, ef = float(it["qty"]), float(it["ef"])
        se, sa = float(it.get("ef_unc", 0)) * ef, float(it.get("qty_unc", 0)) * a
        if a < 0 or ef < 0:
            raise ValueError("non-negative invariant")
        total += a * ef
        var += (a**2) * (se**2) + (ef**2) * (sa**2)
        prov.append(
            {
                "category": it.get("category", ""),
                "factor_id": it.get("factor_id", ""),
                "authority": it.get("authority", ""),
                "version": it.get("version", ""),
            }
        )
    return round(total, 4), round(math.sqrt(var), 4), prov


DELTA = 0.35


def project_residual(r: float, e_base: float) -> float:
    if e_base <= 0:
        return 0.0
    cap = DELTA * e_base
    return max(-cap, min(cap, r))


def hybrid(e_base: float, r_proj: float) -> float:
    return round(max(0.0, e_base + r_proj), 4)
