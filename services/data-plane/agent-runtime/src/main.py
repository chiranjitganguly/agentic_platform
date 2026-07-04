"""Agent Runtime service."""

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from src.config import get_settings
from src.routes import health, metrics

settings = get_settings()

app = FastAPI(
    title="Agent Runtime",
    description="Service for running and managing AI agents",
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


# Include routers
app.include_router(health.router)
app.include_router(metrics.router)


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {
        "service": "agent-runtime",
        "version": "0.1.0",
        "status": "ready",
    }


@app.exception_handler(Exception)
async def global_exception_handler(request: any, exc: Exception) -> JSONResponse:
    """Global exception handler."""
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
        },
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
