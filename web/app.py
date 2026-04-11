"""FastAPI application for Football Prediction Agent."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from web.routes import predictions, health
from config import LEAGUES, MARKETS

app = FastAPI(
    title="Football Prediction Agent API",
    description="AI-powered football match prediction API using LLMs (Ollama/Claude)",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Include routers
app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(predictions.router, prefix="/api", tags=["predictions"])


@app.get("/")
async def root():
    """Serve the HTML frontend."""
    static_dir = Path(__file__).parent / "static"
    index_file = static_dir / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file), media_type="text/html")
    return {
        "name": "Football Prediction Agent API",
        "version": "1.0.0",
        "description": "AI-powered football match predictions",
        "providers": {
            "ollama": {
                "description": "Local LLM (free)",
                "url": "http://localhost:11434",
                "default_model": "llama3.2",
            },
            "anthropic": {
                "description": "Cloud LLM (requires API key)",
                "default_model": "claude-sonnet-4-6",
            },
        },
        "endpoints": {
            "predict": "/api/predict",
            "batch_predict": "/api/predict/batch",
            "leagues": "/api/leagues",
            "markets": "/api/markets",
            "providers": "/api/providers",
            "health": "/health",
        },
        "docs": "/docs",
    }