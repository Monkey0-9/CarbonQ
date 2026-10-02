# CarbonLab Dataset Card: Synthetic Stress Benchmark (synthetic-v0.3)
**Comprehensive Data Documentation & Lineage Manifesto**  
*Standard: Datasheets for Datasets (Gebru et al.) | Version: synthetic-v0.3 | Seed: 42*

---

## 1. Dataset Motivation & Summary

- **Purpose:** To evaluate the out-of-distribution robustness, physical invariant preservation, and conformal prediction coverage of hybrid carbon accounting models under extreme operational stress.
- **Why Synthetic?** Obtaining 100,000 continuous, multi-modal days of coupled OBD-II telematics, smart meter readings, dietary logs, and ambient weather telemetry across diverse socioeconomic strata requires years of invasive surveillance and poses severe privacy risks. A synthetic benchmark provides a transparent, controllable environment where ground-truth physics are known and counterfactuals can be rigorously audited.

---

## 2. Data Generation Methodology

The dataset is generated via `carbonq/benchmarks/data_generator.py` using fixed random seed `42`:

1. **Demographic Personas:** 100 distinct consumer personas calibrated against the **NSSO Household Consumer Expenditure Survey (CES)** urban deciles across 5 representative strata:
   - Stratum I: Urban Multi-Modal (Metro, moderate grid, lacto-vegetarian)
   - Stratum II: Suburban Commuter (Private ICE car, high congestion, cooling load)
   - Stratum III: Clean Mobility (EV 2-wheeler, rooftop solar, vegan)
   - Stratum IV: Remote Worker (Low commute, high continuous home electricity)
   - Stratum V: Commercial Transit / Stress Regime (Diesel car, monsoon congestion)
2. **Mobility Simulation:** Trip distances sampled log-normally ($5\text{ to }45\text{ km}$); traffic congestion indices generated between $1.0$ (free flow) and $2.2$ (severe gridlock).
3. **Climatic Covariates:** Ambient temperatures simulated across tropical Indian seasonal cycles ($18^\circ\text{C}$ winter to $44^\circ\text{C}$ peak summer heatwaves) with HVAC cooling degree day responses.
4. **Missingness Injections:** Missing Completely At Random (MCAR), Missing At Random (MAR), and contiguous burst sensor dropouts injected at rates $p \in \{0.10, 0.20, 0.30, 0.40, 0.50\}$.

---

## 3. Data Split Protocols & Leakage Prevention

| Partition | Size (Days) | Personas Included | Months Covered | Isolation Constraint |
|---|---|---|---|---|
| **Train** | 70,000 | Personas 001–070 | Jan – Aug | No test persona overlap |
| **Validation** | 10,000 | Personas 071–085 | Jan – Aug | Hyperparameter tuning only |
| **Calibration** | 8,000 | Personas 071–085 | Sep – Oct | Conformal quantile score calibration only |
| **Test (Held-Out)** | 12,000 | Personas 086–100 | Nov – Dec | Pure zero-shot persona & temporal generalization |

**Strict Isolation Rules:**
- Zero user overlap between train and test partitions.
- Fixed factor versions pinned throughout all splits.
- Calibration partition never used for model parameter fitting.

---

## 4. Known Limitations & Usage Constraints

- **Non-Empirical:** Figures generated from this benchmark demonstrate algorithmic stability and invariant enforcement; they **must not be cited as empirical real-world fleet measurements**.
- **Geographic Bias:** Factors and driving profiles reflect urban Indian conditions (BS-VI vehicles, CEA national grid). They do not represent North American or European cold-climate heat-pump dynamics.
