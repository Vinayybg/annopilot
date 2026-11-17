from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app import autolabel
from app.db import get_db, get_session_factory
from app.model_client import ModelClient, get_model_client
from app.models import Job, Project
from app.schemas import AutoLabelRequest, JobOut
from app.storage import Storage, get_storage

DbSession = Annotated[Session, Depends(get_db)]
StorageDep = Annotated[Storage, Depends(get_storage)]
ModelDep = Annotated[ModelClient, Depends(get_model_client)]
FactoryDep = Annotated[sessionmaker[Session], Depends(get_session_factory)]

router = APIRouter(tags=["auto-label"])

ACTIVE = ("queued", "running")


@router.post(
    "/api/projects/{project_id}/auto-label",
    response_model=JobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_auto_label(
    project_id: int,
    body: AutoLabelRequest,
    background: BackgroundTasks,
    db: DbSession,
    storage: StorageDep,
    model: ModelDep,
    factory: FactoryDep,
) -> Job:
    if db.get(Project, project_id) is None:
        raise HTTPException(404, "Project not found")
    running = db.scalar(
        select(Job).where(
            Job.project_id == project_id, Job.kind == "auto_label", Job.status.in_(ACTIVE)
        )
    )
    if running is not None:
        raise HTTPException(409, "An auto-label run is already in progress for this project")
    job = Job(
        project_id=project_id,
        kind="auto_label",
        status="queued",
        params=body.model_dump(),
        message="Queued",
    )
    db.add(job)
    db.commit()
    background.add_task(autolabel.run, job.id, factory, model, storage)
    return job


@router.get("/api/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: DbSession) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return job


@router.get("/api/projects/{project_id}/auto-label/latest", response_model=JobOut)
def latest_auto_label(project_id: int, db: DbSession) -> Job:
    job = db.scalar(
        select(Job)
        .where(Job.project_id == project_id, Job.kind == "auto_label")
        .order_by(Job.id.desc())
        .limit(1)
    )
    if job is None:
        raise HTTPException(404, "No auto-label run yet")
    return job
