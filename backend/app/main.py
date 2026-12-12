from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.api.v1.admin import router as admin_router
from backend.app.api.v1.ai_sahayak import router as ai_router
from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.auth import users_router
from backend.app.api.v1.civic import router as civic_router
from backend.app.api.v1.communities import router as communities_router
from backend.app.api.v1.geography import router as geography_router
from backend.app.api.v1.constituencies import router as constituencies_router
from backend.app.api.v1.elections import router as elections_router
from backend.app.api.v1.growth import router as growth_router
from backend.app.api.v1.notifications import router as notifications_router
from backend.app.api.v1.issues import router as issues_router
from backend.app.api.v1.participation import router as participation_router
from backend.app.api.v1.sources import router as sources_router
from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.core.logging import configure_structured_logging

settings = get_settings()
configure_structured_logging(settings.log_level)

app = FastAPI(
    title="JanConnect & JanData Engine API",
    version="0.4.0",
    description="Hyperlocal civic information, community participation, and data ingestion APIs.",
    openapi_url=f"{settings.api_v1_prefix}/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "http://localhost:8081",
        "http://127.0.0.1:8081",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["system"])
def health_check():
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
    }


@app.get("/health/ready", tags=["system"])
def readiness_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database not ready: {type(exc).__name__}",
        ) from exc
    return {"status": "ready", "database": "ok"}


app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(users_router, prefix=settings.api_v1_prefix)
app.include_router(geography_router, prefix=settings.api_v1_prefix)
app.include_router(constituencies_router, prefix=settings.api_v1_prefix)
app.include_router(elections_router, prefix=settings.api_v1_prefix)
app.include_router(civic_router, prefix=settings.api_v1_prefix)
app.include_router(communities_router, prefix=settings.api_v1_prefix)
app.include_router(issues_router, prefix=settings.api_v1_prefix)
app.include_router(participation_router, prefix=settings.api_v1_prefix)
app.include_router(notifications_router, prefix=settings.api_v1_prefix)
app.include_router(ai_router, prefix=settings.api_v1_prefix)
app.include_router(growth_router, prefix=settings.api_v1_prefix)
app.include_router(sources_router, prefix=settings.api_v1_prefix)
app.include_router(admin_router, prefix=settings.api_v1_prefix)
