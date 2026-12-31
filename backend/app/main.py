import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

BACKEND_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(BACKEND_ENV_FILE)

import app.models
import app.reposentry_models
from app.database import Base, check_database, engine
from app.models import User
from app.permissions import require_roles
from app.routers import auth, call_graph, findings, investigations, repositories


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="RepoSentry AI API",
    description=(
        "Evidence-Grounded Code Investigation "
        "and Security Analysis Platform"
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(repositories.router)
app.include_router(investigations.router)
app.include_router(findings.router)
app.include_router(call_graph.router)

cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Welcome to RepoSentry AI",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "RepoSentry AI API",
    }


@app.get("/health/database")
def database_health():
    try:
        check_database()
        return {
            "status": "healthy",
            "database": "connected",
        }
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        )


@app.get("/analyst/dashboard")
def analyst_dashboard(
    current_user: User = Depends(require_roles("analyst", "admin")),
):
    return {
        "message": "Welcome to the RepoSentry AI dashboard",
        "user_id": current_user.id,
        "role": current_user.role,
    }