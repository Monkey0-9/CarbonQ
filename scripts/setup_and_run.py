"""
CarbonQ One-Command Easy Setup & Launcher.

Works out-of-the-box for beginners on Windows, macOS, and Linux:
  1. Ensures .env exists (defaults to local SQLite so no Postgres/Docker is needed)
  2. Installs Python & Node.js dependencies if missing
  3. Initializes & seeds the database if needed
  4. Trains & registers ML/neural models with live global data if checkpoints are missing
  5. Starts Backend (http://localhost:8000) + Frontend (http://localhost:3000)

Usage:
  python scripts/setup_and_run.py             # Setup + launch backend & frontend
  python scripts/setup_and_run.py --setup-only  # Setup only (no servers)
  python scripts/setup_and_run.py --retrain     # Force live-data retrain before launch
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIR = os.path.join(ROOT, "frontend")
ENV_PATH = os.path.join(ROOT, ".env")
CHECKPOINT_FILE = os.path.join(ROOT, "data", "checkpoints", "hybrid_residual_lgb.pkl")
DB_FILE = os.path.join(ROOT, "carbonq.db")


def _run(cmd: list[str], cwd: str = ROOT, check: bool = True) -> int:
    print(f"  > {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=cwd)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd)}")
    return res.returncode


def ensure_env() -> None:
    if os.path.exists(ENV_PATH):
        print("[1/5] .env already exists.")
        return
    print("[1/5] Creating default .env for zero-config local run...")
    with open(ENV_PATH, "w", encoding="utf-8") as fh:
        fh.write(
            "APP_ENV=development\n"
            "DATABASE_URL=sqlite:///./carbonq.db\n"
            "OLLAMA_BASE_URL=http://localhost:11434\n"
            "OLLAMA_MODEL=qwen2.5:7b\n"
            "OLLAMA_ENABLED=false\n"
            "ALLOWED_ORIGINS=http://localhost:3000\n"
            "LOG_LEVEL=INFO\n"
            "RATE_LIMIT=100/minute\n"
            "MODEL_PATH=./data/checkpoints\n"
            "FACTOR_REGISTRY_PATH=./data/factors\n"
            "JWT_SECRET=dev_only_carbonq_local_secret_key_change_in_prod\n"
            "DOSSIER_SIGNING_KEY=dev_only_carbonq_dossier_key_change_in_prod\n"
            "NEXT_PUBLIC_API_URL=http://localhost:8000\n"
        )


def ensure_dependencies() -> None:
    print("[2/5] Checking Python & Node.js dependencies...")
    try:
        import fastapi  # noqa: F401
        import lightgbm  # noqa: F401
    except ImportError:
        print("  Installing Python packages from requirements.txt...")
        _run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])

    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    if not shutil.which(npm_cmd):
        raise RuntimeError(
            "Node.js / npm not found. Install Node.js 18+ from https://nodejs.org/ and re-run."
        )
    if not os.path.exists(os.path.join(FRONTEND_DIR, "node_modules")):
        print("  Installing frontend packages (npm install)...")
        _run([npm_cmd, "install"], cwd=FRONTEND_DIR)


def ensure_database() -> None:
    if os.path.exists(DB_FILE) and os.path.getsize(DB_FILE) > 0:
        print("[3/5] Local database (carbonq.db) ready.")
        return
    print("[3/5] Initializing and seeding local database...")
    _run([sys.executable, os.path.join("scripts", "seed.py")])


def ensure_models(force_retrain: bool = False) -> None:
    if not force_retrain and os.path.exists(CHECKPOINT_FILE):
        print("[4/5] Trained ML & neural checkpoints ready.")
        return
    print("[4/5] Training ML & neural models with live + historical global data...")
    _run(
        [
            sys.executable,
            os.path.join("scripts", "train.py"),
            "--live",
            "--personas",
            "300",
            "--days",
            "180",
        ]
    )
    _run([sys.executable, os.path.join("scripts", "register_model.py")])


def launch_servers(open_browser: bool = True) -> None:
    print("[5/5] Starting CarbonQ Backend (port 8000) & CarbonLab Frontend (port 3000)...")
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"

    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "carbonq.api.main:app", "--host", "0.0.0.0", "--port", "8000"],
        cwd=ROOT,
    )
    frontend = subprocess.Popen(
        [npm_cmd, "run", "dev"],
        cwd=FRONTEND_DIR,
    )

    print("\n" + "=" * 60)
    print("  CarbonQ + CarbonLab is running!")
    print("  Frontend UI : http://localhost:3000")
    print("  Backend API : http://localhost:8000/docs")
    print("  Press Ctrl+C to stop both servers.")
    print("=" * 60 + "\n")

    if open_browser:
        time.sleep(3.0)
        try:
            webbrowser.open("http://localhost:3000")
        except Exception:
            pass

    def _shutdown(*_args: object) -> None:
        for proc in (frontend, backend):
            if proc.poll() is None:
                proc.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    try:
        while backend.poll() is None and frontend.poll() is None:
            time.sleep(1.0)
    except KeyboardInterrupt:
        _shutdown()


def launch_docker(with_ai: bool = False) -> None:
    if not shutil.which("docker"):
        raise RuntimeError(
            "Docker not found. Install Docker Desktop from https://www.docker.com/products/docker-desktop/."
        )
    ensure_env()
    print("[Docker] Building and starting Postgres + Backend + Frontend...")
    cmd = ["docker", "compose"]
    if with_ai:
        cmd.extend(["--profile", "ai"])
    cmd.extend(["up", "--build"])
    _run(cmd)


def main() -> None:
    parser = argparse.ArgumentParser(description="CarbonQ Easy Setup & Launcher")
    parser.add_argument("--setup-only", action="store_true", help="Run setup without starting servers.")
    parser.add_argument("--retrain", action="store_true", help="Force live-data model retraining.")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser.")
    parser.add_argument("--docker", action="store_true", help="Launch full stack via Docker Compose.")
    parser.add_argument("--with-ai", action="store_true", help="Include local Ollama AI container in Docker mode.")
    args = parser.parse_args()

    if args.docker:
        launch_docker(with_ai=args.with_ai)
        return

    ensure_env()
    ensure_dependencies()
    ensure_database()
    ensure_models(force_retrain=args.retrain)

    if args.setup_only:
        print("\nSetup complete! Run `python scripts/setup_and_run.py` (or double-click start.bat) to launch.")
        return

    launch_servers(open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
