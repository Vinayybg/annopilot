import os
import shutil
from pathlib import Path


class Storage:
    """Content-addressed file storage on local disk (swap for S3 later behind this class)."""

    def __init__(self, root: str | Path):
        self.root = Path(root)

    def image_path(self, project_id: int, sha256: str, ext: str) -> Path:
        return self.root / "projects" / str(project_id) / "images" / sha256[:2] / f"{sha256}{ext}"

    def thumb_path(self, project_id: int, sha256: str) -> Path:
        return self.root / "projects" / str(project_id) / "thumbs" / sha256[:2] / f"{sha256}.jpg"

    @staticmethod
    def write(path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".part")
        tmp.write_bytes(data)
        os.replace(tmp, path)

    @staticmethod
    def remove(*paths: Path) -> None:
        for p in paths:
            p.unlink(missing_ok=True)

    def remove_project(self, project_id: int) -> None:
        shutil.rmtree(self.root / "projects" / str(project_id), ignore_errors=True)


def get_storage() -> Storage:
    from app.config import get_settings

    return Storage(get_settings().storage_dir)
