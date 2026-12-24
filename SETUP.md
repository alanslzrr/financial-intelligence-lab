# Setup

## Requirements

- Docker with Compose
- Node.js 20 or later
- Python 3.11, only to run the backend outside Docker

## 1. Environment variables

From the root of the repository:

```bash
cp config/.env.example config/.env
cp frontend/.env.example frontend/.env.local
openssl rand -hex 32
```

Copy the output of the last command to `SECRET_KEY` in `config/.env`. Docker Compose does not start without that file. The API keys are optional; [config/README.md](config/README.md) describes what each one enables.

## 2. Backend

### Option A: complete stack in Docker

```bash
docker compose up -d --build
curl http://localhost:8000/health
```

This starts PostgreSQL, Redis, the API, three Celery workers and Flower. The API container applies the database migrations before it starts.

| Service | Address |
|---|---|
| API | http://localhost:8000 |
| API reference | http://localhost:8000/docs |
| Flower | http://localhost:5555 |
| PostgreSQL | localhost:5432 |
| Redis | localhost:6379 |

### Option B: API on the host

Only the database and Redis run in Docker. The migrations are applied by hand:

```bash
docker compose up -d db redis
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --reload
```

The API does not enqueue tasks, so the Celery worker is optional. To start one:

```bash
celery -A app.core.celery_app:celery_app worker -Q default,ml,ingestion -l info
```

On macOS add `--pool solo`; tasks fail with the default process pool.

## 3. Interface

```bash
cd frontend
npm ci
npm run dev
```

The interface opens at http://localhost:3000. The first step is to register a user; no confirmation email is sent.

## Stopping the services

```bash
docker compose down       # add -v to delete the database as well
```
