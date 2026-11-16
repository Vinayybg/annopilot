import hashlib
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import imaging
from app.db import get_db
from app.models import Image, Project
from app.schemas import ImageOut, ImagePage, SkippedFile, UploadResult
from app.storage import Storage, get_storage

MAX_UPLOAD_BYTES = 50 * 1024 * 1024
SPLITS = {"train", "val", "calib", "test"}
CACHE = {"Cache-Control": "public, max-age=31536000, immutable"}

DbSession = Annotated[Session, Depends(get_db)]
StorageDep = Annotated[Storage, Depends(get_storage)]

project_images = APIRouter(prefix="/api/projects/{project_id}/images", tags=["images"])
images = APIRouter(prefix="/api/images", tags=["images"])


def _project_or_404(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


def _image_or_404(db: Session, image_id: int) -> Image:
    image = db.get(Image, image_id)
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found")
    return image


@project_images.post("", response_model=UploadResult, status_code=status.HTTP_201_CREATED)
def upload_images(
    project_id: int,
    db: DbSession,
    storage: StorageDep,
    files: Annotated[list[UploadFile], File()],
    split: Annotated[str | None, Form()] = None,
) -> UploadResult:
    project = _project_or_404(db, project_id)
    if split is not None and split not in SPLITS:
        raise HTTPException(422, f"split must be one of {sorted(SPLITS)}")
    existing = set(db.scalars(select(Image.sha256).where(Image.project_id == project.id)))
    uploaded: list[Image] = []
    skipped: list[SkippedFile] = []

    for upload in files:
        name = Path(upload.filename or "unnamed").name[:255]
        data = upload.file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            skipped.append(SkippedFile(filename=name, reason="File is larger than 50 MB"))
            continue
        digest = hashlib.sha256(data).hexdigest()
        if digest in existing:
            skipped.append(SkippedFile(filename=name, reason="Duplicate of an existing image"))
            continue
        try:
            info = imaging.inspect(data)
            thumb = imaging.make_thumbnail(data)
        except imaging.InvalidImageError as exc:
            skipped.append(SkippedFile(filename=name, reason=str(exc)))
            continue
        storage.write(storage.image_path(project.id, digest, info.ext), data)
        storage.write(storage.thumb_path(project.id, digest), thumb)
        image = Image(
            project_id=project.id,
            filename=name,
            sha256=digest,
            ext=info.ext,
            width=info.width,
            height=info.height,
            size_bytes=len(data),
            split=split,
        )
        db.add(image)
        existing.add(digest)
        uploaded.append(image)

    db.commit()
    return UploadResult(uploaded=[ImageOut.model_validate(i) for i in uploaded], skipped=skipped)


@project_images.get("", response_model=ImagePage)
def list_images(
    project_id: int,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    split: str | None = None,
) -> ImagePage:
    _project_or_404(db, project_id)
    query = select(Image).where(Image.project_id == project_id)
    if split:
        query = query.where(Image.split == split)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(Image.id).limit(limit).offset(offset))
    return ImagePage(
        items=[ImageOut.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@images.get("/{image_id}", response_model=ImageOut)
def get_image(image_id: int, db: DbSession) -> Image:
    return _image_or_404(db, image_id)


@images.get("/{image_id}/file")
def get_image_file(image_id: int, db: DbSession, storage: StorageDep) -> FileResponse:
    image = _image_or_404(db, image_id)
    path = storage.image_path(image.project_id, image.sha256, image.ext)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image file is missing on disk")
    return FileResponse(path, media_type=imaging.MEDIA_TYPES[image.ext], headers=CACHE)


@images.get("/{image_id}/thumbnail")
def get_image_thumbnail(image_id: int, db: DbSession, storage: StorageDep) -> FileResponse:
    image = _image_or_404(db, image_id)
    path = storage.thumb_path(image.project_id, image.sha256)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Thumbnail is missing on disk")
    return FileResponse(path, media_type="image/jpeg", headers=CACHE)


@images.delete("/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_image(image_id: int, db: DbSession, storage: StorageDep) -> Response:
    image = _image_or_404(db, image_id)
    storage.remove(
        storage.image_path(image.project_id, image.sha256, image.ext),
        storage.thumb_path(image.project_id, image.sha256),
    )
    db.delete(image)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
