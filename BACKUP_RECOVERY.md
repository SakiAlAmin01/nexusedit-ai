# Backup, Disaster Recovery & Maintenance

## What exists today vs. what's aspirational

The scripts below are real and runnable against the current stack
(PostgreSQL + MinIO/S3). The RTO/RPO targets are recommendations for
production, not measured guarantees — this repository has no production
deployment yet to measure against (see `docs/ARCHITECTURE.md`'s Deployment
Architecture status note). Treat the targets as a design input for Phase 9,
not a current SLA.

## Recovery objectives (recommended)

| Data category | RPO (max acceptable data loss) | RTO (max acceptable downtime) | Rationale |
|---|---|---|---|
| PostgreSQL (users, jobs, billing records) | 5 minutes | 30 minutes | Financial/account data — WAL archiving enables near-continuous recovery points |
| Object storage (uploaded/processed images) | 15 minutes | 1 hour | High volume, lower per-object criticality than transactional data |
| Redis (cache, ephemeral queue state) | N/A — treated as disposable | Minutes (just restart) | Nothing in Redis is the source of truth; queue jobs should be re-derivable or accept loss of in-flight jobs during an incident |
| Application configuration / secrets | 0 (version-controlled or in a secrets manager) | Minutes | Config-as-code; no "backup" needed beyond normal version control and secrets manager redundancy |

## Database backups

**Automated daily full backup + continuous WAL archiving** (recommended
production setup — most managed Postgres providers like RDS/Cloud SQL
provide this out of the box; the manual version below is for
self-hosted or local disaster-recovery drills):

```bash
#!/usr/bin/env bash
# scripts/backup-database.sh
set -euo pipefail

TIMESTAMP=$(date -u +%Y%m%dT%H%M%SZ)
BACKUP_FILE="nexusedit-db-${TIMESTAMP}.sql.gz"

pg_dump "${DATABASE_URL}" | gzip > "/tmp/${BACKUP_FILE}"

aws s3 cp "/tmp/${BACKUP_FILE}" "s3://${BACKUP_BUCKET}/postgres/${BACKUP_FILE}"
rm "/tmp/${BACKUP_FILE}"

echo "Backup complete: s3://${BACKUP_BUCKET}/postgres/${BACKUP_FILE}"
```

Schedule via cron, a Kubernetes CronJob, or your managed database
provider's native backup feature (preferred where available — it handles
WAL archiving for point-in-time recovery, which a nightly `pg_dump` alone
does not).

**Backup verification** (a backup you haven't test-restored is a hope, not
a backup):

```bash
#!/usr/bin/env bash
# scripts/verify-backup.sh — restores the latest backup into a throwaway
# database and runs a sanity query, on a schedule (e.g., weekly).
set -euo pipefail

LATEST=$(aws s3 ls "s3://${BACKUP_BUCKET}/postgres/" | sort | tail -n 1 | awk '{print $4}')
aws s3 cp "s3://${BACKUP_BUCKET}/postgres/${LATEST}" "/tmp/${LATEST}"

createdb nexusedit_verify
gunzip -c "/tmp/${LATEST}" | psql nexusedit_verify
COUNT=$(psql nexusedit_verify -tAc "SELECT count(*) FROM users;")
echo "Restored backup contains ${COUNT} user rows."
dropdb nexusedit_verify
rm "/tmp/${LATEST}"
```

## Object storage backups

S3/MinIO versioning + cross-region replication is preferred over a separate
backup job:

```bash
# Enable versioning (protects against accidental overwrite/delete)
aws s3api put-bucket-versioning \
  --bucket nexusedit-images \
  --versioning-configuration Status=Enabled

# Lifecycle policy: move noncurrent versions to cold storage after 30 days,
# expire after 365 (tune to your actual compliance/retention requirements)
aws s3api put-bucket-lifecycle-configuration \
  --bucket nexusedit-images \
  --lifecycle-configuration file://s3-lifecycle-policy.json
```

## Configuration & secrets backup

Environment configuration is version-controlled as `.env.example` (with
real values injected per-environment via a secrets manager — AWS Secrets
Manager, GCP Secret Manager, or HashiCorp Vault, not committed to git).
"Backing up" secrets means ensuring the secrets manager itself has
cross-region redundancy, which is a platform-level configuration outside
this repository.

## Recovery procedures

1. **Database restore**: provision a fresh Postgres instance → restore from
   the latest verified backup (`gunzip -c backup.sql.gz | psql $NEW_DATABASE_URL`)
   → apply any WAL logs since the backup if using continuous archiving →
   update `DATABASE_URL` for the API and worker services → run
   `alembic upgrade head` to confirm schema matches the current migration
   head → restart services.
2. **Object storage restore**: if versioning is enabled, restore the
   specific object version via `aws s3api get-object --version-id ...`; if
   restoring an entire bucket from cross-region replication, fail over DNS/
   config to the replica bucket.
3. **Full region failure**: stand up infrastructure in the secondary
   region (Terraform/IaC — Phase 9), restore database from the most recent
   cross-region backup, point object storage at the replicated bucket,
   update DNS. This is untested in this repository today; a documented,
   *rehearsed* runbook is a Phase 9 deliverable, not just a written
   procedure — an unrehearsed DR plan reliably fails at the one moment it matters.

## Rollback procedures (application, not data)

- **Bad deploy**: redeploy the previous container image tag (CI publishes
  immutable tags per commit — see `.github/workflows/backend-ci.yml`'s
  `docker-build` job). Kubernetes rollout undo or equivalent, once Phase 9
  adds Kubernetes manifests.
- **Bad migration**: every Alembic migration must have a working
  `downgrade()` — enforced in CI by the `migration-round-trip` job
  (`.github/workflows/backend-ci.yml`), which runs `upgrade head` →
  `downgrade base` → `upgrade head` on every PR touching `migrations/`. Run
  `alembic downgrade -1` locally to revert the most recent migration.

## Maintenance procedures

- **Updating dependencies**: `pip list --outdated` / `pnpm outdated`
  reviewed monthly; security patches applied immediately via the
  `security.yml` workflow's weekly audit surfacing them. Bump one
  significant dependency at a time in its own PR so a regression is easy to
  bisect.
- **Database migrations**: always additive-then-cleanup for zero-downtime
  deploys — add a new nullable column in one migration/deploy, backfill,
  make it non-nullable in a later migration once all writers are updated,
  rather than one migration that locks the table with a blocking `ALTER`.
- **API versioning**: the `/api/v1` prefix (see `src/config/settings.py`)
  is the seam for introducing `/api/v2` if a breaking change is ever
  unavoidable; additive changes (new optional fields, new endpoints) don't
  need a version bump.
- **Feature deprecation**: mark deprecated endpoints in their OpenAPI
  `description` and log a warning server-side when hit, with a stated
  removal date, before actually removing them.
- **Semantic Versioning**: this project's own releases follow SemVer
  (`MAJOR.MINOR.PATCH`) — see `CHANGELOG.md`. Breaking API changes bump
  MAJOR; new backward-compatible features bump MINOR; fixes bump PATCH.
