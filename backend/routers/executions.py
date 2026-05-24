"""
ShadowTrace — Executions router.
POST /api/executions/run        → run a prompt in the sandbox
GET  /api/executions/{id}       → get execution details
GET  /api/executions/session/{session_id} → list session executions
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from database import get_db
from models.schemas import ExecuteRequest, ExecutionOut
from services.auth_service import AuthService
from services.execution_service import ExecutionService
import json

router = APIRouter()


async def _require_user(request: Request, db):
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "Authentication required")
    svc = AuthService(db)
    user = await svc.get_user_from_token(auth[7:])
    if not user:
        raise HTTPException(401, "Invalid or expired token")
    return user


@router.post("/run")
async def run_execution(body: ExecuteRequest, request: Request, db=Depends(get_db)):
    """
    Core endpoint: runs a prompt through Claude with full sandboxing.
    Returns a streaming NDJSON response where each line is an audit event or message chunk.
    """
    user = await _require_user(request, db)
    svc = ExecutionService(db, user_id=dict(user)["id"])

    async def event_stream():
        async for event in svc.execute(body, ip=request.client.host if request.client else None):
            yield json.dumps(event) + "\n"

    return StreamingResponse(
        event_stream(),
        media_type="application/x-ndjson",
        headers={"X-Accel-Buffering": "no"},
    )


@router.get("/{execution_id}", response_model=ExecutionOut)
async def get_execution(execution_id: str, request: Request, db=Depends(get_db)):
    user = await _require_user(request, db)
    svc = ExecutionService(db, user_id=dict(user)["id"])
    result = await svc.get_execution(execution_id)
    if not result:
        raise HTTPException(404, "Execution not found")
    return result


@router.get("/session/{session_id}")
async def list_session_executions(session_id: str, request: Request, db=Depends(get_db)):
    user = await _require_user(request, db)
    svc = ExecutionService(db, user_id=dict(user)["id"])
    return await svc.list_by_session(session_id)
