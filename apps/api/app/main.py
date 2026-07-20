from fastapi import FastAPI

from app.core.config import settings
from app.routers import (
    agent,
    approvals,
    audit,
    auth,
    demo,
    documents,
    organization,
    todos,
    workflows,
)


app = FastAPI(title="Enterprise Office Agent API")
app.include_router(auth.router)
app.include_router(demo.router)
app.include_router(organization.router)
app.include_router(todos.router)
app.include_router(approvals.router)
app.include_router(documents.router)
app.include_router(agent.router)
app.include_router(audit.router)
app.include_router(workflows.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
