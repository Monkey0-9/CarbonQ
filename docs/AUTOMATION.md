# ML Automation: Drift Monitoring & Governed Retraining

CarbonQ ships an automation loop that watches the deployed ML stack for
distribution shift and retrains only when the evidence and the governance rules
both agree.

```
recent activity window ──► PSI (per feature)          ─┐
                       ├─► Mahalanobis outlier rate  ─┼─► decision ─► report ─► retrain (governed)
                       └─► neural reconstruction MAE ─┘
```

## Detectors

| Signal | Implementation | What it catches |
|---|---|---|
| Population Stability Index | `carbonq/automation/drift.py::population_stability_index` | Univariate shift per activity feature (reference quantile bins) |
| Mahalanobis outlier rate | `mahalanobis_distances` | Multivariate/correlation shift, with the cutoff **calibrated** on the reference population (99th percentile by default) |
| Neural reconstruction error | `neural_reconstruction_mae` | The carbon-weighted autoencoder (`data/checkpoints/carbon_autoencoder.pt`) failing to explain production rows. Masks each column in turn and measures error. |

All three signals are reported per feature and combined into one decision.

## Decision policy

| Decision | Trigger (defaults) |
|---|---|
| `none` | All signals below watch bands |
| `watch` | `PSI ≥ 0.10`, outlier rate `≥ 5%`, or reconstruction ratio `≥ 1.25×` |
| `retrain` | `PSI ≥ 0.25`, outlier rate `≥ 10%`, or reconstruction ratio `≥ 1.50×` |

Thresholds live in `DriftThresholds` and are recorded in every report.

## Governance guarantees

- **Reference-anchored**: drift is measured against the training-era population,
  not against the previous run.
- **One retrain per 24h** (`DEFAULT_MIN_INTERVAL_HOURS`); configurable with
  `--min-interval-hours`.
- **No silent loops**: if drift has not materially improved (≥5% PSI reduction)
  since the last automated retrain, the cycle refuses to retrain again and sets
  `escalation: manual_review_required`.
- **Immutable reports**: every run writes
  `results/automation/history/drift_<timestamp>.json` and updates
  `results/automation/latest.json`.
- **Registry integrity**: a retrain runs the canonical
  `carbonq/train.py` pipeline and then `scripts/register_model.py`, so the model
  registry hashes always describe the shipped artifacts.

## Commands

```bash
# Measure drift only (writes a report). Exit code 2 means "retrain recommended".
python -m carbonq.automation --check

# Machine-readable report
python -m carbonq.automation --check --json

# Retrain only if the policy recommends it
python -m carbonq.automation --retrain

# Shorter evaluation window
python -m carbonq.automation --check --window-days 14
```

Equivalent Make targets: `make automation-check`, `make automation-retrain`.

## API

`GET /api/v1/operations/automation` (ADMIN / AUDITOR) returns the latest report.
The endpoint is read-only by design: retraining is a long-running, artifact-
writing operation and stays on the CLI/scheduler boundary.

## Scheduling

Linux cron (daily at 02:00):

```cron
0 2 * * * cd /srv/carbonq && .venv/bin/python -m carbonq.automation --retrain >> var/automation.log 2>&1
```

Windows Task Scheduler:

```powershell
schtasks /Create /SC DAILY /TN "CarbonQ Drift" /TR "python -m carbonq.automation --retrain" /ST 02:00
```

GitHub Actions: `.github/workflows/automation.yml` runs a weekly drift check,
uploads the report as an artifact, and can trigger a governed retrain manually.

## Tests

`tests/test_automation_drift.py` covers PSI, Mahalanobis width validation,
stable-population behaviour, retrain escalation, and neural-ratio escalation.
