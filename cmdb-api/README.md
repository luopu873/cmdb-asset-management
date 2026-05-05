# cmdb-api

CMDB Asset Management System - REST API (FastAPI)

## Quick Start

```bash
# 1. Install dependencies
pip install -e ".[dev]"

# 2. Copy environment template
cp .env.example .env

# 3. Start infrastructure (PostgreSQL + Neo4j + Redis)
docker-compose up -d postgres neo4j redis

# 4. Run database migrations
alembic upgrade head

# 5. Start dev server
uvicorn main:app --reload
```

## API Documentation

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Testing

```bash
pytest tests/ --cov=cmdb_api --cov-report=term-missing
```

## Project Structure

```
cmdb-api/
├── alembic/           # Database migrations
├── core/              # Config, DB, exceptions, audit
├── models/            # SQLAlchemy ORM models
├── routers/           # FastAPI route modules
├── schemas/           # Pydantic request/response models
├── services/          # Business logic
├── tasks/             # Celery background tasks
├── discovery/         # Auto-discovery engine
├── auth/              # JWT & RBAC
└── tests/             # pytest suite
```
