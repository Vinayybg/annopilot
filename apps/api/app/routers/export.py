import json
import tempfile
import zipfile
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app import exporter, imaging
from app.db import get_db
from app.models import Project
from app.storage import Storage, get_storage

DbSession = Annotated[Session, Depends(get_db)]
StorageDep = Annotated[Storage, Depends(get_storage)]

router = APIRouter(prefix="/api/projects/{project_id}/export", tags=["export"])


@router.get("/preview")
def export_preview(
    project_id: int,
    db: DbSession,
    split: Annotated[list[str] | None, Query()] = None,
) -> dict:
    """The certificate an export would carry (counts only; builds no zip)."""
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(404, "Project not found")
    return exporter.build_coco(db, project, split)[1]


FORMATS = ("coco", "yolo", "voc")


def _zip_response(
    project_id: int,
    fmt: str,
    db: Session,
    storage: Storage,
    split: list[str] | None,
    max_side: int | None,
    include_images: bool,
) -> FileResponse:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(404, "Project not found")
    coco, certificate, images = exporter.build_coco(db, project, split, max_side)
    if not coco["annotations"]:
        raise HTTPException(409, "Nothing to export yet: no accepted annotations.")

    tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)  # noqa: SIM115
    tmp.close()
    with zipfile.ZipFile(tmp.name, "w") as zf:
        if fmt == "coco":
            zf.writestr("annotations.json", json.dumps(coco), zipfile.ZIP_DEFLATED)
            readme = exporter.README
        elif fmt == "yolo":
            for name, text in exporter.yolo_files(coco).items():
                zf.writestr(name, text, zipfile.ZIP_DEFLATED)
            readme = exporter.README_YOLO
        else:
            for name, text in exporter.voc_files(coco).items():
                zf.writestr(name, text, zipfile.ZIP_DEFLATED)
            readme = exporter.README_VOC
        zf.writestr("certificate.json", json.dumps(certificate, indent=2), zipfile.ZIP_DEFLATED)
        zf.writestr("README.txt", readme, zipfile.ZIP_DEFLATED)
        for image in images if include_images else []:
            src = storage.image_path(image.project_id, image.sha256, image.ext)
            if not src.exists():
                continue
            if max_side:
                f = exporter.scale_for(image, max_side)
                data = imaging.make_export_copy(
                    src.read_bytes(), round(image.width * f), round(image.height * f)
                )
                zf.writestr(exporter.export_name(image, True), data, zipfile.ZIP_STORED)
            else:
                zf.write(src, exporter.export_name(image), zipfile.ZIP_STORED)

    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in project.name)
    return FileResponse(
        tmp.name,
        media_type="application/zip",
        filename=f"{safe}_{fmt}.zip",
        background=BackgroundTask(Path(tmp.name).unlink, missing_ok=True),
    )


@router.get("/coco")
def export_coco(
    project_id: int,
    db: DbSession,
    storage: StorageDep,
    split: Annotated[list[str] | None, Query()] = None,
    max_side: Annotated[int | None, Query(ge=256, le=8192)] = None,
    include_images: bool = True,
) -> FileResponse:
    """Zip with COCO annotations, the images and a quality certificate.

    `max_side` shrinks the images (and scales the boxes) for a smaller download;
    `include_images=false` gives annotations and certificate only.
    """
    return _zip_response(project_id, "coco", db, storage, split, max_side, include_images)


@router.get("/yolo")
def export_yolo(
    project_id: int,
    db: DbSession,
    storage: StorageDep,
    split: Annotated[list[str] | None, Query()] = None,
    max_side: Annotated[int | None, Query(ge=256, le=8192)] = None,
    include_images: bool = True,
) -> FileResponse:
    """Zip in YOLO format: images/, labels/*.txt, data.yaml and the quality certificate."""
    return _zip_response(project_id, "yolo", db, storage, split, max_side, include_images)


@router.get("/voc")
def export_voc(
    project_id: int,
    db: DbSession,
    storage: StorageDep,
    split: Annotated[list[str] | None, Query()] = None,
    max_side: Annotated[int | None, Query(ge=256, le=8192)] = None,
    include_images: bool = True,
) -> FileResponse:
    """Zip in Pascal VOC format: images/, Annotations/*.xml and the quality certificate."""
    return _zip_response(project_id, "voc", db, storage, split, max_side, include_images)
