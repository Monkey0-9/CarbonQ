# CarbonQ Dataset Card: Longitudinal Population & Real-World Validation Cohorts

## 1. Dataset Summary

CarbonQ utilizes a dual-tier empirical data foundation to train, calibrate, and validate its hybrid physics-bounded machine learning models:
1. **Longitudinal Population Cohort (`longitudinal_population.parquet`)**: A high-fidelity synthetic cohort modeling $N = 250$ distinct archetypal personas over $T = 180$ consecutive calendar days ($45,000$ daily instances).
2. **Empirical External Real-World Benchmarks (`data/external/`)**: Standardized empirical activity-emission cohorts from the **United Kingdom Department for Energy Security and Net Zero (UK DESNZ 2023)** and the **United States Environmental Protection Agency (US EPA 2024 GHG Emission Factors Hub)**.

---

## 2. Dataset Composition & Schema

### 2.1 Longitudinal Population Schema (`data/synthetic/longitudinal_population.parquet`)

| Feature Column | Physical Dimension / Type | Description | Source / Reference |
|:---|:---|:---|:---|
| `persona_id` | Integer (1–250) | Unique identifier of synthetic household/individual | Synthesized |
| `day_index` | Integer (1–180) | Sequential calendar day index | Longitudinal timeline |
| `stratum` | Integer (1–4) | Behavioral demographic stratum for Mondrian calibration | Socio-demographic clustering |
| `km_car` | Float (km) | Daily distance traveled by passenger car | ARAI BS-VI transport model |
| `km_metro` | Float (passenger-km) | Daily urban rail transit commute distance | BMRCL / DMRC LCA |
| `km_2w` | Float (km) | Daily two-wheeler motorized transit distance | ARAI BS-VI ICE & EV blend |
| `kwh_elec` | Float (kWh) | Net residential grid electricity consumption | CEA v22.0 Load Profiles |
| `food_co2e` | Float (kg CO2e) | Dietary gross footprint based on caloric & protein mix | IFCT 2017 & Poore-Nemecek |
| `waste_kg` | Float (kg) | Solid municipal waste discarded | MoEFCC / IPCC Tier-2 FOD |
| `goods_items` | Float (items/day) | Purchased consumable goods & retail items | CMU EIO-LCA India |
| `temp_ambient` | Float (°C) | Diurnal ambient temperature | IMD Meteorological Archive |
| `temp_dev` | Float (°C) | Deviation from seasonal baseline temperature | Thermal loading model |
| `cdd` | Float (Cooling Degree Days) | $\max(0, T_{\text{ambient}} - 18.0^\circ\text{C})$ | HVAC power driver |
| `congestion_index` | Float ($\ge 1.0$) | TomTom urban traffic congestion factor | Urban telematics |
| `occupancy` | Integer ($\ge 1$) | Co-occupancy denominator | Household scaling |
| `e_base` | Float (kg CO2e) | Deterministic metrological baseline footprint | IPCC / GUM metrology |
| `r_true` | Float (kg CO2e) | Empirical contextual residual adjustment | Non-linear physics simulation |
| `e_true` | Float (kg CO2e) | True physical emission: $\max(0, E_{\text{base}} + R_{\text{true}})$ | Physical ground truth |

### 2.2 External Validation Benchmarks (`data/external/`)

- **UK DESNZ Household Energy & Transport Benchmark (`uk_desnz_household_energy_transport_2023.csv`)**:
  - Sample Size: 10 empirical household profiles
  - Attributes: `household_id`, `region`, `household_size`, `electricity_kwh`, `natural_gas_kwh`, `car_km`, `transit_km`, `observed_co2e_kg`
  - Validation Outcome: Deterministic Baseline MAE = $1.2334 \text{ kg CO}_2\text{e}$, MAPE = $18.47\%$ across international cross-geography transfer.

- **US EPA GHG Emission Factors Hub Benchmark (`us_epa_emissions_factors_hub_2024.csv`)**:
  - Comprehensive reference tables for fuel combustion, passenger vehicle miles, electricity eGRID subregions, and municipal waste decay.

---

## 3. Data Collection, Generation & Invariants

1. **Physical Non-Negativity Invariant**:
   All activity quantities ($A_i \ge 0$) and true emissions ($E_{\text{true}} \ge 0$) are strictly non-negative.
2. **Participant-Disjoint Partitioning Protocol**:
   To prevent data leakage and simulate true zero-shot generalization to unseen corporate employees or households, data splits are strictly partitioned by `persona_id`:
   - **Training Set (80%)**: 200 personas (36,000 instances)
   - **Calibration Set (10%)**: 25 personas (4,500 instances)
   - **Held-Out Test Set (10%)**: 25 personas (4,500 instances)
3. **Missingness Injection Protocol**:
   To benchmark the Carbon-Weighted Autoencoder (CWAE), Missing at Random (MAR) masks are injected across $p \in \{0.10, 0.20, 0.30, 0.40, 0.50\}$.

---

## 4. Ethical Considerations & Privacy

- **Zero Personally Identifiable Information (PII)**: The longitudinal population dataset consists entirely of synthetic persona trajectories. No real personal telemetry, GPS coordinates, or identifiable financial receipts are present.
- **Fairness & Representation**: Stratification spans low-emission public-transit commuters, mixed urban suburban drivers, high-impact long-distance commuters, and energy-intensive electrified households to ensure equitable conformal coverage across demographic strata.
