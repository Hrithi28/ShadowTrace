"""
ShadowTrace — Tool Service
"""

import time
import uuid


DEFAULT_POLICIES = {
    "web_search":   {"allowed": True,  "max_calls": 100, "require_approval": False},
    "run_code":     {"allowed": True,  "max_calls": 50,  "require_approval": False},
    "memory_store": {"allowed": True,  "max_calls": 200, "require_approval": False},
    "file_io":      {"allowed": True,  "max_calls": 50,  "require_approval": False},
    "network_raw":  {"allowed": False, "max_calls": 0,   "require_approval": False},
}


class ToolService:
    def __init__(self, db):
        self.db = db

    async def get_policies(self, user_id: str) -> list:
        async with self.db.execute(
            "SELECT * FROM sandbox_policies WHERE user_id=?", (user_id,)
        ) as cur:
            rows = {r["tool_name"]: dict(r) for r in await cur.fetchall()}

        result = []
        for tool_name, defaults in DEFAULT_POLICIES.items():
            if tool_name in rows:
                result.append(rows[tool_name])
            else:
                result.append({
                    "id": None, "user_id": user_id,
                    "tool_name": tool_name, **defaults,
                    "created_at": None,
                })
        return result

    async def update_policy(self, user_id: str, body) -> dict:
        if body.tool_name.value == "network_raw":
            return {"ok": False, "error": "network_raw cannot be enabled — permanently blocked"}

        async with self.db.execute(
            "SELECT id FROM sandbox_policies WHERE user_id=? AND tool_name=?",
            (user_id, body.tool_name.value),
        ) as cur:
            existing = await cur.fetchone()

        if existing:
            await self.db.execute(
                "UPDATE sandbox_policies SET allowed=?,max_calls=?,require_approval=? WHERE user_id=? AND tool_name=?",
                (int(body.allowed), body.max_calls, int(body.require_approval), user_id, body.tool_name.value),
            )
        else:
            await self.db.execute(
                """INSERT INTO sandbox_policies (id,user_id,tool_name,allowed,max_calls,require_approval,created_at)
                   VALUES (?,?,?,?,?,?,?)""",
                (str(uuid.uuid4()), user_id, body.tool_name.value, int(body.allowed),
                 body.max_calls, int(body.require_approval), time.time()),
            )
        await self.db.commit()
        return {"ok": True}

    async def recent_calls(self, user_id: str, limit: int) -> list:
        async with self.db.execute(
            """SELECT tc.* FROM tool_calls tc
               JOIN executions e ON e.id=tc.execution_id
               WHERE e.user_id=? ORDER BY tc.created_at DESC LIMIT ?""",
            (user_id, limit),
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def stats(self, user_id: str) -> dict:
        async with self.db.execute(
            """SELECT tool_name, COUNT(*) as calls, SUM(sandbox_blocked) as blocked
               FROM tool_calls tc JOIN executions e ON e.id=tc.execution_id
               WHERE e.user_id=? GROUP BY tool_name""",
            (user_id,),
        ) as cur:
            rows = await cur.fetchall()
        return {r["tool_name"]: {"calls": r["calls"], "blocked": r["blocked"]} for r in rows}
