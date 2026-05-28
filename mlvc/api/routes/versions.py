from fastapi import APIRouter, Depends, HTTPException, Query

from mlvc.api.auth import verify_api_key
from mlvc.api.schemas import DiffResponse, MetricDiffResponse, RollbackRequest, VersionCreate, VersionResponse
from mlvc.core.metrics_engine import MetricsEngine
from mlvc.exceptions import ProjectNotFoundError, VersionNotFoundError
from mlvc.storage.metadata_store import MetadataStore

router = APIRouter(prefix="/api/v1/projects/{project_name}/versions", tags=["versions"])


def get_db() -> MetadataStore:
    return MetadataStore.from_config()


@router.get("/", response_model=list[VersionResponse])
def list_versions(
    project_name: str,
    limit: int = Query(default=20, le=200),
    offset: int = 0,
    db: MetadataStore = Depends(get_db),
    _=Depends(verify_api_key),
):
    try:
        proj = db.get_project_by_name(project_name)
        versions = db.list_versions(proj.id, limit=limit, offset=offset)
        return [_version_to_response(v) for v in versions]
    except ProjectNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{version_id}", response_model=VersionResponse)
def get_version(
    project_name: str,
    version_id: str,
    db: MetadataStore = Depends(get_db),
    _=Depends(verify_api_key),
):
    try:
        proj = db.get_project_by_name(project_name)
        v = db.get_version(proj.id, version_id)
        return _version_to_response(v)
    except (ProjectNotFoundError, VersionNotFoundError) as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{version_id}/diff/{other_version_id}", response_model=DiffResponse)
def diff_versions(
    project_name: str,
    version_id: str,
    other_version_id: str,
    db: MetadataStore = Depends(get_db),
    _=Depends(verify_api_key),
):
    try:
        proj = db.get_project_by_name(project_name)
        v1 = db.get_version(proj.id, version_id)
        v2 = db.get_version(proj.id, other_version_id)
        engine = MetricsEngine()
        result = engine.compare_versions(v1, v2)
        return DiffResponse(
            metrics=[
                MetricDiffResponse(
                    name=m.name, v1=m.v1, v2=m.v2, delta=m.delta, is_regression=m.is_regression
                )
                for m in result.metrics
            ],
            features_added=list(result.features_added),
            features_removed=list(result.features_removed),
            hyperparams_changed={k: list(v) for k, v in result.hyperparams_changed.items()},
            is_precision_recall_tradeoff=result.is_precision_recall_tradeoff,
            regression_count=result.regression_count,
            improvement_count=result.improvement_count,
        )
    except (ProjectNotFoundError, VersionNotFoundError) as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{version_id}/rollback")
def rollback_version(
    project_name: str,
    version_id: str,
    body: RollbackRequest,
    db: MetadataStore = Depends(get_db),
    _=Depends(verify_api_key),
):
    try:
        from mlvc.core.rollback_manager import RollbackManager
        manager = RollbackManager(db=db)
        result = manager.rollback(
            project_name=project_name,
            target_version_identifier=body.target_version,
            reason=body.reason,
            performed_by=body.performed_by,
            current_version_identifier=body.from_version,
        )
        return {
            "message": "Rollback recorded",
            "from_version": result["from_version"].version_number,
            "to_version": result["to_version"].version_number,
            "artifact_uri": result["to_version"].artifact_uri,
        }
    except (ProjectNotFoundError, VersionNotFoundError) as e:
        raise HTTPException(status_code=404, detail=str(e))


def _version_to_response(v) -> VersionResponse:
    return VersionResponse(
        id=v.id,
        version_number=v.version_number,
        version_tag=v.version_tag,
        commit_message=v.commit_message,
        author=v.author,
        artifact_hash=v.artifact_hash,
        artifact_format=v.artifact_format,
        artifact_size=v.artifact_size,
        metrics=v.metrics,
        created_at=v.created_at,
    )
