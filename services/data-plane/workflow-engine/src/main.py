"""Workflow Engine service."""

from fastapi import FastAPI

from src.config import get_settings
from src.routes import health, metrics

settings = get_settings()

app = FastAPI(
    title="Workflow Engine",
    description="Temporal-based workflow orchestration service",
    version="0.1.0",
)


@app.on_event("startup")
async def startup_event() -> None:
    """Startup event."""
    pass


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Shutdown event."""
    pass


app.include_router(health.router)
app.include_router(metrics.router)


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {
        "service": "workflow-engine",
        "version": "0.1.0",
        "status": "ready",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
