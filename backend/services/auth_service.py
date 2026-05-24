"""
ShadowTrace — Auth Service.
Handles user registration, login, JWT-style token management (stored in SQLite).
"""

import hashlib
import secrets
import time
import uuid
from typing import Optional

from fastapi import HTTPException
from models.schemas import RegisterRequest, LoginRequest, TokenResponse


TOKEN_TTL = 60 * 60 * 24 * 7  # 7 days


def _hash_password(password: str) -> str:
    """SHA-256 + salt. For production, use bcrypt."""
    salt = secrets.token_hex(16)
    h = hashlib.sha256(f"{salt}{password}".encode()).hexdigest()
    return f"{salt}:{h}"


def _verify_password(password: str, stored: str) -> bool:
    parts = stored.split(":")
    if len(parts) != 2:
        return False
    salt, h = parts
    return hashlib.sha256(f"{salt}{password}".encode()).hexdigest() == h


class AuthService:
    def __init__(self, db):
        self.db = db

    async def register(self, body: RegisterRequest, ip: Optional[str] = None) -> TokenResponse:
        # Check duplicates
        async with self.db.execute(
            "SELECT id FROM users WHERE username=? OR email=?", (body.username, body.email)
        ) as cur:
            if await cur.fetchone():
                raise HTTPException(409, "Username or email already taken")

        user_id = str(uuid.uuid4())
        now = time.time()
        pw_hash = _hash_password(body.password)

        await self.db.execute(
            "INSERT INTO users (id,username,email,password_hash,role,created_at) VALUES (?,?,?,?,?,?)",
            (user_id, body.username, body.email, pw_hash, "user", now),
        )
        await self.db.commit()

        token = await self._create_token(user_id)
        await self._audit(user_id, "user_registered", f"New user: {body.username}", ip)
        return TokenResponse(
            access_token=token,
            user_id=user_id,
            username=body.username,
            role="user",
            expires_at=now + TOKEN_TTL,
        )

    async def login(self, body: LoginRequest, ip: Optional[str] = None) -> TokenResponse:
        async with self.db.execute(
            "SELECT * FROM users WHERE username=?", (body.username,)
        ) as cur:
            user = await cur.fetchone()

        if not user or not _verify_password(body.password, user["password_hash"]):
            raise HTTPException(401, "Invalid credentials")

        now = time.time()
        await self.db.execute("UPDATE users SET last_login=? WHERE id=?", (now, user["id"]))
        await self.db.commit()

        token = await self._create_token(user["id"])
        await self._audit(user["id"], "user_login", f"Login from {ip}", ip)
        return TokenResponse(
            access_token=token,
            user_id=user["id"],
            username=user["username"],
            role=user["role"],
            expires_at=now + TOKEN_TTL,
        )

    async def revoke_token(self, token: str):
        await self.db.execute("UPDATE auth_tokens SET revoked=1 WHERE token=?", (token,))
        await self.db.commit()

    async def get_user_from_token(self, token: str):
        now = time.time()
        async with self.db.execute(
            """SELECT u.* FROM users u
               JOIN auth_tokens t ON t.user_id=u.id
               WHERE t.token=? AND t.revoked=0 AND t.expires_at>?""",
            (token, now),
        ) as cur:
            return await cur.fetchone()

    # ── Helpers ───────────────────────────────────────────────────────────────

    async def _create_token(self, user_id: str) -> str:
        token = secrets.token_urlsafe(48)
        now = time.time()
        await self.db.execute(
            "INSERT INTO auth_tokens (token,user_id,created_at,expires_at) VALUES (?,?,?,?)",
            (token, user_id, now, now + TOKEN_TTL),
        )
        await self.db.commit()
        return token

    async def _audit(self, user_id: str, action: str, detail: str, ip: Optional[str]):
        entry_id = str(uuid.uuid4())
        await self.db.execute(
            "INSERT INTO audit_log (id,user_id,action,label,detail,severity,ip_address,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (entry_id, user_id, action, action.replace("_", " ").title(), detail, "info", ip, time.time()),
        )
        await self.db.commit()
