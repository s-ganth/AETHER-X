# Business Architecture (Day 34)

Approach: documentation written in the style of TOGAF ADM Phase A (Vision)
and Phase B (Business Architecture). It describes AETHER-X as it is today
and where it is planned to go.

## 1. Architecture vision

AETHER-X gives a small team one dashboard to see their AWS resources,
health and spending, and later to investigate problems with AI help while
a human approves every change.

## 2. Business problem and drivers

- Cloud resources are spread over many regions and are hard to see in one place.
- Unexpected cloud cost is noticed late (for example small charges from
  services nobody uses).
- Checking health, cost and security means switching between several consoles.
- Cloud operations need an audit trail and human control.

## 3. Intended stakeholders

These are the target users the design is aimed at (not measured users).

| Stakeholder | Interest |
|---|---|
| Cloud or DevOps engineer | Resource health, metrics, incidents |
| FinOps or team lead | Cost trends, anomalies, budget control |
| Security reviewer | Access control, least privilege, audit |
| Platform owner | Reliability, running cost, roadmap |

## 4. Business capability map

Status: Implemented, Partial or Planned.

| Capability | Status | Evidence in this project |
|---|---|---|
| Resource discovery | Implemented | EC2 multi-region discovery and instance details |
| Health monitoring | Implemented | EC2 status checks, CloudWatch CPU and network metrics |
| Cost visibility | Implemented | Cost Explorer: daily trend, service and region cost |
| Cost anomaly detection | Partial | Rule-based spike detection only |
| Access management | Partial | Cognito sign-in and token validation, no roles yet |
| Security governance | Partial | Least-privilege IAM, security notes, no audit log |
| Delivery quality | Implemented | Pytest suite and GitHub Actions CI |
| Incident investigation | Planned | AI agent that gathers evidence and recommends |
| Controlled remediation | Planned | Human approval before any change |
| Multi-tenancy and billing | Planned | Not started |

## 5. Value stream: from signal to decision

1. Collect resource, metric and cost data from AWS (read only).
2. Present it in one dashboard.
3. Flag unusual cost.
4. Investigate the cause (planned: AI agent with evidence).
5. A human decides on the action (planned: approval workflow).

## 6. Business principles

1. Read-only by default. AETHER-X never changes AWS resources on its own.
2. Evidence first. Recommendations must point to data.
3. Least privilege for every credential.
4. Control cost. Cached cost data, because Cost Explorer requests are billed.
5. Human approval for any production change.

## 7. Scope boundary

In scope: AWS only, single account, single team.
Out of scope for now: multi-cloud, automatic remediation, tenant billing.
