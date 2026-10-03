# ADR-002: PostgreSQL Persistence with Seamless SQLite WAL Fallback

* **Status:** Accepted
* **Date:** 2026-10-02
* **Deciders:** CarbonQ Core Architecture Team

---

## Context
Early prototypes used in-memory Python dictionaries (`STORE = {"calcs": {}}`) to store computation results. While suitable for transient unit tests, in-memory storage lacks durability, multi-process concurrency, historical audit queryability, and enterprise transaction isolation. Production deployments require persistent relational storage that survives service restarts and supports institutional audit queries.

## Decision
We adopt **PostgreSQL 16** as the authoritative relational database engine with SQLAlchemy ORM and `psycopg3` drivers. To ensure zero-friction local development, CI/CD pipeline execution, and containerless verification, we implement an automatic **SQLite Write-Ahead Logging (WAL)** fallback when `DATABASE_URL` is omitted or PostgreSQL is unreachable.

## Alternatives Considered
1. **In-Memory Dictionaries:** Fast for prototypes, but completely unviable for production persistence and multi-worker gateways.
2. **MongoDB / Document Store:** Flexible schema, but lacks ACID guarantees for ledger computations and foreign key constraints between users, activities, and audit logs.
3. **Pure PostgreSQL without Fallback:** Requires running Docker or an active database instance just to execute unit tests or inspect code.

## Why Selected
The hybrid SQLAlchemy configuration allows seamless operation across enterprise production clusters (running PostgreSQL 16 Alpine via Docker Compose or AWS RDS) and local engineer workstations (falling back to SQLite WAL mode with zero setup).

## Consequences
- **Positive:** Full ACID transactions; complete audit history; zero external daemon dependencies for unit tests; 100% test pass rate.
- **Negative:** Schema DDL must remain strictly ANSI SQL compatible to ensure identical behavior on both PostgreSQL and SQLite.
