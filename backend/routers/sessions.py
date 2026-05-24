"""
ShadowTrace — Sessions router.
POST /api/sessions           → create session
GET  /api/sessions           → list user sessions
GET  /api/sessions/{id}      → get session with messages
DELETE /api/sessions/{id}    → delete session
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from database import get_db
from models.schemas import SessionCreate, SessionOut
from services.auth_service import AuthService
from services.session_service import SessionService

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


@router.post("/", response_model=SessionOut)
async def create_session(body: SessionCreate, request: Request, db=Depends(get_db)):
    user = await _require_user(request, db)
    svc = SessionService(db)
    return await svc.create(user_id=dict(user)["id"], agent=body.agent, title=body.title)


@router.get("/")
async def list_sessions(request: Request, db=Depends(get_db)):
    user = await _require_user(request, db)
    svc = SessionService(db)
    return await svc.list_for_user(dict(user)["id"])


@router.get("/{session_id}")
async def get_session(session_id: str, request: Request, db=Depends(get_db)):
    user = await _require_user(request, db)
    svc = SessionService(db)
    result = await svc.get_with_messages(session_id, dict(user)["id"])
    if not result:
        raise HTTPException(404, "Session not found")
    return result


@router.delete("/{session_id}")
async def delete_session(session_id: str, request: Request, db=Depends(get_db)):
    user = await _require_user(request, db)
    svc = SessionService(db)
    await svc.delete(session_id, dict(user)["id"])
    return {"ok": True}
