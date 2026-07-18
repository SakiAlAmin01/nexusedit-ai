# Monitoring & Observability

Optional local observability stack: Prometheus (metrics), Loki + Promtail
(log aggregation), Grafana (dashboards). Not required to run the app — only
to inspect it under load or while debugging.

## Usage

```bash
docker compose -f ../docker-compose.yml -f docker-compose.monitoring.yml up --build
```

- Grafana: http://localhost:3001 (anonymous viewer access enabled locally; admin/admin for provisioning changes)
- Prometheus: http://localhost:9090
- Loki: http://localhost:3100 (query via Grafana's Explore view, not directly)

The **API Performance** dashboard is pre-provisioned in Grafana on first
boot (`grafana/dashboards/api-performance.json`), showing request rate, p95
latency, error rate, and in-flight requests — sourced from the
`/metrics` endpoint the Core API exposes via `prometheus-fastapi-instrumentator`.

## What's instrumented today (Phase 2)

- **API Performance**: request count, latency histograms, in-progress
  requests, all labeled by route and status code.
- **Structured logs**: every log line is JSON with `timestamp`, `level`,
  `logger`, and `correlation_id`, shipped to Loki by Promtail and
  filterable in Grafana's Explore view by any of those fields.
- **Health checks**: `/api/v1/health/live` and `/api/v1/health/ready`
  (database + Redis connectivity).

## What's deferred to later phases

Dashboards and metrics for subsystems that don't exist yet are not
included — an "AI Inference Performance" dashboard with no inference code
behind it would just be an empty panel. These are added alongside their
corresponding feature phase:

| Dashboard / metric | Lands in |
|---|---|
| AI inference latency, GPU/VRAM utilization, batch throughput | Phase 7 (AI/ML Pipeline) |
| Queue depth / worker backlog | Phase 4 (Batch Processing) & Phase 7 |
| Database connection pool saturation, slow query log | Phase 3 (as query volume becomes meaningful) |
| Object storage availability | Phase 3 (Image Editing core) |

## Recommended alert thresholds

These are starting points, not final SLOs — tune them against real traffic
once the platform has production load to baseline against.

| Alert | Condition | Severity | Suggested action |
|---|---|---|---|
| High API latency | p95 latency > 1s for 5 min | Warning | Page on-call if sustained > 15 min |
| High API latency (severe) | p95 latency > 3s for 5 min | Critical | Immediate page |
| Elevated error rate | 5xx rate > 1% for 5 min | Warning | Investigate recent deploys first |
| Elevated error rate (severe) | 5xx rate > 5% for 5 min | Critical | Immediate page; consider rollback |
| Database unreachable | `/health/ready` database check failing | Critical | Immediate page |
| Redis unreachable | `/health/ready` redis check failing | Critical | Immediate page |
| High CPU | Container CPU > 85% for 10 min | Warning | Evaluate scale-out |
| High memory | Container memory > 90% for 10 min | Warning | Evaluate for leak vs. scale-out |
| Disk space | Volume usage > 85% | Warning | Escalate to Critical at > 95% |
| GPU exhaustion *(Phase 7)* | GPU memory > 90% sustained | Critical | Throttle intake / scale worker pool |
| Queue backlog *(Phase 4/7)* | Queue depth growing for > 10 min with no processing | Critical | Check worker health, scale workers |
| Repeated auth failures | > 20 failed logins/min from one IP | Warning | Feed into Trust & Safety (Phase 8) rate limiting |

Escalation policy (on-call rotation, paging tool integration) is an
organizational decision outside this repository's scope — wire these
conditions into whatever paging system (PagerDuty, Opsgenie, etc.) the team
adopts via Prometheus Alertmanager, added when there's a real on-call
rotation to route to.
