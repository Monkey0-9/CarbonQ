"""Deterministic what-if: dE = sum(A_s*EF_s - A_c*EF_c)."""


def whatif(current_kg: float, mods: list[dict], lookup: dict) -> dict:
    scen = current_kg
    cites = []
    for m in mods:
        ef_old = lookup[m["original_type"]]
        ef_new = lookup[m["target_type"]]
        q = float(m["quantity"])
        scen += q * ef_new - q * ef_old
        cites.append(
            f"{m['original_type']}: {ef_old} kg/unit -> {m['target_type']}: {ef_new} kg/unit"
        )
    scen = max(0.0, round(scen, 2))
    cur = round(current_kg, 2)
    d = round(scen - cur, 2)
    pct = round(abs(d) / cur * 100, 2) if cur else 0.0
    return {
        "current_emissions_kg": cur,
        "scenario_emissions_kg": scen,
        "absolute_reduction_kg": round(cur - scen, 2) if scen < cur else d,
        "percentage_reduction": pct if scen < cur else -pct,
        "factor_provenance_citations": cites,
    }


EF_LOOKUP = {
    "car_petrol": 0.17,
    "metro": 0.038,
    "bus_diesel": 0.028,
    "two_wheeler": 0.045,
    "two_wheeler_ev": 0.0229,
    "car_diesel": 0.164,
    "car_petrol_suv": 0.188,
    "grid_power": 0.716,
    "lpg": 2.983,
    "food_mixed": 2.82,
    "food_veg": 1.85,
    "food_vegan": 1.42,
    "food_hi_meat": 4.35,
    "waste_msw": 0.55,
    "waste_plastic": 1.8,
}
