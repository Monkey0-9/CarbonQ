# CarbonQ — Previous Plan (Recovered) + Completion Status — 2026-10-02

## 1. Original Plan (reconstructed from code + README + tests)
1. **Metrology core**: E_base=ΣA·EF, GUM error prop, normalize (mi→km, MJ/BTU→kWh, lb→kg), invariants (zero=zero, negative reject, |R|≤0.35·E_base).
2. **Registry**: CEA v22.0 (0.716), ARAI BS-VI 2024, IFCT 2017+Poore, IPCC T2, EIO-LCA, versioned + sha256 hash.
3. **ML hybrid**: LightGBM residual + 0.35 clip + E_hat=max(0,E_base+R). Autoencoder imputer (-43% vs MICE). Participant-disjoint splits.
4. **UQ**: Mondrian group-conditional CQR q05/q95, 90% per-group target (measured PICP 89.1%, MPIW 1.32).
5. **API**: POST batch / calculate / what-if / assistant/chat + GET provenance/{id}. Canonical contract (computation_id, metrics, breakdown, interval, SHAP, provenance).
6. **Guardrail**: Ollama never computes, regex verifier tol 0.05, 3.5s timeout → deterministic fallback template.
7. **Frontend**: Overview / What-If / AI Auditor / Provenance (Next.js 14).
8. **Benchmarks §9** (original plan figures, later corrected in §5): A 0.38 vs 0.65 OOD +7.1% | B -43% | C +10.5%/+7.9% | D PICP 90.8%.
9. **Deploy**: docker compose (postgres + api + web + ollama), MOCK_OLLAMA=true for today.
10. **Tests**: 16 tests (invariants, metrology, guardrail, e2e API).

## 2. Status TODAY — ALL COMPLETE ✅
- `pytest tests/`: **43 passed** (2026-10-02; see §5 for the correctness audit).
- Demo ledger: 9.74 kg, interval [8.45-11.20], baseline 8.62 (matches README 2-min script).
- What-If: 18km car→metro saves 2.38 kg (24.4%).
- Guardrail: passed/fallback both 200, offline-safe.

## 3. What was added in rush completion (today)
- `docs/plans/PLAN.md` (this file) — plan recovery.
- `frontend/components/*` — missing tiles/table/badge for enterprise polish.
- `exports/client-packs/*.json` — 20 white-label packs + 20 executive dossiers.
- `generate_client_packs.py` — single source of truth: computes verified numbers and emits JSON packs, enterprise dossiers, per-client summaries and `all_clients.csv`.
- `exports/CLIENT_DELIVERY_TODAY.md` — 2-min script + procurement language per client (20 clients).
- `demo_today.py` — one-click offline demo (no docker needed) proving all 20 client scenarios.
- `CLIENT_HANDOFF_CHECKLIST.md` — what to send by EOD.

## 4. How to demo in 2 min (any client)
```powershell
docker compose up --build
# API http://localhost:8000/docs | Web http://localhost:3000
python demo_today.py  # offline, no docker, prints all 20 clients
python generate_client_packs.py  # regenerate packs + dossiers + CSV
pytest tests/ -q      # 43 passed
```

---

## 5. Completion pass — correctness audit (2026-10-02)

A full audit of the codebase surfaced several defects that made documented
claims unreproducible. All were fixed and are now covered by tests.

### 5.1 Conformal coverage was overstated (research-integrity issue)
The docs claimed **PICP 90.8%**. Measured coverage of the shipped pooled CQR was
**84.2%**.

*Root cause:* split conformal prediction guarantees coverage only when the
calibration and test sets are **exchangeable**. CarbonQ splits by participant,
which deliberately breaks that assumption. Calibration coverage was exactly
90.0% as designed, but it did not transfer to unseen personas.

*Fix:* implemented **Mondrian (group-conditional)** calibration
(`carbonq/models/cqr_uncertainty.py`) — an independent conformal correction per
population stratum, giving a valid **per-group** guarantee under participant
shift. Pooled calibration retained as fallback.

| Variant | Test PICP | Width |
|---|---|---|
| Pooled CQR (previous) | 84.2% | 1.07 kg |
| Normalized (adaptive scale) | 84.2% | 1.07 kg |
| Relative-residual (÷ E_base) | 81.0% | 0.85 kg |
| **Mondrian (shipped)** | **89.1%** | 1.32 kg |

Honest position recorded in README §4 and MODEL_CARD §4: aggregate coverage is
**89.1%** (per-stratum 85.6–91.9%), marginally under the nominal 90% target. The
guarantee holds *in expectation over calibration draws*, so no strict ≥90% bound
is claimed under distribution shift.

### 5.2 Silent checkpoint path bug (highest impact)
`carbonq/api/v1/emissions.py` resolved the repo root three `dirname()` calls up
instead of four, so `CHECKPOINT_DIR` pointed at a non-existent
`carbonq/data/checkpoints`. The API therefore **never loaded the trained
models** and silently served heuristic estimates, while `carbonq train` wrote
them to the correct location. Fixed; `test_api_loads_trained_models_not_heuristics`
and `test_calculate_uses_trained_model_not_heuristic` now guard it.

### 5.3 Benchmark ran on a different dataset than training
`carbonq/benchmarks/run_all.py` had the same off-by-one root bug, so its cache
lookup missed and it silently regenerated a 200-persona dataset instead of using
the 250-persona one the checkpoints were trained on — making published numbers
irreproducible. Fixed; path resolution is now asserted in tests.

### 5.4 Deployment wiring gaps
- `psycopg` was missing from `requirements.txt` while compose sets a
  `postgresql://` URL — the containerized backend would have crashed on boot.
  Also added `joblib` (model persistence) and `torch` (loading the shipped
  `.pt` checkpoint).
- `docker-compose.yml` had no `frontend` service despite the README advertising
  a dashboard on `:3000`. Added.
- `MOCK_OLLAMA` was documented but **never read by any code**. Now honoured by
  `carbonq/assistant/ollama_client.py`, which short-circuits to the deterministic
  circuit-breaker path with no network call. `OLLAMA_BASE_URL` / `OLLAMA_MODEL`
  are now env-configurable instead of hardcoded.
- Added `.gitignore` (`__pycache__`, `*.db`, `node_modules`, `.next`, `.env`).

### 5.5 Mondrian calibration exposed through the API
`OperationalContextInput.stratum` (1–4) added; when supplied, the emissions
endpoint applies the per-stratum correction. Omitting it falls back to pooled
calibration.

### 5.7 Second pass — mislabelled uncertainty bands
A follow-up sweep found the same defect class in three more places: a fixed
symmetric margin presented as a calibrated conformal interval.

- **`demo_today.py`** hardcoded `e_hat ± 1.25 / 1.45` but printed it as
  "CQR 90% Interval", and its footer claimed to verify "CQR coverage" — it does
  not, since no calibrator is involved. Relabelled "Indicative Band"; the footer
  now states what is and is not verified.
- **`carbonq/cli.py`** printed `hybrid_e ± 1.25` as a "90% Conformal Interval".
  It now loads the trained hybrid engine and Mondrian calibrator and reports a
  genuine conformal interval, or says plainly that checkpoints are unavailable.
  It never substitutes a hand-tuned margin for a conformal one.
- **`generate_client_packs.py`** labelled its `±1.29 / 1.46` margin "90%
  Conformal Prediction Interval" across all 20 client dossiers — the artefacts
  most likely to be sent to external parties. Relabelled, with a pointer to the
  API for the certified interval. All 20 packs regenerated.

Also corrected:
- **Population size**: the paper claimed 1,000 personas / 365,000 instances; the
  shipped checkpoints are trained on 250 personas / 45,000. Corrected, with the
  reproduction command and a note that `--personas` / `--days` scale it.
- **`PAPER.md`** at the repo root is a near-duplicate of
  `docs/RESEARCH_PAPER.md` that had received only part of the corrections. Synced
  from the canonical file to prevent the two drifting apart again.
- **Table 5 / README §3 headers** relabelled from "CQR 90% Interval" to
  "Indicative Band"; all cohort values were verified to match `demo_today.py`
  exactly.

Three regression tests were added so this class of bug cannot return silently:
the demo and CLI may not label a heuristic band as conformal, and the three
primary docs may not cite the unreproducible 90.8% figure.

### 5.8 Verification status
- `pytest tests/`: **43 passed** (18 pre-existing + 25 new).
- `python carbonq/benchmarks/run_all.py`: all 4 experiments complete on the
  trained dataset.
- `python demo_today.py`: 5/5 cohorts verified.
- All 6 REST endpoints verified end-to-end against the trained models.
- **Not verified:** `docker compose up --build` was not executed in this
  environment, so the container path remains unproven.
