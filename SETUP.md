# Setup

Minimal steps to run the project from a fresh clone.

## Prerequisites

- Docker + Docker Compose
- Node.js 20+ (for the frontend)

## 1. Environment variables


Open `config/.env` and set `SECRET_KEY` (required — generate one with `openssl rand -hex 32`). Fill in the API keys you have; see [`config/README.md`](config/README.md) for where to sign up and get the apis

## 2. Start the backend stack

```bash
docker compose up -d --build
```

This starts PostgreSQL, Redis, the FastAPI backend, three Celery workers, and Flower (celery monitor). The backend container runs `alembic upgrade head` automatically before the API comes up — **no manual migration needed**.

Verify it's up:

```bash
curl http://localhost:8000/health
```

Exposed services:

| service | url |
|---|---|
| backend (FastAPI) | http://localhost:8000 |
| swagger docs | http://localhost:8000/docs |
| flower (celery) | http://localhost:5555 |
| postgres | localhost:5432 |
| redis | localhost:6379 |

## 3. Start the frontend (new terminal)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.


## Running the backend without docker (optional)

If you'd rather run uvicorn directly:

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head          # here you DO need to run migrations manually
uvicorn main:app --reload
```

You still need PostgreSQL and Redis running somewhere — easiest is `docker compose up -d db redis` and skip the rest of the compose stack.
