from fastapi import FastAPI

from app.routers import annotations, export, images, model, projects

app = FastAPI(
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


@app.get("/api/healthz", tags=["system"])
def healthz() -> dict[str, str]:
    return {"status": "ok"}
