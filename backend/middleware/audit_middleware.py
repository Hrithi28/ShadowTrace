"""
ShadowTrace — Audit Middleware.
Logs every inbound HTTP request to the audit log.
"""

import time
import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        duration = int((time.time() - start) * 1000)

        # Skip health checks and static
        if request.url.path in ("/api/health", "/favicon.ico"):
            return response

        # Best-effort: attach to DB if available
        try:
            from database import DB_PATH
            import aiosqlite
            async with aiosqlite.connect(DB_PATH) as db:
                await db.execute(
                    """INSERT INTO audit_log
                       (id,action,label,detail,severity,ip_address,created_at)
                       VALUES (?,?,?,?,?,?,?)""",
                    (
                        str(uuid.uuid4()),
                        "http_request",
                        f"{request.method} {request.url.path}",
                        f"Status: {response.status_code} | {duration}ms",
                        "debug",
                        request.client.host if request.client else None,
                        time.time(),
                    ),
                )
                await db.commit()
        except Exception:
            pass

        return response
