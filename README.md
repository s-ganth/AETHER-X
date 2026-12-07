
# AETHER-X

Autonomous Enterprise Intelligence Platform.

## Project Overview

AETHER-X is a cloud intelligence platform designed to
monitor cloud resources, identify operational issues,
and support AI-assisted investigation.

## Current Features

- FastAPI REST backend
- Cloud resource CRUD operations
- Resource filtering by CPU and status
- Pydantic request validation
- SQLite database persistence
- SQLAlchemy ORM integration
- Automated API tests using Pytest

## Technology Stack

- Python
- FastAPI
- SQLAlchemy
- SQLite
- Pydantic
- Pytest

## Run Locally

Activate virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r backend\requirements.txt
```

Start backend:

```powershell
python -m uvicorn app.main:app --app-dir backend --reload
```

## API Documentation

http://127.0.0.1:8000/docs

## Run Tests

```powershell
$env:PYTHONPATH = "backend"
python -m pytest -v
```

## Current Development Status

Backend CRUD and SQLite persistence implemented.
Automated testing in progress.

## Future Roadmap

- PostgreSQL migration
- User authentication
- Multi-tenant architecture
- AWS CloudWatch integration
- AI incident investigation agents
- Frontend dashboard
