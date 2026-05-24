"""
ShadowTrace — Audit Service
"""

import json
import time
from typing import Optional


class AuditService:
    def __init__(self, db):
        self.db = db

    async def list_entries(
        self, user_id: str, session_id=None, execution_id=None,
        action=None, severity=None, limit=100, offset=0
    ) -> list:
        conditions = ["user_id=?"]
        params: list = [user_id]

        if session_id:
            conditions.append("session_id=?")
            params.append(session_id)
        if execution_id:
            conditions.append("execution_id=?")
            params.append(execution_id)
        if action:
            conditions.append("action=?")
            params.append(action)
        if severity:
            conditions.append("severity=?")
            params.append(severity)

        where = " AND ".join(conditions)
        params += [limit, offset]

        async with self.db.execute(
            f"SELECT * FROM audit_log WHERE {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            params,
        ) as cur:
            rows = await cur.fetchall()

        result = []
        for r in rows:
            d = dict(r)
            if d.get("metadata"):
                try:
                    d["metadata"] = json.loads(d["metadata"])
                except Exception:
                    pass
            result.append(d)
        return result

    async def get_stats(self, user_id: str, session_id: Optional[str] = None) -> dict:
        base = "SELECT COUNT(*) FROM audit_log WHERE user_id=?"
        params: list = [user_id]
        if session_id:
            base += " AND session_id=?"
            params.append(session_id)

        async with self.db.execute(base, params) as cur:
            total = (await cur.fetchone())[0]

        async with self.db.execute(
            base.replace("COUNT(*)", "COUNT(*)") + " AND severity='error'", params
        ) as cur:
            errors = (await cur.fetchone())[0]

        async with self.db.execute(
            base + " AND action='tool_blocked'", params
        ) as cur:
            blocked = (await cur.fetchone())[0]

        async with self.db.execute(
            base + " AND action='prompt_inject_blocked'", params
        ) as cur:
            injections = (await cur.fetchone())[0]

        return {
            "total": total,
            "errors": errors,
            "tool_blocked": blocked,
            "injections_blocked": injections,
        }

    async def delete_entry(self, entry_id: str):
        await self.db.execute("DELETE FROM audit_log WHERE id=?", (entry_id,))
        await self.db.commit()
