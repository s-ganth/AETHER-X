
# AETHER-X

[![CI](https://github.com/s-ganth/AETHER-X/actions/workflows/ci.yml/badge.svg)](https://github.com/s-ganth/AETHER-X/actions/workflows/ci.yml)

Autonomous Enterprise Intelligence Platform.

## Project Overview

AETHER-X is a cloud intelligence platform designed to
monitor cloud resources, identify operational issues,
and support AI-assisted investigation.

## Current Features

- FastAPI REST backend with resource CRUD, filtering and SQLite/SQLAlchemy persistence
- Amazon Cognito sign-in with JWT access-token validation
- React + Vite dashboard
- AWS EC2 multi-region discovery, instance details and status checks
- CloudWatch metrics: CPU, network and status checks
- Cost intelligence (AWS Cost Explorer): daily trend chart, service-wise and
  region-wise cost, 6-hour caching, cost spike detection
- Automated tests with Pytest; AWS calls are mocked
## Technology Stack

- Backend: Python, FastAPI, SQLAlchemy, SQLite, Pydantic, Boto3
- Frontend: React, JavaScript, Vite, HTML, CSS, SVG
- AWS: Cognito, EC2, CloudWatch, Cost Explorer, IAM
- Security: JWT validation, OAuth 2.0 (Cognito)
- Testing and tools: Pytest, ESLint, Git, GitHub, PowerShell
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

Day 26 complete: authentication, EC2 and CloudWatch monitoring, and cost
intelligence are working locally.

Not implemented yet: deployment, CI/CD, multi-tenancy, role-based
authorization, audit logs, AI agents.

## Frontend and AWS Setup

Start the frontend (second terminal):

```powershell
cd frontend
npm install
npm run dev
```

- Set `VITE_API_BASE_URL` in the frontend `.env` to the backend URL.
- Configure AWS credentials with the AWS CLI. Read-only permissions for EC2,
  CloudWatch and Cost Explorer are enough.
- Backend settings come from environment variables (see
  `backend/app/config.py`). Never commit `.env`.
- Cost Explorer requests are billed (about USD 0.01 each), so results are
  cached for 6 hours.

## AI-assisted cost investigation

Flow: a cost spike is detected, then **Investigate** shows the evidence
(which service and region explain it), then **Explain with AI** asks Claude
to summarize the evidence.

- `GET /api/v1/costs/investigate?date=YYYY-MM-DD` returns the evidence (read only).
- `GET /api/v1/costs/explain?date=YYYY-MM-DD` returns an AI explanation.

Safety rules:

- The AI only writes text. It has no tools and its code does not import AWS libraries.
- Recommendations only. A person reviews and decides. Nothing is changed in AWS.
- Without `ANTHROPIC_API_KEY` in `.env` the endpoint returns 503 and the rest of the app works.
- Cost data for the selected day (service names, regions, amounts) is sent to the Anthropic API.

Status: the AI logic and safety rules are covered by mocked tests. Live calls
need Anthropic API credits.
## CI/CD and Docker

GitHub Actions (`.github/workflows/ci.yml`) runs on every push and pull request:

- **backend:** installs dependencies and runs the Pytest suite (AWS calls are mocked)
- **frontend:** `npm ci`, lint and build
- **docker:** builds the backend image, starts the container and checks `/health`

Run the backend with Docker:

```powershell
docker build -t aether-x-backend .
docker run -p 8000:8000 --env-file .env aether-x-backend
```

The image does not contain `.env`; pass settings at run time. SQLite data
inside the container is lost when it stops. The Docker image is currently
verified in CI only.

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
## Future Roadmap

- CI/CD with GitHub Actions, Docker and deployment
- Security review and least-privilege IAM
- AI-assisted incident and cost investigation with human approval
- Multi-tenancy, role-based authorization and audit logs
- Enterprise architecture documentation (TOGAF-aligned)
- PostgreSQL migration