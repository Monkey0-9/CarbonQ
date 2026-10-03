# ADR-005: Model Checkpoint Versioning and Participant-Disjoint Evaluation

* **Status:** Accepted
* **Date:** 2026-10-02
* **Deciders:** CarbonQ Core Architecture Team

---

## Context
Machine learning models deployed for environmental accounting can quietly drift or overfit if trained on naive random splits or serialized without strict versioning. In personal activity data, random splits cause data leakage because days from the same individual appear in both training and test sets, inflating apparent performance and masking generalization failure.

## Decision
1. **Checkpoint Versioning:** Serialized model artifacts (`hybrid_residual_lgb.pkl`, `cqr_calibrator.pkl`, `carbon_autoencoder.pt`) are stored in `data/checkpoints/` with companion metadata recording hyperparameter configurations, dataset checksums, and training git commit hashes.
2. **Participant-Disjoint Partitioning:** All research and production benchmarks must evaluate generalization on **participant-disjoint splits** (where no individual in the test set exists in the training set).
3. **Mondrian Calibration:** Conformal quantile regression calibrators are trained with group-conditional stratification across demographic strata to prevent coverage collapse.

## Alternatives Considered
1. **Random 80/20 Train/Test Split:** Shows artificially low MAE (0.073 kg), but fails completely when evaluated on new participants in production (MAE rises to 0.304 kg).
2. **Direct Pickling without Version Metadata:** Fragile and susceptible to silent Python or library ABI incompatibilities.

## Why Selected
Enforcing participant-disjoint splits ensures that published benchmark figures (such as MAE 0.304 kg and 89.1% conformal coverage) reflect true real-world generalization to new unobserved users.

## Consequences
- **Positive:** Honest, scientifically defensible evaluation; reproducibility across teams; zero train/test contamination.
- **Negative:** Reported error metrics are higher than naive random splits, but reflect genuine production performance.
