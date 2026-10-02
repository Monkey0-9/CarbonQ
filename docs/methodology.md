# CarbonLab Metrological Methodology & Accounting Boundaries

**Document Version:** 1.3.0  
**Scope Standard:** Designed with reference to GHG Protocol Corporate Scope 3 and ISO 14064-1 principles.  
**Audience:** ESG Quantitative Auditors, Sustainability Engineers, System Architects.

---

## 1. Accounting Boundaries & Scope Definitions

To ensure scientific defensibility and audit-readiness, every carbon footprint calculation in CarbonLab is bound by explicit operational, organizational, and lifecycle boundaries.

### 1.1 Organizational vs. Personal User Boundary
CarbonLab accounts for personal consumer activity using an **Operational Control Boundary adapted for individuals**:
- **Included Scope:** Direct combustion emissions resulting from vehicles personally operated (Scope 1), purchased grid electricity consumed within the residence (Scope 2, location-based), and direct downstream lifecycle emissions from domestic waste disposal and diet (Scope 3).
- **Excluded Scope:** Financed emissions (PCAF standard is not applied to personal accounts, as it applies to financial institutions), capital investments, commercial supply chain upstream embodied carbon of public transport rolling stock, and purchased carbon offsets/credits.

### 1.2 Gross vs. Net Reporting Invariant
CarbonLab strictly separates:
- **Gross Emissions ($E_{\text{gross}}$):** Total carbon dioxide equivalent released by physical combustion, grid consumption, and dietary lifecycles. By physical plausibility:
  $$E_{\text{gross}} \ge 0$$
- **Avoided Emissions / Reductions ($\Delta E$):** Counterfactual abatement estimated under mode-shifting scenarios (e.g. car $\to$ metro).
- **Removals / Offsets:** Accounted for in a separate ledger; **never silently subtracted from gross activity emissions**.

### 1.3 Household Allocation Boundary
For shared residential energy (e.g., electricity bills, cooking gas cylinders):
- **Per-Capita Allocation Rule:** Fixed baseload electricity and cooking gas consumption are divided evenly across declared household co-occupants $N_{\text{occupants}}$:
  $$q_{\text{allocated}} = \frac{q_{\text{metered}}}{N_{\text{occupants}}}$$
- **Marginal Occupant Effect:** Adding household occupants increases total household gross emissions monotonically, while reducing per-capita allocation according to shared baseload efficiencies.

### 1.4 Electricity Accounting Method
- **Methodology:** Location-Based Grid Method using net generation weighted average factors published by the Central Electricity Authority (CEA v22.0) of India.
- **Transmission & Distribution (T&D) Losses:** Optional $+18.2\%$ plant boundary factor applied when reporting full grid lifecycle impact.

### 1.5 Transportation Lifecycles
- **Tailpipe (Tank-to-Wheel):** Primary accounting for ICE vehicles using ARAI BS-VI type approvals ($0.1420\text{ kg CO}_2\text{e/km}$ for compact petrol).
- **Well-to-Wheel (EV / Metro):** Grid-integrated electricity factors applied to vehicle energy efficiency ratings (e.g. $0.0380\text{ kg CO}_2\text{e/p-km}$ for urban metro transit).

---

## 2. Mathematical Metrology Formulation

### 2.1 Deterministic Factor Engine
The core physical footprint is deterministic by construction:
$$E_{\text{base}} = \sum_{i=1}^{M} q_i \cdot \text{EF}_i(r, y, v)$$
Where each factor $\text{EF}_i$ is immutable, versioned, and cited from official statutory publications.

### 2.2 Physics-Bounded Hybrid Adjustment
Contextual dependencies (stop-and-go traffic idling, ambient temperatures driving HVAC cooling loads) are modeled as bounded adjustments $\hat{R}$:
$$E_{\text{total}} = \begin{cases} 0 & \text{if } \sum q_i = 0 \\ \operatorname{clip}\left(E_{\text{base}} + \hat{R},\, L(x),\, U(x)\right) & \text{otherwise} \end{cases}$$
Where $L(x) = \max(0, E_{\text{base}} - \Delta_{\text{phys}})$ and $U(x) = E_{\text{base}} + \Delta_{\text{phys}}$, with $\Delta_{\text{phys}} = 0.35 \cdot E_{\text{base}}$.

---

## 3. Uncertainty Decomposition & Propagation

Uncertainty is reported across four distinct tiers:
1. **Activity Data Uncertainty ($u_A$):** Sensor telemetry precision (Tier 3: $\pm 2\%$), utility receipt verification (Tier 2: $\pm 5\%$), or self-reported manual estimates (Tier 1: $\pm 10\%$).
2. **Emission Factor Uncertainty ($u_{\text{EF}}$):** Published statistical variance in source authority approvals (e.g., ARAI $\pm 6.5\%$, CEA $\pm 4.2\%$).
3. **Analytical GUM Propagation:**
   $$\sigma^2(E_{\text{base}}) = \sum_{i=1}^M \left( q_i^2 \sigma_{\text{EF}, i}^2 + \text{EF}_i^2 \sigma_{q, i}^2 \right)$$
4. **Conformal Quantile Regression (CQR) Interval:** Mondrian conformal calibration providing empirical finite-sample coverage guarantees ($[4.71 — 6.28]\text{ kg}$) without assuming Gaussianity.
