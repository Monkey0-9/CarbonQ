# CarbonQ Production Deployment Guide

Operational handbook for deploying the CarbonQ carbon intelligence platform across containerized and bare-metal environments.

---

## 1. Quickstart with Docker Compose

The complete system (PostgreSQL 16, FastAPI backend gateway, Next.js frontend, and Ollama reasoning daemon) is orchestrated via `docker-compose.yml`:

```bash
# Clone the repository
git clone https://github.com/Monkey0-9/CarbonQ.git
cd CarbonQ

# Launch all services
docker compose up -d

# Verify container health
docker compose ps
```

### Services & Port Allocation
| Service | Container Name | Port | Health Check |
| :--- | :--- | :--- | :--- |
| **PostgreSQL 16** | `carbonq_postgres` | `5432:5432` | `pg_isready -U carbonq_admin` |
| **FastAPI Backend** | `carbonq_backend` | `8000:8000` | `GET /health` |
| **Frontend UI** | `carbonq_frontend` | `3000:3000` | `GET /` |
| **Ollama Daemon** | `carbonq_ollama` | `11434:11434` | `GET /api/tags` |

---

## 2. Environment Configuration

Create a `.env` file at the repository root or configure your container orchestrator (Kubernetes, AWS ECS, GCP Cloud Run) with the following environment variables:

```bash
# Database Connection (PostgreSQL with psycopg3 driver)
DATABASE_URL=postgresql+psycopg://carbonq_admin:carbonq_secure_password@postgres:5432/carbonq_db

# Local Ollama AI Daemon
OLLAMA_BASE_URL=http://ollama:11434
OLLAMA_MODEL=qwen2.5:7b

# Offline / Mock Mode (set to "true" to skip Ollama network calls in CI/CD)
MOCK_OLLAMA=false

# Port & Host Binding
PORT=8000
HOST=0.0.0.0
```

---

## 3. Bare-Metal & Local Virtualenv Deployment

### Prerequisites
* Python 3.11+
* PostgreSQL 16 (or local SQLite WAL fallback)
* Optional: Local Ollama daemon (`ollama serve`)

### Installation Steps
```bash
# 1. Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Initialize database tables and seed verified factor catalog
python -c "from carbonq.db.session import init_db; init_db()"

# 4. (Optional) Pull Ollama auditor model
ollama pull qwen2.5:7b

# 5. Start the authoritative API server
uvicorn carbonq.api.main:app --host 0.0.0.0 --port 8000 --workers 4
```

---

## 4. Database Migrations & Persistence

* **Schema Definition**: `carbonq/db/schema.sql` contains the canonical DDL for PostgreSQL 16.
* **Automatic Initialization**: On application startup, `carbonq.api.main:lifespan` invokes `init_db()`, executing table creation and validating factor registry integrity.
* **SQLite Fallback**: If `DATABASE_URL` is omitted or PostgreSQL is unreachable, the runtime seamlessly falls back to local SQLite with WAL (Write-Ahead Logging) mode enabled at `data/carbonq.db`.

---

## 5. Security & SRE Best Practices

1. **Non-Root Execution**: Docker containers run as unprivileged users.
2. **Read-Only Factor Catalogs**: Factors in `data/factors/` are loaded read-only and checksummed via SHA-256 upon application launch.
3. **Circuit Breakers**: External calls to Ollama have strict 3.5s timeouts; any failure immediately engages the deterministic fallback generator to avoid hung client connections.
4. **Health Checking**: Route `GET /health` tests both database query capability and factor registry integrity before returning HTTP 200.
