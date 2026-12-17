# AETHER-X Architecture (current state)

```mermaid
flowchart LR
    U[User] --> F[React + Vite dashboard]
    F -->|Sign in| C[Amazon Cognito]
    F -->|Access token| B[FastAPI backend]
    B -->|Token validation| C
    B --> D[(SQLite)]
    B --> E[Amazon EC2]
    B --> W[Amazon CloudWatch]
    B --> X[AWS Cost Explorer]
```

## Cost intelligence flow

1. The dashboard calls GET /api/v1/costs/summary (login required).
2. The backend returns cached data if it is less than 6 hours old.
3. Otherwise it calls Cost Explorer, grouped by service, day by day.
4. It flags cost spikes and returns totals, trend data and anomalies.

## Decisions

### ADR-1: Cache Cost Explorer results
- Reason: each API request is billed.
- Trade-off: data can be up to 6 hours old. The cache is lost on restart
  and is not shared between server processes.

### ADR-2: Rule-based anomaly detection
- Rule: more than 3x the average of up to 7 previous days,
  and at least USD 0.01 above it.
- Reason: simple to explain and test.
- Trade-off: it misses slow increases and weekly patterns.

## Not implemented yet

Multi-tenancy, role-based authorization, audit logs, AI recommendations
and remediation.
