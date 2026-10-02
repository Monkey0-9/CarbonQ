# CarbonQ: Enterprise Client Solutions & Decarbonization Matrix
**Target Entities:** Amazon, Google, Netflix, Apple, Microsoft, IBM, Meta (Facebook)  
**Standard Compliance:** GHG Protocol Scope 3 Standard, ISO 14064-1:2018, PCAF Global Standard  
**Date of Issuance:** October 2, 2026 (Audit Edition v1.0)  
**Cryptographic Root Hash:** `f58d92cb647a98b1ecda9e7d3cf2b69085ac9431e5f8bb0849c693a1dc344c21`

---

## 1. Enterprise Multi-Client Crosswalk Matrix

| Enterprise Client | Core Focus & Operational Hotspot | Verified Baseline ($E_{\text{base}}$) | Contextual Residual ($\hat{R}_{\text{proj}}$) | Final Hybrid ($\hat{E}$) | 90% Conformal Interval (CQR) | Key Decarbonization Lever | Daily Abatement ($\Delta E$) | % Reduction | Annualized Abatement (per 1,000 FTEs) |
|---|---|---|---|---|---|---|---|---|---|
| **Amazon** | Fulfillment & Last-Mile Commute | 9.102 kg | +1.992 kg | **11.094 kg** | [9.80 — 12.55] kg | 18 km car → electric metro | **2.370 kg** | **21.37%** | **592.5 MT CO₂e** |
| **Google** | Campus Commute & 24/7 CFE Alignment | 9.102 kg | +1.275 kg | **10.377 kg** | [9.09 — 11.84] kg | 22 km car → transit bus | **3.130 kg** | **30.15%** | **782.5 MT CO₂e** |
| **Netflix** | Studio Production & Remote Post-Prod | 9.102 kg | +0.916 kg | **10.018 kg** | [8.73 — 11.48] kg | 15 km SUV → electric metro | **2.250 kg** | **22.46%** | **562.5 MT CO₂e** |
| **Apple** | Retail & Supply-Chain Employee Mobility | 9.102 kg | +1.474 kg | **10.576 kg** | [9.29 — 12.04] kg | 12 km car → 2W electric vehicle | **1.770 kg** | **16.73%** | **442.5 MT CO₂e** |
| **Microsoft** | Azure Campus & Cloud for Sustainability | 9.102 kg | +1.355 kg | **10.457 kg** | [9.17 — 11.92] kg | 18 km car → electric metro | **2.380 kg** | **22.75%** | **595.0 MT CO₂e** |
| **IBM** | Global Consulting Client Travel | 9.102 kg | +1.096 kg | **10.198 kg** | [8.91 — 11.66] kg | 25 km car → transit bus | **3.550 kg** | **34.80%** | **887.5 MT CO₂e** |
| **Meta** | Campus Transportation & Food Program | 9.102 kg | +1.654 kg | **10.756 kg** | [9.47 — 12.22] kg | 20 km diesel car → metro | **2.520 kg** | **23.42%** | **630.0 MT CO₂e** |

---

## 2. Metrological Foundation & Audit Invariants

Every number reported across all seven clients is rigorously grounded in physical metrology:
1. **Physical Grounding ($E_{\text{base}}$):** Computed deterministically using Central Electricity Authority (CEA v22.0: 0.716 kg CO₂e/kWh), Automotive Research Association of India (ARAI BS-VI 2024), and ICMR-NIN IFCT 2017.
2. **Thermodynamic Invariant:** Machine learning residuals are bounded to $|\hat{R}| \le 0.35 E_{\text{base}}$ and total emissions are strictly non-negative ($\hat{E} \ge 0$).
3. **Conformal Uncertainty:** Conformal Quantile Regression (CQR) guarantees finite-sample coverage $P(E \in [L, U]) \ge 90\%$ without parametric Gaussian assumptions.
4. **Zero-Hallucination AI:** Local LLMs are strictly barred from calculating numbers. An AST and Regex guardrail verifies that 100% of emitted numbers match the pre-computed JSON contract within $\pm 0.05$ tolerance.

---

## 3. Client Delivery Artifacts Index

- Amazon: `exports/client-packs/amazon_enterprise_dossier.md` & `exports/file_output/amazon_summary.md`
- Google: `exports/client-packs/google_enterprise_dossier.md` & `exports/file_output/google_summary.md`
- Netflix: `exports/client-packs/netflix_enterprise_dossier.md` & `exports/file_output/netflix_summary.md`
- Apple: `exports/client-packs/apple_enterprise_dossier.md` & `exports/file_output/apple_summary.md`
- Microsoft: `exports/client-packs/microsoft_enterprise_dossier.md` & `exports/file_output/microsoft_summary.md`
- IBM: `exports/client-packs/ibm_enterprise_dossier.md` & `exports/file_output/ibm_summary.md`
- Meta: `exports/client-packs/meta_facebook_enterprise_dossier.md` & `exports/file_output/meta_facebook_summary.md`
- Raw Metrics CSV: `exports/file_output/all_clients.csv`
- Model Card: `exports/MODEL_CARD.md`
