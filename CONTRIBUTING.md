# Contributing to CarbonQ

Thank you for your interest in contributing to CarbonQ (and the CarbonLab UI). We maintain strict engineering, testing, and metrological standards to keep every footprint calculation auditable and reproducible.

---

## 1. Core Engineering Principles

1. **Deterministic Baseline as Anchor:** Machine learning models must remain strictly bounded residuals ($|\hat{R}_{\text{proj}}| \le 0.35 E_{\text{base}}$). Never replace deterministic emission factors with unconstrained ML predictions.
2. **Physical Invariants:** All code contributions must satisfy the core accounting invariants:
   - $E(0) = 0$: Zero activity yields zero gross emissions.
   - Non-negativity: Gross activity emissions cannot be negative ($E \ge 0$).
   - Unit safety: Dimensional units must be normalized and validated at API boundaries.
3. **No Retroactive Mutation:** Factor registry catalogs are append-only. Never modify an existing active factor in place.

---

## 2. Local Development Setup

```bash
# Clone repository
git clone https://github.com/Monkey0-9/CarbonQ.git
cd CarbonQ

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows PowerShell: .\.venv\Scripts\Activate.ps1

# Install Python & Node dependencies
pip install --upgrade pip
pip install -r requirements.txt
cd frontend && npm install && cd ..
```

---

## 3. Quality & Verification Checks

Before opening a Pull Request, run the verification checks:

```bash
# Backend unit, integration, ML, security, and property tests
pytest tests/ -v

# Linter & formatting
ruff check carbonq scripts tests
ruff format --check carbonq scripts tests

# Static type checking
mypy carbonq/core/config.py carbonq/core/calculation_engine.py carbonq/models/cqr_uncertainty.py

# Frontend TypeScript check
cd frontend && npm run typecheck
```

You can also run the full 12-gate verification suite via `python scripts/verify_all.py` (or `make verify-all`).

---

## 4. Submitting a Pull Request

- Use the issue templates in [`.github/ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE/) for bug reports, feature requests, or metrology enhancements.
- Provide a clear title and summary referencing the relevant issue or invariant.
- Include unit or property tests covering any new calculation, guardrail, or ML logic.
- Update documentation if API contracts, emission factors, or architectural boundaries change.
