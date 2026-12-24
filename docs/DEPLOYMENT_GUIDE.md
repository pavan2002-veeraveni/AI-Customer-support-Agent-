# Deployment Guide — Local, Staging & Production

## Environments Overview

| Setting | Development | Staging | Production |
| --- | --- | --- | --- |
| `ENVIRONMENT` | `development` | `staging` | `production` |
| Compose Override | `docker-compose.yml` | `+ docker-compose.staging.yml` | `+ docker-compose.prod.yml` |
| Env Template | `.env.example` | `.env.staging.example` | `.env.production.example` |
| Frontend Port | `5173` (Vite dev) | `3001` (Nginx SPA) | `${PUBLIC_HTTP_PORT:-80}` (Nginx SPA) |
| Backend Port | `8000` / `8001` | `8001` (host-exposed for QA) | Internal network only (via Nginx proxy) |
| PostgreSQL Port | SQLite or Compose internal | Internal only | Internal only |
| Swagger `/docs` | Enabled | Enabled (QA testing) | **Disabled** |
| Weak `JWT_SECRET_KEY` | Allowed (dev only) | **Fails fast on startup** | **Fails fast on startup** |
| Wildcard CORS (`*`) | Dev default | Explicit origins | **Blocked on startup** |
| Uvicorn Workers | 1 (`--reload`) | 1 | 2 (`--proxy-headers`) |
| Log Rotation | Local default | `10m` x 3 | `20m` x 5 |

---

## 1. Local Development

### Backend
```powershell
python -m pip install -r requirements.txt
python database/migrations/migrate.py
python database/seed/seed_data.py
python -m uvicorn app.main:app --reload --port 8000 --app-dir backend
```

### Frontend
```powershell
cd frontend
npm ci
npm run dev
```

---

## 2. Frontend Staging & Production Builds

```powershell
cd frontend

# Staging bundle (source maps off, vendor chunk splitting)
npm run build:staging

# Production bundle (source maps off, vendor chunk splitting)
npm run build:prod
```

---

## 3. Staging Deployment (Docker Compose)

```powershell
Copy-Item .env.staging.example .env.staging
# Generate a strong secret:
python -c "import secrets; print(secrets.token_urlsafe(48))"
# Paste into JWT_SECRET_KEY and set POSTGRES_PASSWORD inside .env.staging

docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging up --build -d
docker compose -f docker-compose.yml -f docker-compose.staging.yml ps
```

- Staging UI: `http://localhost:3001`
- Staging Swagger Docs (QA): `http://localhost:8001/docs`
- Staging Health: `http://localhost:3001/health` (returns `"environment": "staging"`)

---

## 4. Production Deployment (Docker Compose)

```powershell
Copy-Item .env.production.example .env.production
# Populate ALL required values from your secrets manager:
#   POSTGRES_USER, POSTGRES_PASSWORD, JWT_SECRET_KEY (64+ chars),
#   CORS_ORIGINS (explicit https:// domain), AI_MODE=live, OPENAI_API_KEY
#
# Note: docker-compose.prod.yml refuses to start if required secrets are missing.

docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production up --build -d
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
```

- Notice production does **not** run demo `seed_data.py` automatically (migrations only via `migrate.py`) so production never contains synthetic demo accounts.
- Terminate TLS (HTTPS 1.2+) at your cloud load balancer / reverse proxy in front of port `80`.

### Rollback
```bash
# Roll back to previous image tag or git commit
git checkout <previous-stable-tag>
docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production up --build -d
```

---

## 5. CI/CD Pipeline

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs automatically on pushes and PRs to `main` and `staging`:
1. Backend migrations, seed, 50-case evaluation (`0` harmful actions), secret/PII/Docker verification, and all pytest tests.
2. Frontend `npm ci`, Vitest, `npm run build:staging`, and `npm run build:prod`.
3. `docker compose config --quiet` validation across base, staging, and production Compose files.
