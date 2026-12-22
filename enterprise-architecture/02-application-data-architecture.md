# Application and Data Architecture (Day 35)

Style: TOGAF ADM Phase C (Information Systems Architecture), current state.

## 1. Application components

```mermaid
flowchart TB
    subgraph Frontend[React + Vite dashboard]
        APP[App.jsx]
        COST[CostCard, CostTrendChart, RegionCosts]
        AUTH[Amplify sign-in]
    end
    subgraph Backend[FastAPI backend]
        API[API routers: resources, auth, costs, cost regions]
        SEC[security.py: Cognito JWT check]
        SVC[Services: aws, cost, region cost, anomaly]
        DB[(SQLite via SQLAlchemy)]
        CACHE[(In-memory cost cache)]
    end
    COG[Amazon Cognito]
    AWS[AWS APIs: EC2, CloudWatch, Cost Explorer]

    AUTH --> COG
    APP --> API
    COST --> API
    API --> SEC
    SEC --> COG
    API --> SVC
    SVC --> AWS
    SVC --> CACHE
    API --> DB
```

| Component | Responsibility |
|---|---|
| React dashboard | Sign-in, resource and metric views, cost views |
| API routers | HTTP endpoints, input validation, safe error responses |
| security.py | Validates the Cognito access token (signature, client, expiry) |
| aws_service | Read-only EC2 and CloudWatch calls |
| cost_service, region_cost_service | Cost Explorer calls with 6-hour cache |
| anomaly_service | Rule-based cost spike detection |
| SQLAlchemy models | Resource records stored in SQLite |

## 2. Data entities

| Data | Where it lives | Owner of truth | Notes |
|---|---|---|---|
| User identity | Amazon Cognito | Cognito | The backend never stores passwords |
| Resource records | SQLite | AETHER-X | Created through the resource API (see backend/app/models.py) |
| EC2 and CloudWatch data | AWS | AWS | Read live, not stored |
| Cost data | AWS Cost Explorer | AWS | Cached in memory for 6 hours |
| Cost anomalies | Calculated per request | AETHER-X | Not stored |

## 3. Data flow: cost view

1. The browser gets a Cognito access token.
2. It calls the cost endpoint with the token.
3. The backend validates the token.
4. The cost service returns cached data, or calls Cost Explorer (billed per request).
5. The anomaly service adds spike flags.
6. The dashboard shows totals, chart, service and region tables.

## 4. Data classification

| Data | Sensitivity | Handling |
|---|---|---|
| Access tokens | High | Sent in the Authorization header, never logged or stored |
| AWS credentials | High | Environment or role only, never in Git |
| Cost and resource data | Medium | Shown only to signed-in users |
| Resource ids and metrics | Low to medium | Shown only to signed-in users |

## 5. Gaps (current state)

- SQLite file database: single instance only, no managed backups.
- Cost cache is per process and resets on restart.
- No audit log of who viewed or changed what.
- No per-user or per-tenant data separation.
- No API rate limiting.
