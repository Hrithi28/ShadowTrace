"""
ShadowTrace — Auth router.
POST /api/auth/register
POST /api/auth/login
POST /api/auth/logout
GET  /api/auth/me
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from database import get_db
from models.schemas import RegisterRequest, LoginRequest, TokenResponse, UserOut
from services.auth_service import AuthService

router = APIRouter()


@router.post("/register", response_model=TokenResponse)
async def register(body: RegisterRequest, request: Request, db=Depends(get_db)):
    svc = AuthService(db)
    return await svc.register(body, ip=request.client.host if request.client else None)


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, request: Request, db=Depends(get_db)):
    svc = AuthService(db)
    return await svc.login(body, ip=request.client.host if request.client else None)


@router.post("/logout")
async def logout(request: Request, db=Depends(get_db)):
    token = _extract_token(request)
    svc = AuthService(db)
    await svc.revoke_token(token)
    return {"ok": True}


@router.get("/me", response_model=UserOut)
async def me(request: Request, db=Depends(get_db)):
    token = _extract_token(request)
    svc = AuthService(db)
    user = await svc.get_user_from_token(token)
    if not user:
        raise HTTPException(401, "Invalid or expired token")
    return UserOut(**dict(user))


def _extract_token(request: Request) -> str:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "Missing bearer token")
    return auth[7:]
