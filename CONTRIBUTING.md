# Contributing to mlvc

Thank you for your interest in contributing. This document covers everything you need to get from zero to a working dev environment and your first pull request.

---

## Table of Contents

1. [Dev environment setup](#dev-environment-setup)
2. [Running tests](#running-tests)
3. [Project structure and rules](#project-structure-and-rules)
4. [Making a change](#making-a-change)
5. [Submitting a pull request](#submitting-a-pull-request)
6. [Reporting bugs](#reporting-bugs)

---

## Dev environment setup

**Requirements:** Python 3.10+, Docker, Node 18+

```bash
# 1. Clone and create a virtual environment
git clone <repo-url>
cd mlvc
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. Install with all dev dependencies
pip install -e ".[dev]"

# 3. Copy env file
cp .env.example .env
# Edit .env if you need non-default passwords

# 4. Start infrastructure (PostgreSQL + Redis + MinIO)
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis minio

# 5. Run database migrations
alembic upgrade head

# 6. Verify the CLI works
mlvc --version
```

For the full stack (Kafka + Neo4j + dashboard):
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
```

---

## Running tests

### Unit tests — no infrastructure needed

```bash
pytest tests/unit/ -v
```

These run entirely in-process. S3 is mocked with `moto`, the API is tested with FastAPI's `TestClient`. You do not need Docker running.

### Integration tests — requires PostgreSQL + MinIO

```bash
# Make sure postgres and minio are running (see setup above)
pytest tests/integration/ -v
```

Integration tests hit a real database and a real (local) S3-compatible store.

### Coverage

```bash
pytest tests/unit/ --cov=mlvc --cov-report=term-missing
```

---

## Project structure and rules

The most important rule: **each layer only talks to its direct neighbours.**

```
CLI  →  Core Engine  →  Storage / Lineage / Monitoring
```

| Layer | Rule |
|---|---|
| `mlvc/cli/` | Translates user input → calls Core. No business logic. No direct DB/S3 calls. |
| `mlvc/core/` | All business logic. No HTTP, no Click, no I/O beyond what Storage provides. |
| `mlvc/storage/` | Adapters only. `ArtifactStore` talks S3. `MetadataStore` talks PostgreSQL. No metrics logic. |
| `mlvc/api/` | FastAPI routes → call Core or Storage directly. No business logic in routes. |
| `mlvc/monitoring/` | Sidecar + DriftDetector. No metrics comparison logic (that's in `core/`). |

**If you find yourself importing `click` inside `core/` or importing `sqlalchemy` inside `cli/`, stop — that's a boundary violation.**

### Other conventions

- **No auto-rollback.** The system detects and alerts; humans decide. Do not add automatic deployment changes.
- **Lineage writes are optional.** Every Neo4j write is wrapped in a `try/except`. A Neo4j failure must never break a commit.
- **Metrics direction.** If you add a new metric, add it to `HIGHER_IS_BETTER` or `LOWER_IS_BETTER` in `mlvc/core/metrics_engine.py`.
- **DB writes before S3 uploads.** The commit flow writes a `pending` record to PostgreSQL first, then uploads to S3. This prevents orphaned artifacts.
- **Soft deletes only.** Never `DELETE` from `model_versions`. Set `deleted_at` instead.

---

## Making a change

```bash
# Create a feature branch
git checkout -b feat/your-feature-name

# Make your changes, then run unit tests
pytest tests/unit/ -v

# If you touched storage or the commit flow, run integration tests too
pytest tests/integration/ -v

# Check the CLI still loads
mlvc --help
```

### Adding a new CLI command

1. Create `mlvc/cli/yourcommand.py` with a `@click.command()` function.
2. Register it in `mlvc/cli/main.py` (`cli.add_command(...)`).
3. Keep all logic in `mlvc/core/` — the CLI file should be ≤ 60 lines.

### Adding a new metric

1. Add it to `HIGHER_IS_BETTER` or `LOWER_IS_BETTER` in `mlvc/core/metrics_engine.py`.
2. Add a unit test in `tests/unit/test_metrics_engine.py`.

### Adding a new API route

1. Create or extend a file in `mlvc/api/routes/`.
2. Register the router in `mlvc/api/app.py`.
3. Add a corresponding test in `tests/unit/test_api.py` using mocked dependencies.

### Adding a database column

1. Create a new Alembic migration file in `migrations/versions/` following the numbering pattern.
2. Never use `ALTER TABLE ... ADD COLUMN NOT NULL` without a default on a live table — add nullable first, backfill, then add the constraint in a follow-up migration.
3. Never rename a column in a single migration. Add the new one, switch code, then drop the old one.

---

## Submitting a pull request

1. Make sure `pytest tests/unit/ -v` passes with zero failures.
2. Open a PR against `main` with a clear title and description.
3. The description should explain **why** the change was made, not just what changed. The diff shows what changed.
4. Keep PRs focused. One feature or fix per PR. Avoid mixing refactors with feature work.

---

## Reporting bugs

Open a GitHub issue with:

- The exact `mlvc` command you ran
- The full error output (not a screenshot — paste the text)
- Your Python version (`python --version`) and OS
- Whether you're using a real S3 bucket or MinIO locally
