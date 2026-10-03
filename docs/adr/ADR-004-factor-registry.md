# ADR-004: Versioned Append-Only Emission Factor Registry

* **Status:** Accepted
* **Date:** 2026-10-02
* **Deciders:** CarbonQ Core Architecture Team

---

## Context
Emission factors change over time as power grid mixes green, vehicle standards tighten (e.g., BS-IV to BS-VI), and agricultural LCA methodologies evolve. If emission factors are hardcoded in application logic or mutated in-place, historical calculations become unreproducible and corporate audit trails fail.

## Decision
We implement a **Versioned Append-Only Factor Registry** stored in declarative JSON catalogs under `data/factors/`.
1. Every emission factor possesses an immutable composite key, authority citation, valid date range, and uncertainty percentage.
2. In-place factor mutation is strictly forbidden. Updates require appending a new version entry.
3. Upon initialization, the registry hashes the concatenated factor files and computes a master SHA-256 integrity checksum (`registry_hash`).
4. Every computation contract embeds the specific factor ID and authority citation used.

## Alternatives Considered
1. **Hardcoded Factor Constants in Code:** Fragile, unversioned, and impossible to audit or update without code deploys.
2. **Dynamic Web Scraping / Live API Lookups:** Subject to network failures, breaking schema changes, and non-deterministic audit drift.
3. **Database-Only Factors Table:** Allows accidental SQL updates (`UPDATE factors SET value = ...`) that retroactively corrupt historical calculations.

## Why Selected
Git-tracked declarative JSON files provide complete transparent version control, automated diff reviews, and cryptographic immutability.

## Consequences
- **Positive:** Bit-for-bit historical reproducibility; full ISO 14064-1 compliance; verifiable SHA-256 audit trails.
- **Negative:** Adding factors requires updating JSON files and re-verifying the registry checksum.
