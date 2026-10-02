# CarbonLab Factor Governance Framework
**Specification & Operating Policy for Emission Factor Data Governance**  
*Document ID: GOV-EF-2026.1 | Classification: Public Architecture Reference | Status: Active*

---

## 1. Principles of Governed Factor Metrology

In regulatory and auditable carbon accounting (designed with reference to GHG Protocol Scope 3 and ISO 14064-1 principles), emission factors must be treated as **governed, immutable data assets**, never as hardcoded Python constants or unversioned spreadsheet rows.

Every emission calculation in CarbonLab (CarbonQ Core) derives its primary physical quantification from an immutable registry entry.

### Core Non-Negotiables
1. **Append-Only Immutability:** An active factor is never silently updated or overwritten in place. Any correction, refinement, or new regulatory filing requires publishing a new version.
2. **Deterministic Replay Guarantee:** Any historical calculation must be bit-exact reproducible by loading the exact factor version and engine state recorded in its immutable receipt.
3. **Cryptographic Content Hashing:** Every factor record is assigned a SHA-256 digest of its canonical JSON serialization, preventing data tampering.
4. **Explicit Lifecycle States:** Factors follow a strict state machine: `draft` → `reviewed` → `active` → `deprecated` → `revoked`.

---

## 2. Factor Data Schema & Registry Contract

All factor catalog definitions conform to the following schema specification:

```sql
CREATE TABLE emission_factors (
    factor_id           TEXT NOT NULL,
    version             TEXT NOT NULL,
    status              TEXT NOT NULL CHECK (status IN ('draft', 'reviewed', 'active', 'deprecated', 'revoked')),
    category            TEXT NOT NULL,
    subcategory         TEXT NOT NULL,
    geography           TEXT NOT NULL,
    geographic_level    TEXT NOT NULL DEFAULT 'national',  -- national, regional, municipal, grid_substation
    valid_from          DATE NOT NULL,
    valid_to            DATE,
    input_unit          TEXT NOT NULL,
    output_unit         TEXT NOT NULL DEFAULT 'kgCO2e',
    factor_value        NUMERIC NOT NULL CHECK (factor_value >= 0),
    uncertainty_type    TEXT NOT NULL,                    -- analytical_gum, empirical_sample, pedigree_matrix
    uncertainty_value   NUMERIC NOT NULL,                  -- relative standard uncertainty (%)
    gwp_basis           TEXT NOT NULL DEFAULT 'IPCC_AR6_100YR', -- IPCC_SAR, IPCC_AR4, IPCC_AR5, IPCC_AR6_100YR
    source_title        TEXT NOT NULL,
    source_reference    TEXT NOT NULL,
    methodology_notes   TEXT,
    reviewer_role       TEXT NOT NULL,
    content_hash        TEXT NOT NULL,
    supersedes          TEXT,
    superseded_by       TEXT,
    data_quality_tier   INTEGER NOT NULL CHECK (data_quality_tier BETWEEN 1 AND 5),
    citation_license    TEXT NOT NULL DEFAULT 'Open Government Data / Public Citation',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (factor_id, version)
);
```

---

## 3. Factor Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> Draft : Ingest from Regulatory Filing
    Draft --> Reviewed : Internal Methodological Review
    Reviewed --> Active : Promoted to Production Registry
    Active --> Deprecated : Newer Filing Available (Superseded)
    Active --> Revoked : Erroneous / Withdrawn by Authority
    Deprecated --> [*] : Retained for Historical Replay Only
    Revoked --> [*] : Blocked from New Runs / Audit Flagged
```

- **Draft:** Newly extracted factor from a regulatory filing or publication. Unapproved for calculation.
- **Reviewed:** Verified against primary literature by an environmental data analyst; unit conversions and GWP basis validated.
- **Active:** Deployed to production catalog. Visible to all calculation queries within its `valid_from` to `valid_to` window.
- **Deprecated:** A newer factor version supersedes this entry. It remains queryable solely for reproducing historical calculation receipts.
- **Revoked:** Flagged as erroneous or withdrawn by the originating publisher. New calculations using this factor fail immediately with HTTP 422; existing historical calculations trigger an audit remediation warning.

---

## 4. India-First Reference Factor Catalog

For the Indian operating context, CarbonLab anchors on traceable, peer-reviewed statutory sources:

| Factor ID | Subcategory | Geography | Value | Unit | GWP Basis | Primary Source Authority | Filing Reference | Quality Tier |
|---|---|---|---|---|---|---|---|---|
| `elec_grid_in_cea_v22_net` | Grid Electricity Net | IN-NAT | `0.7160` | kgCO₂e/kWh | IPCC AR6 | Central Electricity Authority (CEA) | CO₂ Baseline Database v22.0 (2024) | Tier 1 (High) |
| `elec_grid_in_cea_v22_cm` | Combined Margin | IN-NAT | `0.7420` | kgCO₂e/kWh | IPCC AR6 | Central Electricity Authority (CEA) | Scope 2 CDM Combined Margin | Tier 1 (High) |
| `lpg_cooking_ppac_ipcc` | Cooking Gas (LPG) | IN-NAT | `2.9830` | kgCO₂e/kg | IPCC AR6 | Petroleum Planning & Analysis Cell (PPAC) | PPAC / MoPNG Fuel Data 2024 | Tier 1 (High) |
| `trans_petrol_car_arai_bs6` | Petrol Compact Car | IN-NAT | `0.1420` | kgCO₂e/km | IPCC AR5 | Automotive Research Association of India (ARAI) | BS-VI Real Driving Emissions 2024 | Tier 2 (Standard) |
| `trans_suv_petrol_arai_bs6` | Petrol SUV | IN-NAT | `0.1880` | kgCO₂e/km | IPCC AR5 | Automotive Research Association of India (ARAI) | BS-VI Real Driving Emissions 2024 | Tier 2 (Standard) |
| `trans_diesel_car_arai_bs6` | Diesel Sedan | IN-NAT | `0.1640` | kgCO₂e/km | IPCC AR5 | Automotive Research Association of India (ARAI) | BS-VI Real Driving Emissions 2024 | Tier 2 (Standard) |
| `trans_ev_2w_arai_cea` | Electric 2-Wheeler | IN-NAT | `0.0229` | kgCO₂e/km | IPCC AR6 | ARAI / CEA Unified Lifecycle | 0.032 kWh/km × CEA Grid | Tier 2 (Standard) |
| `trans_metro_rail_urban` | Rapid Urban Metro | IN-BLR/DEL | `0.0380` | kgCO₂e/p-km | IPCC AR6 | BMRCL / DMRC Sustainability Reports | Annual Environmental Report 2024 | Tier 2 (Standard) |
| `trans_bus_urban_asrtu` | City Diesel Bus | IN-NAT | `0.0280` | kgCO₂e/p-km | IPCC AR5 | ASRTU / MoRTH Operational Statistics | Fleet Operational Metrics 2023-24 | Tier 2 (Standard) |
| `food_diet_lacto_veg_nin` | Lacto-Vegetarian | IN-NAT | `1.8500` | kgCO₂e/day | IPCC AR5 | ICMR - National Institute of Nutrition (NIN) | Indian Food Composition Tables (IFCT) | Tier 3 (Empirical) |
| `waste_msw_tropical_ipcc` | Municipal Solid Waste | IN-NAT | `0.5500` | kgCO₂e/kg | IPCC AR5 | MoEFCC / IPCC Tier-2 FOD Model | Tropical Municipal Waste 2023 | Tier 3 (Empirical) |

---

## 5. Rollback, Deprecation, and Version Pinning

1. **Automatic Historical Pinning:**  
   Every calculation receipt records `factor_id`, `factor_version`, and `factor_content_hash`. Even if the active catalog updates to `v2027.1`, historical audits always load the exact factor tuple pinned at calculation time.
2. **Controlled Rollback:**  
   If a newly deployed factor version is detected to contain an erratum:
   - The faulty factor version is moved to `revoked`.
   - The prior version is restored to `active`.
   - An event `factor.version_revoked` is published to the audit outbox.
   - Impacted calculation receipts generated during the fault window are tagged with `recalculation_recommended`.
