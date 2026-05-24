"""
ShadowTrace — Tools / Sandbox Policy router.
GET  /api/tools/policies          → list sandbox policies
PUT  /api/tools/policies          → update a policy
GET  /api/tools/calls             → recent tool calls
GET  /api/tools/stats             → tool usage stats
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from database import get_db
from models.schemas import SandboxPolicyUpdate
from services.auth_service import AuthService
from services.tool_service import ToolService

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


@router.get("/policies")
async def get_policies(request: Request, db=Depends(get_db)):
    user = await _require_user(request, db)
    svc = ToolService(db)
    return await svc.get_policies(dict(user)["id"])


@router.put("/policies")
async def update_policy(body: SandboxPolicyUpdate, request: Request, db=Depends(get_db)):
    user = await _require_user(request, db)
    svc = ToolService(db)
    return await svc.update_policy(dict(user)["id"], body)


@router.get("/calls")
async def recent_calls(
    request: Request,
    limit: int = 50,
    db=Depends(get_db),
):
    user = await _require_user(request, db)
    svc = ToolService(db)
    return await svc.recent_calls(dict(user)["id"], limit)


@router.get("/stats")
async def tool_stats(request: Request, db=Depends(get_db)):
    user = await _require_user(request, db)
    svc = ToolService(db)
    return await svc.stats(dict(user)["id"])
