from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Annotation, LabelClass, Project
from app.schemas import (
    ClassCreate,
    ClassOut,
    ClassUpdate,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
)
from app.storage import Storage, get_storage

router = APIRouter(prefix="/api/projects", tags=["projects"])
DbSession = Annotated[Session, Depends(get_db)]
StorageDep = Annotated[Storage, Depends(get_storage)]


def _project_or_404(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


def _class_or_404(db: Session, project_id: int, class_id: int) -> LabelClass:
    cls = db.get(LabelClass, class_id)
    if cls is None or cls.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found")
    return cls


def _commit(db: Session, conflict_message: str) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, conflict_message) from None


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectCreate, db: DbSession) -> Project:
    project = Project(name=body.name, description=body.description)
    db.add(project)
    _commit(db, "A project with this name already exists")
    return project


@router.get("", response_model=list[ProjectOut])
def list_projects(db: DbSession) -> list[Project]:
    return list(db.scalars(select(Project).order_by(Project.id)))


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: DbSession) -> Project:
    return _project_or_404(db, project_id)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, body: ProjectUpdate, db: DbSession) -> Project:
    project = _project_or_404(db, project_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(project, field, value)
    _commit(db, "A project with this name already exists")
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: DbSession, storage: StorageDep) -> Response:
    db.delete(_project_or_404(db, project_id))
    db.commit()
    storage.remove_project(project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{project_id}/classes", response_model=ClassOut, status_code=status.HTTP_201_CREATED)
def create_class(project_id: int, body: ClassCreate, db: DbSession) -> LabelClass:
    project = _project_or_404(db, project_id)
    cls = LabelClass(
        project_id=project.id, name=body.name, color=body.color, position=len(project.classes)
    )
    db.add(cls)
    _commit(db, "This project already has a class with that name")
    return cls


@router.get("/{project_id}/classes", response_model=list[ClassOut])
def list_classes(project_id: int, db: DbSession) -> list[LabelClass]:
    return list(_project_or_404(db, project_id).classes)


@router.patch("/{project_id}/classes/{class_id}", response_model=ClassOut)
def update_class(project_id: int, class_id: int, body: ClassUpdate, db: DbSession) -> LabelClass:
    cls = _class_or_404(db, project_id, class_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(cls, field, value)
    _commit(db, "This project already has a class with that name")
    return cls


@router.delete("/{project_id}/classes/{class_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_class(project_id: int, class_id: int, db: DbSession) -> Response:
    cls = _class_or_404(db, project_id, class_id)
    if db.scalar(select(Annotation.id).where(Annotation.class_id == cls.id).limit(1)):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Class is used by annotations; reassign or delete them first"
        )
    db.delete(cls)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
