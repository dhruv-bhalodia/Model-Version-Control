from fastapi import APIRouter, Depends

from mlvc.api.auth import verify_api_key
from mlvc.api.schemas import ProjectCreate, ProjectResponse
from mlvc.storage.metadata_store import MetadataStore

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


def get_db() -> MetadataStore:
    return MetadataStore.from_config()


@router.get("/", response_model=list[ProjectResponse])
def list_projects(db: MetadataStore = Depends(get_db), _=Depends(verify_api_key)):
    projects = db.list_projects()
    return [
        ProjectResponse(
            id=p.id, name=p.name, description=p.description,
            created_at=p.created_at, created_by=p.created_by,
        )
        for p in projects
    ]


@router.post("/", response_model=ProjectResponse, status_code=201)
def create_project(body: ProjectCreate, db: MetadataStore = Depends(get_db), _=Depends(verify_api_key)):
    project = db.create_project(name=body.name, description=body.description, created_by=body.created_by)
    return ProjectResponse(
        id=project.id, name=project.name, description=project.description,
        created_at=project.created_at, created_by=project.created_by,
    )
