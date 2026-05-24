"""
ShadowTrace — Audit Log router.
GET  /api/audit              → paginated audit log (filtered)
GET  /api/audit/stats        → aggregate stats
GET  /api/audit/export       → CSV export
DELETE /api/audit/{id}       → soft-delete single entry (admin only)
"""

from fastapi import APIRouter, Depends, Query, HTTPException, Request
from fastapi.responses import StreamingResponse
from database import get_db
from models.schemas import AuditEntry
from services.auth_service import AuthService
from services.audit_service import AuditService
import csv, io, json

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


@router.get("/")
async def list_audit(
    request: Request,
    session_id: str | None = Query(None),
    execution_id: str | None = Query(None),
    action: str | None = Query(None),
    severity: str | None = Query(None),
    limit: int = Query(100, le=500),
    offset: int = Query(0),
    db=Depends(get_db),
):
    user = await _require_user(request, db)
    svc = AuditService(db)
    return await svc.list_entries(
        user_id=dict(user)["id"],
        session_id=session_id,
        execution_id=execution_id,
        action=action,
        severity=severity,
        limit=limit,
        offset=offset,
    )


@router.get("/stats")
async def audit_stats(
    request: Request,
    session_id: str | None = Query(None),
    db=Depends(get_db),
):
    user = await _require_user(request, db)
    svc = AuditService(db)
    return await svc.get_stats(user_id=dict(user)["id"], session_id=session_id)


@router.get("/export")
async def export_audit(
    request: Request,
    session_id: str | None = Query(None),
    fmt: str = Query("csv"),
    db=Depends(get_db),
):
    """Export audit log as CSV or NDJSON."""
    user = await _require_user(request, db)
    svc = AuditService(db)
    entries = await svc.list_entries(
        user_id=dict(user)["id"],
        session_id=session_id,
        limit=5000,
        offset=0,
    )

    if fmt == "json":
        content = "\n".join(json.dumps(e) for e in entries)
        return StreamingResponse(
            iter([content]),
            media_type="application/x-ndjson",
            headers={"Content-Disposition": "attachment; filename=shadowtrace_audit.ndjson"},
        )

    # CSV
    output = io.StringIO()
    if entries:
        writer = csv.DictWriter(output, fieldnames=entries[0].keys())
        writer.writeheader()
        writer.writerows(entries)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=shadowtrace_audit.csv"},
    )


@router.delete("/{entry_id}")
async def delete_audit_entry(entry_id: str, request: Request, db=Depends(get_db)):
    user = await _require_user(request, db)
    if dict(user)["role"] != "admin":
        raise HTTPException(403, "Admin only")
    svc = AuditService(db)
    await svc.delete_entry(entry_id)
    return {"ok": True}
