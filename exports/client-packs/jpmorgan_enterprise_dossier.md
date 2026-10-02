# CarbonQ Executive ESG Audit Dossier: JPMorgan Chase & Co. — Banking + Financial Services
**Client:** JPMorgan Chase & Co.  
**Division:** ESG Solutions & Sustainable Finance  
**Corporate Mandate:** Net-Zero Financed Emissions by 2050 (PCAF-aligned interim 2030 targets)  
**Standard Compliance:** GHG Protocol Scope 3 (Categories 6, 7), PCAF Global GHG Standard, ISO 14064-1:2018  
**Audit Status:** VERIFIED & READY FOR ENTERPRISE DEPLOYMENT  
**Cryptographic Audit Root:** `f58d92cb647a98b1ecda9e7d3cf2b69085ac9431e5f8bb0849c693a1dc344c21`

---

## 1. Executive Summary & Operational Scope

CarbonQ provides JPMorgan Chase & Co. with a mathematically defensible, physics-grounded platform to measure, impute, forecast, and simulate workforce decarbonization scenarios without ungrounded heuristics or empirical hallucinations. The dominant Scope 3 hotspot for this engagement is **Employee commute, client travel, branch/facility electricity**.

### Key Audited Metrics
- **Baseline Daily Physical Footprint (E_base):** 9.102 kg CO₂e (±0.4474 kg, GUM propagation)
- **Physics-Bounded ML Residual (R_proj):** +1.7728 kg CO₂e (congestion index 1.5, ambient 31.0°C)
- **Final Hybrid Estimate (E_hat):** 10.8748 kg CO₂e
- **Indicative Uncertainty Band:** [9.58 kg – 12.33 kg] (heuristic margin for this demo ledger; the certified Mondrian conformal interval is returned by `POST /api/v1/emissions/calculate`)
- **Primary Decarbonization Lever:** Shift 20 km car_petrol → bus_diesel
- **Verified Daily Abatement (ΔE):** **2.84 kg CO₂e (26.13% reduction)**
- **Annualized Abatement per 1,000 Employees (250 commute days):** **710.0 Metric Tonnes CO₂e/year**

---

## 2. Metrological Crosswalk & Regulatory Footing

| Activity Sub-system | Data Stream | Applied Certified Factor | Authority & Citation | Factor Value |
|---|---|---|---|---|
| **Employee Commute** | 20 km car_petrol | `tr_car_petrol_compact` | ARAI BS-VI Series | 0.1700 / 0.1420 kg CO₂e / km |
| **Shift Alternative** | 20 km bus_diesel | `tr_bus_diesel_transit` | ASRTU / MoRTH Standards | 0.0280 kg CO₂e / p-km |
| **Facility Electricity** | 4.5 kWh/day/FTE | `elec_grid_in_cea_v22` | Central Electricity Authority | 0.7160 kg CO₂e / kWh |
| **Workplace Canteen** | 1 meal/day | `food_diet_mixed_avg` | ICMR-NIN IFCT 2017 | 2.8200 kg CO₂e / day |

**Uncertainty Calculation:** Under GUM (JCGM 100:2008), the analytical baseline standard error is ±0.4474 kg CO₂e. The band shown above is an indicative symmetric margin for this demo ledger, not a certified conformal interval. For assured reporting, query `POST /api/v1/emissions/calculate`, which returns a **Mondrian (group-conditional) conformal interval** calibrated to a nominal 90% per-group target; measured coverage on held-out personas is **89.1%** (per-stratum 85.6%-91.9%). Because the finite-sample guarantee holds per group and in expectation across calibration draws, we do not assert a strict >=90% bound under participant shift. See MODEL_CARD.md §4.

---

## 3. TreeSHAP Environmental Context Attribution

TreeSHAP decomposition reveals why the residual R = +1.7728 kg exceeds smooth baseline conditions:
1. **Traffic Idling Penalty (φ_congestion = +1.5928 kg):** Congestion index 1.5 imposes sustained low-gear stop-and-go thermal inefficiencies.
2. **Ambient Temperature Thermal Load (φ_temp = +0.18 kg):** 31.0°C ambient (9.0°C from the 22°C enthalpy baseline) elevates vehicle A/C and facility chiller baseload.

---

## 4. AST Guardrail & Audit Integrity Assurance

When JPMorgan Chase & Co. stakeholders interact with the CarbonQ Lead AI Auditor, the system enforces:
- **Numerical Faithfulness:** 100% of emitted numbers must match the canonical JSON contract within ±0.05 tolerance.
- **Zero-Arithmetic Enforcement:** The language model is forbidden from computing; all sums and deltas come from the deterministic core.
- **Circuit Breaker:** Automatic fallback to certified rule-based templates if latency exceeds 3.5s or ungrounded tokens are detected.

---

## 5. Procurement & Integration Next Steps

1. **Direct API Ingestion:** Deploy `POST /api/v1/activities/batch` into JPMorgan Chase & Co.'s HR commute and travel-management systems.
2. **Pilot Rollout:** 2-week pilot measuring commute/kWh samples for a representative employee cohort.
3. **Disclosure Artifacts:** Export PCAF Tier-2 compliant CSV/JSON audit trails into the annual sustainability report.
4. **Primary KPI to Disclose:** Financed-emissions screening, travel CO2e/banker-day, commute mode mix.
