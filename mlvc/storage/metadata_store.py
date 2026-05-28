from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from mlvc.exceptions import DatabaseError, ProjectNotFoundError, VersionNotFoundError


@dataclass
class Project:
    id: str
    name: str
    description: str
    created_at: datetime
    created_by: str


@dataclass
class ModelVersion:
    id: str
    project_id: str
    version_number: int
    version_tag: str | None
    artifact_hash: str
    artifact_uri: str
    artifact_size: int
    artifact_format: str
    commit_message: str
    author: str
    parent_version_id: str | None
    dataset_name: str | None
    dataset_version: str | None
    dataset_uri: str | None
    hyperparameters: dict
    features: list
    environment: dict
    created_at: datetime
    metrics: dict = field(default_factory=dict)
    duplicate_of: "ModelVersion | None" = field(default=None)


class MetadataStore:
    def __init__(self, database_url: str):
        self._engine = create_engine(database_url, poolclass=NullPool)

    @classmethod
    def from_config(cls) -> "MetadataStore":
        from mlvc.config import settings
        return cls(database_url=settings.database_url)

    def _conn(self):
        return self._engine.connect()

    # --- Projects ---

    def create_project(self, name: str, description: str, created_by: str) -> Project:
        try:
            with self._conn() as conn:
                with conn.begin():
                    result = conn.execute(
                        text("""
                            INSERT INTO projects (name, description, created_by)
                            VALUES (:name, :description, :created_by)
                            ON CONFLICT (name) DO UPDATE SET description = EXCLUDED.description
                            RETURNING id, name, description, created_at, created_by
                        """),
                        {"name": name, "description": description, "created_by": created_by},
                    )
                    row = result.fetchone()
                    return Project(
                        id=str(row.id),
                        name=row.name,
                        description=row.description or "",
                        created_at=row.created_at,
                        created_by=row.created_by,
                    )
        except Exception as e:
            raise DatabaseError(f"Failed to create project: {e}") from e

    def get_project_by_name(self, name: str) -> Project:
        try:
            with self._conn() as conn:
                result = conn.execute(
                    text("SELECT id, name, description, created_at, created_by FROM projects WHERE name = :name"),
                    {"name": name},
                )
                row = result.fetchone()
                if not row:
                    raise ProjectNotFoundError(f"Project '{name}' not found. Run: mlvc init")
                return Project(
                    id=str(row.id),
                    name=row.name,
                    description=row.description or "",
                    created_at=row.created_at,
                    created_by=row.created_by,
                )
        except ProjectNotFoundError:
            raise
        except Exception as e:
            raise DatabaseError(f"Failed to get project: {e}") from e

    def list_projects(self) -> list[Project]:
        try:
            with self._conn() as conn:
                result = conn.execute(
                    text("SELECT id, name, description, created_at, created_by FROM projects ORDER BY created_at DESC")
                )
                return [
                    Project(
                        id=str(r.id), name=r.name, description=r.description or "",
                        created_at=r.created_at, created_by=r.created_by,
                    )
                    for r in result.fetchall()
                ]
        except Exception as e:
            raise DatabaseError(f"Failed to list projects: {e}") from e

    # --- Versions ---

    def create_version(
        self,
        project_id: str,
        artifact_hash: str,
        artifact_uri: str,
        artifact_size: int,
        artifact_format: str,
        commit_message: str,
        author: str,
        parent_version_id: str | None = None,
        dataset_name: str | None = None,
        dataset_version: str | None = None,
        dataset_uri: str | None = None,
        hyperparameters: dict | None = None,
        features: list | None = None,
        environment: dict | None = None,
        metrics: dict | None = None,
        feature_stats: dict | None = None,
    ) -> ModelVersion:
        try:
            with self._conn() as conn:
                with conn.begin():
                    # Advisory lock to prevent concurrent version_number race
                    conn.execute(
                        text("SELECT id FROM projects WHERE id = :pid FOR UPDATE"),
                        {"pid": project_id},
                    )
                    next_version = conn.scalar(
                        text("SELECT COALESCE(MAX(version_number), 0) + 1 FROM model_versions WHERE project_id = :pid AND deleted_at IS NULL"),
                        {"pid": project_id},
                    )
                    version_tag = f"v{next_version}"

                    result = conn.execute(
                        text("""
                            INSERT INTO model_versions (
                                project_id, version_number, version_tag, artifact_hash, artifact_uri,
                                artifact_size, artifact_format, commit_message, author,
                                parent_version_id, dataset_name, dataset_version, dataset_uri,
                                hyperparameters, features, environment, feature_stats
                            ) VALUES (
                                :project_id, :version_number, :version_tag, :artifact_hash, :artifact_uri,
                                :artifact_size, :artifact_format, :commit_message, :author,
                                :parent_version_id, :dataset_name, :dataset_version, :dataset_uri,
                                :hyperparameters, :features, :environment, :feature_stats
                            )
                            RETURNING id, version_number, created_at
                        """),
                        {
                            "project_id": project_id,
                            "version_number": next_version,
                            "version_tag": version_tag,
                            "artifact_hash": artifact_hash,
                            "artifact_uri": artifact_uri,
                            "artifact_size": artifact_size,
                            "artifact_format": artifact_format,
                            "commit_message": commit_message,
                            "author": author,
                            "parent_version_id": parent_version_id,
                            "dataset_name": dataset_name,
                            "dataset_version": dataset_version,
                            "dataset_uri": dataset_uri,
                            "hyperparameters": json.dumps(hyperparameters or {}),
                            "features": json.dumps(features or []),
                            "environment": json.dumps(environment or {}),
                            "feature_stats": json.dumps(feature_stats) if feature_stats else None,
                        },
                    )
                    row = result.fetchone()
                    version_id = str(row.id)

                    # Insert metrics
                    if metrics:
                        for metric_name, metric_value in metrics.items():
                            conn.execute(
                                text("""
                                    INSERT INTO metrics (version_id, metric_name, metric_value, split)
                                    VALUES (:version_id, :metric_name, :metric_value, :split)
                                    ON CONFLICT (version_id, metric_name, split) DO UPDATE
                                    SET metric_value = EXCLUDED.metric_value
                                """),
                                {
                                    "version_id": version_id,
                                    "metric_name": metric_name,
                                    "metric_value": metric_value,
                                    "split": "validation",
                                },
                            )

                    return ModelVersion(
                        id=version_id,
                        project_id=project_id,
                        version_number=row.version_number,
                        version_tag=version_tag,
                        artifact_hash=artifact_hash,
                        artifact_uri=artifact_uri,
                        artifact_size=artifact_size,
                        artifact_format=artifact_format,
                        commit_message=commit_message,
                        author=author,
                        parent_version_id=parent_version_id,
                        dataset_name=dataset_name,
                        dataset_version=dataset_version,
                        dataset_uri=dataset_uri,
                        hyperparameters=hyperparameters or {},
                        features=features or [],
                        environment=environment or {},
                        created_at=row.created_at,
                        metrics=metrics or {},
                    )
        except DatabaseError:
            raise
        except Exception as e:
            raise DatabaseError(f"Failed to create version: {e}") from e

    def get_version(self, project_id: str, identifier: str) -> ModelVersion:
        """Resolve by: 'latest', version number, tag (v4), or hash prefix."""
        try:
            with self._conn() as conn:
                if identifier == "latest":
                    row = conn.execute(
                        text("""
                            SELECT mv.*, array_agg(m.metric_name || '=' || m.metric_value) FILTER (WHERE m.id IS NOT NULL) as metric_pairs
                            FROM model_versions mv
                            LEFT JOIN metrics m ON m.version_id = mv.id AND m.split = 'validation'
                            WHERE mv.project_id = :pid AND mv.deleted_at IS NULL
                            GROUP BY mv.id
                            ORDER BY mv.version_number DESC LIMIT 1
                        """),
                        {"pid": project_id},
                    ).fetchone()
                elif identifier.startswith("v"):
                    try:
                        num = int(identifier[1:])
                        row = self._fetch_by_number(conn, project_id, num)
                    except ValueError:
                        raise VersionNotFoundError(f"Invalid version tag: {identifier}")
                else:
                    try:
                        num = int(identifier)
                        row = self._fetch_by_number(conn, project_id, num)
                    except ValueError:
                        row = self._fetch_by_hash_prefix(conn, project_id, identifier)

                if not row:
                    raise VersionNotFoundError(f"Version '{identifier}' not found")
                return self._row_to_version(row)
        except VersionNotFoundError:
            raise
        except Exception as e:
            raise DatabaseError(f"Failed to get version: {e}") from e

    def list_versions(self, project_id: str, limit: int = 20, offset: int = 0) -> list[ModelVersion]:
        try:
            with self._conn() as conn:
                rows = conn.execute(
                    text("""
                        SELECT mv.*,
                               array_agg(m.metric_name || '=' || m.metric_value::text) FILTER (WHERE m.id IS NOT NULL) as metric_pairs
                        FROM model_versions mv
                        LEFT JOIN metrics m ON m.version_id = mv.id AND m.split = 'validation'
                        WHERE mv.project_id = :pid AND mv.deleted_at IS NULL
                        GROUP BY mv.id
                        ORDER BY mv.version_number DESC
                        LIMIT :limit OFFSET :offset
                    """),
                    {"pid": project_id, "limit": limit, "offset": offset},
                ).fetchall()
                return [self._row_to_version(r) for r in rows]
        except Exception as e:
            raise DatabaseError(f"Failed to list versions: {e}") from e

    def check_duplicate_hash(self, project_id: str, artifact_hash: str) -> ModelVersion | None:
        try:
            with self._conn() as conn:
                row = conn.execute(
                    text("""
                        SELECT mv.*, null as metric_pairs
                        FROM model_versions mv
                        WHERE mv.project_id = :pid AND mv.artifact_hash = :hash AND mv.deleted_at IS NULL
                        LIMIT 1
                    """),
                    {"pid": project_id, "hash": artifact_hash},
                ).fetchone()
                return self._row_to_version(row) if row else None
        except Exception as e:
            raise DatabaseError(f"Failed to check duplicate: {e}") from e

    def get_all_metric_values(self, project_id: str, metric_name: str, split: str = "validation") -> list[float]:
        try:
            with self._conn() as conn:
                rows = conn.execute(
                    text("""
                        SELECT m.metric_value
                        FROM metrics m
                        JOIN model_versions mv ON mv.id = m.version_id
                        WHERE mv.project_id = :pid AND m.metric_name = :name AND m.split = :split
                          AND mv.deleted_at IS NULL
                        ORDER BY mv.version_number
                    """),
                    {"pid": project_id, "name": metric_name, "split": split},
                ).fetchall()
                return [r[0] for r in rows]
        except Exception as e:
            raise DatabaseError(f"Failed to fetch metric history: {e}") from e

    def get_all_metric_names(self, project_id: str, split: str = "validation") -> list[str]:
        try:
            with self._conn() as conn:
                rows = conn.execute(
                    text("""
                        SELECT DISTINCT m.metric_name
                        FROM metrics m
                        JOIN model_versions mv ON mv.id = m.version_id
                        WHERE mv.project_id = :pid AND m.split = :split AND mv.deleted_at IS NULL
                    """),
                    {"pid": project_id, "split": split},
                ).fetchall()
                return [r[0] for r in rows]
        except Exception as e:
            raise DatabaseError(f"Failed to fetch metric names: {e}") from e

    def upsert_baseline(
        self,
        project_id: str,
        metric_name: str,
        split: str,
        mean: float,
        std_dev: float,
        min_value: float,
        max_value: float,
        sample_count: int,
    ) -> None:
        try:
            with self._conn() as conn:
                with conn.begin():
                    conn.execute(
                        text("""
                            INSERT INTO metric_baselines (project_id, metric_name, split, mean, std_dev, min_value, max_value, sample_count)
                            VALUES (:project_id, :metric_name, :split, :mean, :std_dev, :min_value, :max_value, :sample_count)
                            ON CONFLICT (project_id, metric_name, split)
                            DO UPDATE SET mean = EXCLUDED.mean, std_dev = EXCLUDED.std_dev,
                                         min_value = EXCLUDED.min_value, max_value = EXCLUDED.max_value,
                                         sample_count = EXCLUDED.sample_count, computed_at = now()
                        """),
                        {
                            "project_id": project_id, "metric_name": metric_name, "split": split,
                            "mean": mean, "std_dev": std_dev, "min_value": min_value,
                            "max_value": max_value, "sample_count": sample_count,
                        },
                    )
        except Exception as e:
            raise DatabaseError(f"Failed to upsert baseline: {e}") from e

    def get_baseline(self, project_id: str, metric_name: str, split: str = "validation") -> dict | None:
        try:
            with self._conn() as conn:
                row = conn.execute(
                    text("""
                        SELECT mean, std_dev, min_value, max_value, sample_count
                        FROM metric_baselines
                        WHERE project_id = :pid AND metric_name = :name AND split = :split
                    """),
                    {"pid": project_id, "name": metric_name, "split": split},
                ).fetchone()
                if not row:
                    return None
                return {
                    "mean": row.mean, "std_dev": row.std_dev,
                    "min_value": row.min_value, "max_value": row.max_value,
                    "sample_count": row.sample_count,
                }
        except Exception as e:
            raise DatabaseError(f"Failed to get baseline: {e}") from e

    def record_rollback(self, project_id: str, from_version_id: str, to_version_id: str, reason: str, performed_by: str) -> None:
        try:
            with self._conn() as conn:
                with conn.begin():
                    conn.execute(
                        text("""
                            INSERT INTO rollbacks (project_id, from_version_id, to_version_id, reason, performed_by)
                            VALUES (:project_id, :from_version_id, :to_version_id, :reason, :performed_by)
                        """),
                        {
                            "project_id": project_id,
                            "from_version_id": from_version_id,
                            "to_version_id": to_version_id,
                            "reason": reason,
                            "performed_by": performed_by,
                        },
                    )
        except Exception as e:
            raise DatabaseError(f"Failed to record rollback: {e}") from e

    def record_drift_event(
        self,
        version_id: str,
        project_id: str,
        drift_type: str,
        feature_name: str | None,
        test_name: str,
        test_value: float,
        threshold: float,
        alert_sent: bool = False,
    ) -> None:
        try:
            with self._conn() as conn:
                with conn.begin():
                    conn.execute(
                        text("""
                            INSERT INTO drift_events (
                                version_id, project_id, drift_type, feature_name,
                                test_name, test_value, threshold, alert_sent
                            ) VALUES (
                                :version_id, :project_id, :drift_type, :feature_name,
                                :test_name, :test_value, :threshold, :alert_sent
                            )
                        """),
                        {
                            "version_id": version_id,
                            "project_id": project_id,
                            "drift_type": drift_type,
                            "feature_name": feature_name,
                            "test_name": test_name,
                            "test_value": test_value,
                            "threshold": threshold,
                            "alert_sent": alert_sent,
                        },
                    )
        except Exception as e:
            raise DatabaseError(f"Failed to record drift event: {e}") from e

    def get_feature_stats(self, version_id: str) -> dict | None:
        try:
            with self._conn() as conn:
                row = conn.execute(
                    text("SELECT feature_stats FROM model_versions WHERE id = :vid"),
                    {"vid": version_id},
                ).fetchone()
                if not row or row.feature_stats is None:
                    return None
                stats = row.feature_stats
                if isinstance(stats, str):
                    stats = json.loads(stats)
                return stats
        except Exception as e:
            raise DatabaseError(f"Failed to get feature stats: {e}") from e

    def list_rollbacks(self, project_id: str) -> list[dict]:
        try:
            with self._conn() as conn:
                rows = conn.execute(
                    text("""
                        SELECT r.*,
                               fv.version_number as from_vnum, tv.version_number as to_vnum
                        FROM rollbacks r
                        JOIN model_versions fv ON fv.id = r.from_version_id
                        JOIN model_versions tv ON tv.id = r.to_version_id
                        WHERE r.project_id = :pid
                        ORDER BY r.performed_at DESC
                    """),
                    {"pid": project_id},
                ).fetchall()
                return [
                    {
                        "from_version": r.from_vnum,
                        "to_version": r.to_vnum,
                        "reason": r.reason,
                        "performed_by": r.performed_by,
                        "performed_at": r.performed_at,
                    }
                    for r in rows
                ]
        except Exception as e:
            raise DatabaseError(f"Failed to list rollbacks: {e}") from e

    def conn(self):
        """Public connection context manager for raw SQL in routes/CLI commands."""
        return self._conn()

    def get_project_id_for_version(self, version_id: str) -> str | None:
        try:
            with self._conn() as conn:
                row = conn.execute(
                    text("SELECT project_id FROM model_versions WHERE id = :vid"),
                    {"vid": version_id},
                ).fetchone()
                return str(row.project_id) if row else None
        except Exception as e:
            raise DatabaseError(f"Failed to get project_id for version: {e}") from e

    # --- Helpers ---

    def _fetch_by_number(self, conn, project_id: str, num: int):
        return conn.execute(
            text("""
                SELECT mv.*, array_agg(m.metric_name || '=' || m.metric_value::text) FILTER (WHERE m.id IS NOT NULL) as metric_pairs
                FROM model_versions mv
                LEFT JOIN metrics m ON m.version_id = mv.id AND m.split = 'validation'
                WHERE mv.project_id = :pid AND mv.version_number = :num AND mv.deleted_at IS NULL
                GROUP BY mv.id
            """),
            {"pid": project_id, "num": num},
        ).fetchone()

    def _fetch_by_hash_prefix(self, conn, project_id: str, prefix: str):
        return conn.execute(
            text("""
                SELECT mv.*, array_agg(m.metric_name || '=' || m.metric_value::text) FILTER (WHERE m.id IS NOT NULL) as metric_pairs
                FROM model_versions mv
                LEFT JOIN metrics m ON m.version_id = mv.id AND m.split = 'validation'
                WHERE mv.project_id = :pid AND mv.artifact_hash LIKE :prefix AND mv.deleted_at IS NULL
                GROUP BY mv.id
                LIMIT 1
            """),
            {"pid": project_id, "prefix": f"{prefix}%"},
        ).fetchone()

    def _row_to_version(self, row) -> ModelVersion:
        metrics = {}
        if row.metric_pairs:
            for pair in row.metric_pairs:
                name, value = pair.split("=", 1)
                metrics[name] = float(value)

        hyp = row.hyperparameters
        feat = row.features
        env = row.environment
        if isinstance(hyp, str):
            hyp = json.loads(hyp)
        if isinstance(feat, str):
            feat = json.loads(feat)
        if isinstance(env, str):
            env = json.loads(env)

        return ModelVersion(
            id=str(row.id),
            project_id=str(row.project_id),
            version_number=row.version_number,
            version_tag=row.version_tag or f"v{row.version_number}",
            artifact_hash=row.artifact_hash,
            artifact_uri=row.artifact_uri,
            artifact_size=row.artifact_size,
            artifact_format=row.artifact_format,
            commit_message=row.commit_message,
            author=row.author,
            parent_version_id=str(row.parent_version_id) if row.parent_version_id else None,
            dataset_name=row.dataset_name,
            dataset_version=row.dataset_version,
            dataset_uri=row.dataset_uri,
            hyperparameters=hyp or {},
            features=feat or [],
            environment=env or {},
            created_at=row.created_at,
            metrics=metrics,
        )
