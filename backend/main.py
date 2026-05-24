"""
ShadowTrace — Sandboxed AI Execution Environment
FastAPI backend with SQLite audit persistence, Docker sandboxing, and multi-user auth.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import time

from database import init_db
from routers import auth, executions, audit, tools, sessions
from middleware.audit_middleware import AuditMiddleware
from middleware.rate_limit import RateLimitMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    await init_db()
    print("✓ ShadowTrace database initialized")
    yield
    print("✓ ShadowTrace shutdown")


app = FastAPI(
    title="ShadowTrace API",
    description="Sandboxed AI Execution Environment with Action Audit Logs",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Custom middleware ──────────────────────────────────────────────────────────
app.add_middleware(AuditMiddleware)
app.add_middleware(RateLimitMiddleware)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router,       prefix="/api/auth",       tags=["Auth"])
app.include_router(executions.router, prefix="/api/executions", tags=["Executions"])
app.include_router(audit.router,      prefix="/api/audit",      tags=["Audit"])
app.include_router(tools.router,      prefix="/api/tools",      tags=["Tools"])
app.include_router(sessions.router,   prefix="/api/sessions",   tags=["Sessions"])


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "ShadowTrace", "version": "1.0.0", "ts": time.time()}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": str(exc), "type": type(exc).__name__})
