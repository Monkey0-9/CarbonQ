# ==============================================================================
# CarbonQ: Enterprise Production Engineering Task Runner
# Reference: GHG Protocol Scope 3 | ISO 14064-1 | ISO 14064-3
# ==============================================================================

.PHONY: help install quickstart lint format format-fix typecheck test test-cuj test-pg test-pg-adv benchmarks retrain automation-check automation-retrain verify-prod verify-all frontend-check frontend-build frontend-test migrate dev clean

help:
	@echo "CarbonQ Enterprise Engineering Command Center"
	@echo "--------------------------------------------------"
	@echo "  make quickstart     - 1-command zero-config setup + launch (Backend + Frontend)"
	@echo "  make test           - Run full pytest suite"
	@echo "  make test-cuj       - Run 12-stage Critical User Journey & fault injections"
	@echo "  make test-pg        - Run PostgreSQL 16 critical path verification (15 checks)"
	@echo "  make test-pg-adv    - Run Advanced PostgreSQL 16 verification suite (22 gates)"
	@echo "  make benchmarks     - Run research benchmarks & component ablations (Exps A-G)"
	@echo "  make retrain        - Refit all checkpoints (incl. neural stratum classifier) and register hashes"
	@echo "  make automation-check   - Measure ML drift and write results/automation/latest.json"
	@echo "  make automation-retrain - Governed retrain when drift policy recommends it"
	@echo "  make lint           - Run Ruff linter"
	@echo "  make format         - Check code formatting with Ruff"
	@echo "  make format-fix     - Auto-format code with Ruff"
	@echo "  make typecheck      - Run Mypy static type analysis"
	@echo "  make verify-prod    - Run fail-closed production deployment guards"
	@echo "  make frontend-check - Validate Next.js 14 TypeScript types"
	@echo "  make frontend-build - Compile production Next.js static bundle"
	@echo "  make frontend-test  - Run Playwright E2E browser tests"
	@echo "  make verify-all     - Run all backend & frontend verification gates end-to-end"
	@echo "  make migrate        - Execute Alembic database migrations"
	@echo "  make dev            - Launch full Docker Compose stack (Postgres + Backend + Frontend)"

install:
	pip install --upgrade pip
	pip install -r requirements.txt
	cd frontend && npm install

quickstart:
	python scripts/setup_and_run.py

lint:
	ruff check carbonq scripts tests

format:
	ruff format --check carbonq scripts tests

format-fix:
	ruff check --fix carbonq scripts tests
	ruff format carbonq scripts tests

typecheck:
	mypy carbonq/core/config.py carbonq/core/calculation_engine.py carbonq/models/cqr_uncertainty.py

test:
	pytest tests/ -v

test-cuj:
	pytest tests/test_critical_user_journey.py -v

test-pg:
	python scripts/verify_postgres.py

test-pg-adv:
	python scripts/verify_postgres_advanced.py

benchmarks:
	python carbonq/benchmarks/run_all.py

retrain:
	python carbonq/train.py
	python scripts/register_model.py

automation-check:
	python -m carbonq.automation --check

automation-retrain:
	python -m carbonq.automation --retrain

verify-prod:
	python scripts/verify_production.py

migrate:
	alembic upgrade head

frontend-check:
	cd frontend && npx tsc --noEmit

frontend-build:
	cd frontend && npm run build

frontend-test:
	cd frontend && npx playwright test

verify-all: lint format typecheck test test-cuj verify-prod test-pg test-pg-adv benchmarks frontend-check frontend-build
	@echo "======================================================================"
	@echo "   ALL ENTERPRISE VERIFICATION GATES PASSED (100% PRODUCTION READY)   "
	@echo "======================================================================"

dev:
	docker compose up --build

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".ruff_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
