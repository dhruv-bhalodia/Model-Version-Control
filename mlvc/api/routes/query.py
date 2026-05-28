from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from mlvc.api.auth import verify_api_key
from mlvc.config import settings
from mlvc.exceptions import ProjectNotFoundError
from mlvc.storage.metadata_store import MetadataStore

router = APIRouter(prefix="/api/v1/projects/{project_name}/query", tags=["query"])


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    answer: str
    fallback: bool  # True when keyword search was used instead of LLM


def get_db() -> MetadataStore:
    return MetadataStore.from_config()


@router.post("/", response_model=QueryResponse)
def query_project(
    project_name: str,
    body: QueryRequest,
    db: MetadataStore = Depends(get_db),
    _=Depends(verify_api_key),
):
    if not body.question.strip():
        raise HTTPException(status_code=422, detail="Question cannot be empty")

    try:
        proj = db.get_project_by_name(project_name)
    except ProjectNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

    if not settings.gemini_api_key:
        answer = _keyword_fallback(body.question, proj.id, db)
        return QueryResponse(answer=answer, fallback=True)

    try:
        from mlvc.query.rag_engine import QueryEngine
        engine = QueryEngine.from_config()
        answer = engine.query(body.question, project_name)
        return QueryResponse(answer=answer, fallback=False)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {e}")


def _keyword_fallback(question: str, project_id: str, db: MetadataStore) -> str:
    keywords = [w.lower() for w in question.split() if len(w) > 3]
    versions = db.list_versions(project_id, limit=999)
    matches = [v for v in versions if any(kw in v.commit_message.lower() for kw in keywords)]
    if not matches:
        return "No matching versions found for your query. (No LLM API key configured — using keyword search.)"
    lines = [f"Found {len(matches)} matching version(s):\n"]
    for v in matches:
        line = f"• v{v.version_number}: {v.commit_message} ({v.author}, {v.created_at.date()})"
        if v.metrics:
            line += " — " + ", ".join(f"{k}={val:.4f}" for k, val in v.metrics.items())
        lines.append(line)
    return "\n".join(lines)
