#!/usr/bin/env sh
set -eu

echo "[CarbonQ Docker] Initializing database & emission factors..."
python scripts/seed.py || true

if [ ! -f "/app/data/checkpoints/hybrid_residual_lgb.pkl" ]; then
  echo "[CarbonQ Docker] Training ML & neural models with live global data..."
  python scripts/train.py --live --personas 250 --days 180
  python scripts/register_model.py
fi

echo "[CarbonQ Docker] Starting FastAPI backend on :8000..."
exec uvicorn carbonq.api.main:app --host 0.0.0.0 --port 8000
