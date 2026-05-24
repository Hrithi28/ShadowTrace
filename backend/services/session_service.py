"""
ShadowTrace — Session Service
"""

import time
import uuid
from typing import Optional


class SessionService:
    def __init__(self, db):
        self.db = db

    async def create(self, user_id: str, agent: str = "analyst", title: Optional[str] = None):
        sid = str(uuid.uuid4())
        thread_id = f"thread://{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:4]}"
        now = time.time()
        await self.db.execute(
            """INSERT INTO sessions (id,user_id,thread_id,agent,title,created_at,updated_at)
               VALUES (?,?,?,?,?,?,?)""",
            (sid, user_id, thread_id, agent, title, now, now),
        )
        await self.db.commit()
        return {
            "id": sid, "thread_id": thread_id, "agent": agent,
            "title": title, "created_at": now, "updated_at": now,
            "message_count": 0, "total_tokens": 0,
        }

    async def list_for_user(self, user_id: str) -> list:
        async with self.db.execute(
            "SELECT * FROM sessions WHERE user_id=? ORDER BY updated_at DESC",
            (user_id,),
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def get_with_messages(self, session_id: str, user_id: str):
        async with self.db.execute(
            "SELECT * FROM sessions WHERE id=? AND user_id=?", (session_id, user_id)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            return None
        result = dict(row)
        async with self.db.execute(
            "SELECT * FROM messages WHERE session_id=? ORDER BY created_at", (session_id,)
        ) as cur:
            result["messages"] = [dict(r) for r in await cur.fetchall()]
        return result

    async def delete(self, session_id: str, user_id: str):
        await self.db.execute(
            "DELETE FROM messages WHERE session_id=?", (session_id,)
        )
        await self.db.execute(
            "DELETE FROM sessions WHERE id=? AND user_id=?", (session_id, user_id)
        )
        await self.db.commit()
