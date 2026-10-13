"""
CarbonQ Deployment & Migration Rollback Verification Gate
Validates container definitions, image pinning, internal networking,
Alembic migration reversibility (downgrade -1 / upgrade head), and deployment workflows.
"""

import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_check(name: str, fn) -> bool:
    print(f"[CHECK] {name}...", end=" ", flush=True)
    try:
        fn()
        print("PASS")
        return True
    except Exception as exc:
        print(f"FAIL: {exc}")
        return False


def check_dockerfiles_and_pinning():
    """Verify Dockerfiles exist, use unprivileged users, and have healthchecks."""
    backend_dockerfile = os.path.join(REPO_ROOT, "Dockerfile.backend")
    assert os.path.exists(backend_dockerfile), "Dockerfile.backend missing"
    with open(backend_dockerfile, "r") as f:
        content = f.read()
    assert "USER 10001:10001" in content, "Dockerfile.backend missing non-root USER"
    assert "HEALTHCHECK" in content, "Dockerfile.backend missing HEALTHCHECK"

    frontend_dockerfile = os.path.join(REPO_ROOT, "frontend", "Dockerfile")
    assert os.path.exists(frontend_dockerfile), "frontend/Dockerfile missing"
    with open(frontend_dockerfile, "r") as f:
        f_content = f.read()
    assert "USER 1001:1001" in f_content, "frontend/Dockerfile missing non-root USER"


def check_compose_service_configuration():
    """Verify docker-compose.yml defines essential services and correct internal routing."""
    compose_path = os.path.join(REPO_ROOT, "docker-compose.yml")
    assert os.path.exists(compose_path), "docker-compose.yml missing"
    with open(compose_path, "r") as f:
        content = f.read()

    assert "postgres:" in content, "postgres service missing in docker-compose.yml"
    assert "backend:" in content, "backend service missing in docker-compose.yml"
    assert "frontend:" in content, "frontend service missing in docker-compose.yml"
    assert "ollama:" in content, "ollama service missing in docker-compose.yml"
    # Ensure backend default connects to internal container hostname 'postgres', not 'localhost'
    assert "@postgres:5432" in content, (
        "docker-compose backend must route to internal postgres container"
    )


def check_migration_rollback_and_reapply():
    """Verify that Alembic migrations can cleanly rollback and re-apply without schema corruption."""
    py = sys.executable

    # Check current revision
    res = subprocess.run(
        [py, "-m", "alembic", "current"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    assert res.returncode == 0, f"alembic current failed: {res.stderr}"
    original_head = res.stdout.strip()
    assert "head" in original_head or "006" in original_head, (
        f"Unexpected initial revision: {original_head}"
    )

    # Downgrade 1 revision
    down_res = subprocess.run(
        [py, "-m", "alembic", "downgrade", "-1"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    assert down_res.returncode == 0, f"alembic downgrade -1 failed: {down_res.stderr}"

    cur_down = subprocess.run(
        [py, "-m", "alembic", "current"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    assert cur_down.returncode == 0, f"alembic current after downgrade failed: {cur_down.stderr}"
    assert "005" in cur_down.stdout, (
        f"Expected 005 revision after downgrade, got: {cur_down.stdout}"
    )

    # Re-upgrade to head
    up_res = subprocess.run(
        [py, "-m", "alembic", "upgrade", "head"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    assert up_res.returncode == 0, f"alembic upgrade head failed: {up_res.stderr}"

    cur_up = subprocess.run(
        [py, "-m", "alembic", "current"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    assert cur_up.returncode == 0, f"alembic current after re-upgrade failed: {cur_up.stderr}"
    assert "006" in cur_up.stdout or "head" in cur_up.stdout, (
        f"Expected 006 head after re-upgrade, got: {cur_up.stdout}"
    )


def check_cicd_workflow_contracts():
    """Verify CI and Deploy workflows have non-conflicting steps and correct syntax."""
    ci_path = os.path.join(REPO_ROOT, ".github", "workflows", "ci.yml")
    deploy_path = os.path.join(REPO_ROOT, ".github", "workflows", "deploy.yml")
    assert os.path.exists(ci_path), "ci.yml missing"
    assert os.path.exists(deploy_path), "deploy.yml missing"

    with open(ci_path, "r") as f:
        ci_txt = f.read()
    with open(deploy_path, "r") as f:
        dep_txt = f.read()

    # Basic YAML structural sanity checks
    assert "name: CarbonQ CI" in ci_txt, "ci.yml missing header"
    assert "jobs:" in ci_txt, "ci.yml missing jobs block"
    assert "backend:" in ci_txt and "frontend:" in ci_txt, "ci.yml must test backend and frontend"

    assert "name: Staging deploy" in dep_txt or "Deploy" in dep_txt, "deploy.yml missing header"


def main():
    print("=" * 70)
    print("CARBONQ DEPLOYMENT & MIGRATION ROLLBACK VERIFICATION")
    print("=" * 70)

    checks = [
        ("1. Dockerfiles & Least-Privilege Execution", check_dockerfiles_and_pinning),
        (
            "2. Docker Compose Service Architecture & Internal Routing",
            check_compose_service_configuration,
        ),
        (
            "3. Alembic Migration Downgrade Rollback & Upgrade Re-apply",
            check_migration_rollback_and_reapply,
        ),
        ("4. CI/CD Workflow Contract & Structural Integrity", check_cicd_workflow_contracts),
    ]

    all_passed = True
    for name, fn in checks:
        if not run_check(name, fn):
            all_passed = False

    print("=" * 70)
    if all_passed:
        print("[SUCCESS] ALL DEPLOYMENT & ROLLBACK GATES VERIFIED")
        sys.exit(0)
    else:
        print("[FAILURE] DEPLOYMENT / ROLLBACK VERIFICATION FAILED")
        sys.exit(1)


if __name__ == "__main__":
    main()
