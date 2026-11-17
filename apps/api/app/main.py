import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import update

from app.routers import annotations, audit, autolabel, export, images, model, projects

log = logging.getLogger("annopilot")


def fail_interrupted_jobs() -> None:
    """Jobs that were running when the API stopped can never finish; mark them failed."""
    from app.db import SessionLocal
    from app.models import Job

    try:
        with SessionLocal() as db:
            db.execute(
                update(Job)
                .where(Job.status.in_(("queued", "running")))
                .values(status="failed", message="Interrupted by a restart")
            )
            db.commit()
    except Exception:  # noqa: BLE001 - e.g. tables not created yet; never block startup
        log.warning("Could not clean up interrupted jobs", exc_info=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    fail_interrupted_jobs()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="AnnoPilot API",
    version="0.0.1",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)
app.include_router(projects.router)
app.include_router(images.project_images)
app.include_router(images.images)
app.include_router(annotations.image_annotations)
app.include_router(annotations.annotations)
app.include_router(annotations.events)
app.include_router(model.router)
app.include_router(export.router)
app.include_router(autolabel.router)
app.include_router(audit.router)


@app.get("/api/healthz", tags=["system"])
def healthz() -> dict[str, str]:
    return {"status": "ok"}
