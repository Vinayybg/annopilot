from fastapi import FastAPI

from app.routers import projects

app = FastAPI(
    title="AnnoPilot API",
    version="0.0.1",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)
app.include_router(projects.router)


@app.get("/api/healthz", tags=["system"])
def healthz() -> dict[str, str]:
    return {"status": "ok"}
