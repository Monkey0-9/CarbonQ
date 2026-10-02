# Contributing to CarbonLab

Thank you for your interest in contributing to CarbonLab (CarbonQ Core). We maintain rigorous engineering, testing, and metrological standards to ensure auditability and scientific credibility.

---

## 1. Development Principles

1. **Deterministic Baseline as Anchor:** Machine learning models must remain strictly bounded residuals ($|\hat{R}| \le 0.35 E_{\text{base}}$). Never replace deterministic emission factors with unconstrained ML predictions.
2. **Physical Invariants:** All code contributions must satisfy the core accounting invariants:
   - $E(0) = 0$: Exactly zero activity yields zero gross emissions.
   - Non-negativity: Gross activity emissions cannot be negative ($E \ge 0$).
   - Unit safety: Dimensional units must be normalized and validated at API boundaries.
3. **No Retroactive Mutation:** Factor registry catalogs are append-only. Never modify an existing active factor in place.

---

## 2. Setting Up Local Environment

```bash
# Clone repository
git clone https://github.com/carbonlab/carbonq.git
cd carbonq

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # Or on Windows: .venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

---

## 3. Testing & Quality Verification

Before submitting any Pull Request, ensure all tests pass:

```bash
# Run complete test suite (Unit, Integration, Hypothesis Property Tests)
pytest tests/ -v

# Run scientific offline verification
python demo_today.py
```

All 49+ tests must pass with zero invariant violations.

---

## 4. Submitting a Pull Request

- Provide a clear, descriptive title referencing the issue or feature.
- Include unit/property tests covering any new calculation or invariant logic.
- Ensure documentation is updated if API contracts, factors, or architectures change.
