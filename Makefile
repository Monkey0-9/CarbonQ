.PHONY: reproduce test migrate seed registry verify dev

reproduce:
	python scripts/reproduce.py

test:
	pytest tests/ -q

migrate:
	alembic upgrade head

seed:
	python scripts/seed.py

registry:
	python scripts/register_model.py

verify:
	python scripts/verify_production.py

dev:
	docker compose up --build
