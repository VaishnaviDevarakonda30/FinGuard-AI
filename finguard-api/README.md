# FinGuard AI — Backend API

FastAPI backend for the FinGuard AI financial security platform.

## Quick Start

```bash
# 1. Install dependencies
pip install -e ".[dev]"

# 2. Generate JWT key pair
python scripts/generate_keys.py

# 3. Train the stub ML model (for local dev)
python scripts/train_stub_model.py

# 4. Copy and configure environment
cp .env.example .env

# 5. Start services (PostgreSQL + Redis)
docker-compose up db redis -d

# 6. Run migrations
alembic upgrade head

# 7. Start the API
uvicorn app.main:app --reload
```

Or run everything with Docker Compose:

```bash
python scripts/generate_keys.py
docker-compose up
```

## API Docs

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Running Tests

```bash
pytest --cov=app --cov-report=term-missing
```

## Project Structure

```
app/
├── api/v1/          # Route handlers (thin — delegate to services)
│   ├── auth.py
│   ├── accounts.py
│   ├── transactions.py
│   ├── alerts.py
│   └── fraud.py
├── core/            # Cross-cutting concerns
│   ├── dependencies.py   # FastAPI Depends (auth, RBAC)
│   ├── exceptions.py     # Domain exception hierarchy
│   ├── jwt.py            # RS256 token issue/decode
│   ├── mfa.py            # TOTP + QR code
│   ├── security.py       # bcrypt + AES-256-GCM
│   ├── logging.py        # structlog config
│   ├── pagination.py     # Reusable Page[T]
│   └── rate_limit.py     # Redis sliding window
├── db/
│   └── base.py      # Async engine, session, Base
├── ml/
│   ├── features.py       # 29-feature engineering + velocity
│   ├── model_registry.py # Singleton model loader (hot-reload)
│   └── rules.py          # 7 deterministic fraud rules
├── models/          # SQLAlchemy ORM models
├── schemas/         # Pydantic request/response schemas
├── services/        # Business logic
│   ├── auth_service.py
│   ├── account_service.py
│   ├── transaction_service.py
│   ├── alert_service.py
│   └── fraud_service.py
└── main.py          # App factory, middleware, exception handlers
```

## Key Design Decisions

- **RS256 JWT** — asymmetric signing; public key can be distributed to other services
- **Refresh token rotation** — opaque random token stored as SHA-256 hash; reuse detected
- **AES-256-GCM** — account numbers encrypted at application layer before storage
- **ML + Rules** — deterministic rules provide a minimum score floor; ML model provides the probabilistic score; `max()` wins
- **Stub model** — runs without a trained artifact so the full API works on day 1
- **Ownership scoping** — all queries filter by `account.user_id == current_user.id` unless the caller is analyst/admin
