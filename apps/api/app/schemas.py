from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


class ClassCreate(BaseModel):
    name: Name
    color: Color = "#e6194b"


class ClassUpdate(BaseModel):
    name: Name | None = None
    color: Color | None = None
    position: int | None = None


class ClassOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str
    color: str
    position: int


class ProjectCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: str = ""


class ProjectUpdate(BaseModel):
    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
        | None
    ) = None
    description: str | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    created_at: datetime
    classes: list[ClassOut] = []


class ImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    filename: str
    sha256: str
    width: int
    height: int
    size_bytes: int
    split: str | None
    created_at: datetime


class ImagePage(BaseModel):
    items: list[ImageOut]
    total: int
    limit: int
    offset: int


class SkippedFile(BaseModel):
    filename: str
    reason: str


class UploadResult(BaseModel):
    uploaded: list[ImageOut]
    skipped: list[SkippedFile]


Status = Literal["proposed", "accepted", "auto_accepted", "rejected"]
Source = Literal["manual", "model"]
Polygon = list[list[tuple[float, float]]]


class Box(BaseModel):
    x: float
    y: float
    w: float
    h: float


class AnnotationCreate(BaseModel):
    class_id: int
    bbox: Box | None = None
    polygon: Polygon | None = None
    source: Source = "manual"
    status: Status = "accepted"
    score: float | None = Field(default=None, ge=0, le=1)
    model_name: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def needs_geometry(self):
        if self.bbox is None and self.polygon is None:
            raise ValueError("Provide a bbox or a polygon")
        return self


class AnnotationUpdate(BaseModel):
    class_id: int | None = None
    bbox: Box | None = None
    polygon: Polygon | None = None
    status: Status | None = None


class AnnotationOut(BaseModel):
    id: int
    image_id: int
    class_id: int
    bbox: Box
    polygon: Polygon | None
    source: str
    status: str
    score: float | None
    model_name: str | None
    created_at: datetime
    updated_at: datetime


class BulkAnnotations(BaseModel):
    annotations: list[AnnotationCreate] = Field(min_length=1, max_length=2000)


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    image_id: int
    annotation_id: int | None
    action: str
    data: dict | None
    created_at: datetime


class ModelEntryOut(BaseModel):
    id: str
    name: str
    open_vocab: bool


class ModelInfoOut(BaseModel):
    loaded: bool
    model_name: str | None
    class_names: list[str]
    models: list[ModelEntryOut] = []


class PointIn(BaseModel):
    x: float
    y: float


class PointBoxOut(BaseModel):
    model_name: str
    bbox: Box
    score: float


class SuggestResult(BaseModel):
    model_name: str
    created: list[AnnotationOut]
    unmapped: dict[str, int]


class AutoLabelRequest(BaseModel):
    alpha: float = Field(default=0.05, ge=0.01, le=0.5)
    review_threshold: float = Field(default=0.3, ge=0.0, le=1.0)
    calib_split: str = Field(default="calib", max_length=20)
    model: str = Field(default="auto", pattern="^(auto|specialist|generalist|open-vocab)$")


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    kind: str
    status: str
    progress: int
    total: int
    message: str
    params: dict | None
    result: dict | None
    created_at: datetime
    updated_at: datetime
