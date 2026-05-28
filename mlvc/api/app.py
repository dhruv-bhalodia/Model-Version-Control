from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from mlvc.api.routes import monitoring, projects, query, versions

app = FastAPI(
    title="mlvc API",
    description="Semantic version control for ML models",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects.router)
app.include_router(versions.router)
app.include_router(query.router)
app.include_router(monitoring.router)


@app.get("/health")
def health():
    return {"status": "ok"}
