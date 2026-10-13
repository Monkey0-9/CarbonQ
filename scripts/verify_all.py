"""Unified Enterprise Verification Runner for CarbonQ.

Executes all verification gates sequentially and reports a structured summary:
  Gate 1: Code Quality & Linting (Ruff Check)
  Gate 2: Code Formatting (Ruff Format)
  Gate 3: Static Type Analysis (Mypy)
  Gate 4: Full Backend Regression Suite (Pytest 129 Tests)
  Gate 5: 12-Stage Critical User Journey & Fault Injections
  Gate 6: Production Fail-Closed Security Guards
  Gate 7: P0 Milestones Execution-Based Verification Suite (13 P0 Gates)
  Gate 8: PostgreSQL 16 Critical Path Lifecycle (15 Checks)
  Gate 9: Advanced PostgreSQL 16 Multi-Tenant & Concurrency Suite (22 Gates)
  Gate 10: Empirical Research Benchmarks & Ablation Suite (Exp A–G)
  Gate 11: Next.js 14 Frontend TypeScript Validation (npx tsc)
  Gate 12: Next.js 14 Frontend Production Build (npm run build)
"""

import os
import subprocess
import sys
import time

GATE_RESULTS = []


def run_gate(name: str, cmd: list, cwd: str = None) -> bool:
    print(f"\n{'=' * 70}\n[GATE] Running: {name}\nCommand: {' '.join(cmd)}\n{'=' * 70}")
    t0 = time.time()
    res = subprocess.run(cmd, cwd=cwd or os.getcwd())
    elapsed = time.time() - t0
    success = res.returncode == 0
    status_str = "PASSED" if success else "FAILED"
    print(f"--> [{status_str}] {name} in {elapsed:.2f}s")
    GATE_RESULTS.append((name, success, elapsed))
    return success


def main():
    import argparse

    parser = argparse.ArgumentParser(description="CarbonQ Enterprise Verification Runner")
    parser.add_argument(
        "--backend-only", action="store_true", help="Run only backend, research, and database gates"
    )
    parser.add_argument(
        "--frontend-only",
        action="store_true",
        help="Run only frontend TypeScript, build, and E2E gates",
    )
    parser.add_argument(
        "--skip-frontend", action="store_true", help="Skip frontend verification gates"
    )
    parser.add_argument(
        "--skip-backend", action="store_true", help="Skip backend verification gates"
    )
    args = parser.parse_args()

    py = sys.executable

    backend_gates = [
        (
            "1. Ruff Code Quality Linting",
            [py, "-m", "ruff", "check", "carbonq", "backend", "scripts", "tests"],
        ),
        (
            "2. Ruff Formatting Check",
            [py, "-m", "ruff", "format", "--check", "carbonq", "backend", "scripts", "tests"],
        ),
        (
            "3. Mypy Static Type Checking",
            [
                py,
                "-m",
                "mypy",
                "carbonq/core/config.py",
                "carbonq/core/calculation_engine.py",
                "carbonq/models/cqr_uncertainty.py",
            ],
        ),
        ("4. Pytest Full Test Suite", [py, "-m", "pytest", "tests/", "-q"]),
        (
            "5. 12-Stage Critical User Journey",
            [py, "-m", "pytest", "tests/test_critical_user_journey.py", "-v"],
        ),
        ("6. Production Security Guards", [py, "scripts/verify_production.py"]),
        ("7. P0 Milestones Execution Verification", [py, "scripts/verify_p0_issues.py"]),
        ("8. PostgreSQL 16 Critical Path", [py, "scripts/verify_postgres.py"]),
        (
            "9. Advanced PostgreSQL 16 Concurrency & Isolation",
            [py, "scripts/verify_postgres_advanced.py"],
        ),
        ("10. Empirical Research Benchmarks", [py, "carbonq/benchmarks/run_all.py"]),
        (
            "14. Deployment & Migration Rollback Safety",
            [py, "scripts/verify_deployment_rollback.py"],
        ),
    ]

    frontend_gates = [
        ("11. Frontend TypeScript Typecheck", ["npx", "tsc", "--noEmit"], "frontend"),
        ("12. Frontend Next.js Production Build", ["npm", "run", "build"], "frontend"),
        ("13. Frontend Playwright Browser E2E Tests", ["npm", "run", "test:e2e"], "frontend"),
    ]

    if args.backend_only or args.skip_frontend:
        gates = backend_gates
    elif args.frontend_only or args.skip_backend:
        gates = frontend_gates
    else:
        # Full suite: combine backend and frontend
        gates = backend_gates[:-1] + frontend_gates + [backend_gates[-1]]

    all_passed = True
    for item in gates:
        name = item[0]
        cmd = item[1]
        cwd = item[2] if len(item) > 2 else None
        ok = run_gate(name, cmd, cwd=cwd)
        if not ok:
            all_passed = False
            print(f"\n[!] TERMINATING EARLY: {name} failed.")
            break

    print("\n" + "=" * 70)
    print("CARBONQ ENTERPRISE VERIFICATION SCORECARD")
    print("=" * 70)
    for name, success, elapsed in GATE_RESULTS:
        status_tag = "PASS" if success else "FAIL"
        print(f"[{status_tag:4s}] {name:<50} ({elapsed:6.2f}s)")
    print("=" * 70)

    if all_passed:
        print("[SUCCESS] ALL VERIFICATION GATES PASSED (100% PRODUCTION READY)")
        sys.exit(0)
    else:
        print("[FAILURE] ONE OR MORE VERIFICATION GATES FAILED")
        sys.exit(1)


if __name__ == "__main__":
    main()
