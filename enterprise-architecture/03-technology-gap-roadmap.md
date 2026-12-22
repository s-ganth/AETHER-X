# Technology Architecture, Gap Analysis and Roadmap (Day 36)

Style: TOGAF ADM Phase D (Technology), Phases E and F (Opportunities,
Migration Planning). Current state is what exists today. Target state is
a plan, not implemented.

## 1. Current-state technology

| Layer | Today |
|---|---|
| Frontend | React, Vite, runs locally |
| Backend | FastAPI, runs locally with Uvicorn |
| Data | SQLite file, in-memory cost cache |
| Identity | Amazon Cognito |
| AWS access | IAM user with a custom least-privilege policy |
| Source and CI | Git, GitHub, GitHub Actions (tests, lint, build, Docker smoke test) |
| Packaging | Dockerfile for the backend, verified in CI only |
| Hosting | None. Nothing is deployed |

## 2. Target-state technology (plan)

| Layer | Target | Reason |
|---|---|---|
| Frontend hosting | S3 and CloudFront | Static hosting with HTTPS |
| Backend hosting | One EC2 instance first, later a container service | Simple first, less server work later |
| Data | Managed PostgreSQL (for example RDS) | Backups, more than one instance |
| AWS credentials | IAM role on the server | No long-lived access keys |
| Secrets | Environment variables, later Secrets Manager | Nothing secret in Git |
| Logging | Application logs to CloudWatch Logs | Troubleshooting and audit |
| Cost control | AWS Budget alert before first deployment | Avoid surprise charges |
| Authorization | Roles in Cognito groups, checked by the API | Different access per role |

## 3. Gap analysis

| Gap | Current | Target | Priority |
|---|---|---|---|
| Deployment | Local only | Running on AWS | High |
| Long-lived keys | IAM user keys | IAM role | High |
| CORS and callbacks | localhost only | Deployed URLs | High |
| Database | SQLite | Managed PostgreSQL | Medium |
| Authorization | Sign-in only | Role-based | Medium |
| Audit log | None | Who did what, when | Medium |
| Rate limiting | None | Per-user limits | Medium |
| AI investigation | None | Evidence-based agent, human approval | Medium |
| Multi-tenancy | None | Tenant separation | Low |
| Local Docker | Not installed | Docker Desktop with WSL | Low |

## 4. Transition roadmap

| Phase | Outcome | Main work |
|---|---|---|
| 1 (done) | Working local product with CI | Cost intelligence, tests, security review, Docker, CI |
| 2 | AI-assisted investigation | Agent that explains cost spikes with evidence and only recommends |
| 3 | First deployment | Budget alert, IAM role, deploy backend and frontend, update CORS and Cognito |
| 4 | Production hardening | PostgreSQL, role-based access, audit log, rate limiting |
| 5 | SaaS readiness | Multi-tenancy, tenant isolation, billing |

## 5. Architecture decisions (summary)

- ADR-1: Cache Cost Explorer results (see docs/ARCHITECTURE.md).
- ADR-2: Rule-based anomaly detection first (see docs/ARCHITECTURE.md).
- ADR-3: Read-only AWS access with a custom least-privilege policy.
- ADR-4: Verify the Docker image in CI because Docker Desktop is not installed
  on the development laptop.
- ADR-5: AI agents recommend only. A human approves every change.

## 6. Risks

| Risk | Mitigation |
|---|---|
| Unexpected AWS charges | Budget alert, cached Cost Explorer calls, delete unused resources |
| Leaked credentials | Role-based access, secret scanning, no secrets in Git |
| AI gives a wrong recommendation | Show evidence, human approval, read-only default |
