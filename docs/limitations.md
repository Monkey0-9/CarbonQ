# CarbonLab Scope, Assumptions & Engineering Limitations
**Explicit Boundaries, Methodological Assumptions, and Non-Claims**  
*Document ID: LIM-2026.1 | Classification: Scientific Transparency & Ethics*

---

## 1. Regulatory Status & Scope of Claims

- **Not an Accredited Third-Party Certification Body:** CarbonLab is a **production-oriented reference implementation and audit-ready prototype with documented controls**. It was engineered with reference to GHG Protocol Corporate Value Chain (Scope 3) Standard and ISO 14064-1:2018 principles. It does not provide legally binding ISO/GHG certification or third-party assurance attestations without an independent external audit.
- **PCAF Adaptation Disclosure:** The Partnership for Carbon Accounting Financials (PCAF) Global Standard was authored for financial institutions measuring financed and facilitated emissions across capital assets. CarbonLab adapts PCAF’s 1–5 Data Quality Scoring hierarchy as an intuitive confidence indicator for personal telemetry data (smart meter = Tier 1, manual entry = Tier 4). CarbonLab does not claim institutional PCAF compliance for portfolio financial accounting.

---

## 2. Benchmark Datasets & Generalization Boundaries

- **Synthetic Stress Benchmark:** The 100,000-sample evaluation dataset used in the research benchmarks (`carbonq/benchmarks/`) was synthetically generated using NSSO urban deciles, ARAI drive cycle parameters, and CEA grid marginals. It was designed to stress-test out-of-distribution stability, extreme congestion idling, and missing telemetry dropouts. **These benchmarks demonstrate architectural and algorithmic robustness; they do not claim empirical fleet deployment accuracy on physical vehicle sensors.**
- **Exchangeability in Conformal Prediction:** Split conformal prediction guarantees finite-sample coverage when calibration and test samples are exchangeable. CarbonLab evaluates on participant-disjoint splits ($\text{Train} \cap \text{Test} = \emptyset$) to simulate real-world zero-shot deployment on unseen users. Under this shift, Mondrian CQR achieved **89.1% empirical coverage** against a nominal 90% target. We disclose this measured figure rather than overclaiming 100% or perfect 90% coverage.

---

## 3. Metrological & Geographic Boundaries

- **India-First Regional Grounding:** The core factor registry is anchored on Indian regulatory databases: Central Electricity Authority (CEA v22.0), Automotive Research Association of India (ARAI BS-VI 2024), Petroleum Planning & Analysis Cell (PPAC), and National Institute of Nutrition (NIN IFCT 2017). Users in North America or Europe must register localized factor catalogs (e.g. US EPA eGRID, UK DEFRA/DESNZ) before deploying.
- **Strict Separation of Gross Emissions, Removals, and Offsets:**
  - **Gross Activity Emissions ($E_{\text{gross}}$):** Primary emissions directly resulting from physical consumption ($E_{\text{gross}} \ge 0$).
  - **Avoided Emissions ($\Delta E$):** Counterfactual reductions estimated via lifestyle substitutions (e.g., car to metro).
  - **Removals & Offsets:** Third-party verified carbon credits. Offsets are **never silently subtracted** from gross activity footprints in the primary ledger, avoiding deceptive net-zero claims.
- **Shared Household Baseload Allocation:** Shared electricity consumption is allocated per-capita based on declared household occupancy ($E_{\text{per\_capita}} = E_{\text{household}} / N_{\text{occupants}}$). This means per-capita electricity may decrease as occupancy rises, while total household gross emissions remain non-negative and monotonic with consumption.

---

## 4. Local AI Assistant & LLM Boundaries

- **Contract-Grounded Numerical Verification:** The local LLM auditing assistant has zero authority to perform mental arithmetic or invent numbers. All numerical claims are validated against the immutable calculation contract JSON ($\pm 0.05$ numerical tolerance). Any divergence triggers an automated fallback to deterministic text templates.
- **Read-Only Operation:** The LLM cannot mutate user activity ledgers, modify emission factors, or alter model weights.
