from fastapi import FastAPI

from app.core.config import settings
from app.routers import auth, organization


app = FastAPI(title="Enterprise Office Agent API")
app.include_router(auth.router)
app.include_router(organization.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
