# ADR 0003: Append-Only Governed Factor Registry with Cryptographic Hashing

* **Status:** Accepted
* **Date:** 2026-10-02
* **Deciders:** CarbonLab Core Architecture Team
* **Target Audience:** Data Governance, Security, and Compliance Auditing

---

## Context & Problem Statement

Emission factor values frequently evolve as power grids decarbonize, vehicle fuel efficiency improves, or regulatory bodies update GWP metrics (e.g. transitioning from IPCC AR5 to AR6). If an organization updates emission factor rows directly in a database table via in-place `UPDATE` statements:
1. Past calculation results become unreproducible because the factor value that existed at the time of the calculation is permanently lost.
2. Historical ESG reports cannot be audited or replayed.
3. Malicious or accidental edits can retroactively greenwash corporate emission baselines.

## Decision Drivers

- **Zero Retroactive Mutation:** Historical calculation receipts must remain bit-exact reproducible indefinitely.
- **Traceable Version Lineage:** Every factor change must record who approved it, the regulatory filing citation, and the active date range.
- **Tamper Evidence:** Any modification to factor values must produce a detectable cryptographic divergence.

## Considered Options

1. **Option A:** Relational database table with mutable in-place updates.
2. **Option B:** Git-versioned JSON factor catalog with immutable release tags and SHA-256 digests.
3. **Option C:** Dual-layer hybrid: Git-backed versioned JSON manifests mirrored into an append-only SQL table with composite key `(factor_id, version)`.

## Decision Outcome

Chosen **Option C: Git-Backed Append-Only Factor Registry**.

### Key Architectural Invariants
1. **Primary Key `(factor_id, version)`:** Factor tables enforce uniqueness on `(factor_id, version)`. An existing version record is immutable and cannot be overwritten.
2. **Lifecycle State Transition:** A factor version progresses through `draft` → `reviewed` → `active` → `deprecated` → `revoked`.
3. **Cryptographic Content Digest:** Every factor definition contains a computed `content_hash = SHA256(canonical_json(factor))`.
4. **Receipt Binding:** When an emission calculation runs, the generated `CalculationReceipt` stores `factor_id`, `version`, and `content_hash`.
5. **Replay Invariant:** The replay endpoint (`POST /v1/calculations/{id}/replay`) resolves the exact historical factor version bound to the receipt, guaranteeing reproducible output even decades after publication.

### Consequences

#### Positive
- Enables auditable regulatory compliance with ISO 14064-1 data quality and lineage standards.
- Protects historical emissions disclosures from silent retroactive alteration.
- Enables seamless rollback: revoking a flawed factor does not mutate past calculation logs, but flags them transparently for review.

#### Negative / Trade-Offs
- Factor catalog queries must filter by `valid_from <= date <= valid_to` and `status = 'active'`, adding minor index lookup overhead.
- Storage footprint grows monotonically with factor updates (negligible for tabular factor data).
