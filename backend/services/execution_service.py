"""
ShadowTrace — Execution Service.
The core of ShadowTrace: orchestrates LLM calls, tool sandboxing,
prompt injection detection, and audit logging. Streams events as NDJSON.
"""

import asyncio
import json
import time
import uuid
from typing import AsyncGenerator, Optional

import httpx
from fastapi import HTTPException

from models.schemas import ExecuteRequest
from services.prompt_guard import PromptGuard
from services.sandbox import Sandbox


ANTHROPIC_API = "https://api.anthropic.com/v1/messages"

AGENT_SYSTEM_PROMPTS = {
    "analyst": (
        "You are a research-focused AI analyst running inside ShadowTrace, a sandboxed "
        "execution environment. Your actions are fully logged and audited. Synthesize "
        "information clearly and flag uncertainty. Be transparent about what you're doing."
    ),
    "coder": (
        "You are a code generation agent in ShadowTrace. Write clean, well-commented code. "
        "Be precise. Acknowledge the sandbox limitations. All actions are logged."
    ),
    "critic": (
        "You are a critical evaluation agent in ShadowTrace. Red-team ideas, stress-test "
        "assumptions, and be direct about weaknesses. All actions are logged and audited."
    ),
}

WEB_SEARCH_TOOL = {
    "type": "web_search_20250305",
    "name": "web_search",
}


class ExecutionService:
    def __init__(self, db, user_id: str):
        self.db = db
        self.user_id = user_id
        self.guard = PromptGuard()
        self.sandbox = Sandbox(db, user_id)

    async def execute(
        self, req: ExecuteRequest, ip: Optional[str] = None
    ) -> AsyncGenerator[dict, None]:
        """
        Main execution flow. Yields NDJSON audit events throughout:
          {type: "audit",   ...}  — audit log entry (also written to DB)
          {type: "message", ...}  — assistant text chunk
          {type: "tool",    ...}  — tool invocation
          {type: "done",    ...}  — execution complete
          {type: "error",   ...}  — fatal error
        """
        exec_id = str(uuid.uuid4())
        now = time.time()

        # ── 1. Prompt injection check ─────────────────────────────────────
        check = self.guard.check(req.prompt)
        audit_ev = await self._audit(
            exec_id=exec_id,
            session_id=req.session_id,
            action="prompt_check",
            label="Prompt injection scan",
            detail=f"Risk score: {check['risk_score']:.2f} | Flags: {', '.join(check['flags']) or 'none'}",
            severity="warning" if not check["clean"] else "info",
            meta=check,
        )
        yield {"type": "audit", **audit_ev}

        if not check["clean"]:
            ev = await self._audit(
                exec_id=exec_id, session_id=req.session_id,
                action="prompt_inject_blocked",
                label="Prompt injection BLOCKED",
                detail=f"Flags: {', '.join(check['flags'])}",
                severity="critical", meta=check,
            )
            yield {"type": "audit", **ev}
            yield {"type": "error", "message": "Prompt blocked: injection pattern detected", "flags": check["flags"]}
            return

        # ── 2. Save execution record ──────────────────────────────────────
        sys_prompt = req.system_prompt or AGENT_SYSTEM_PROMPTS.get(req.agent.value, "")
        await self._save_execution(exec_id, req, sys_prompt, now)

        ev = await self._audit(
            exec_id=exec_id, session_id=req.session_id,
            action="llm_call",
            label="LLM call initiated",
            detail=f"Model: {req.model} | Temp: {req.temperature} | MaxTok: {req.max_tokens} | Agent: {req.agent.value}",
            severity="info",
            meta={"model": req.model, "temperature": req.temperature, "max_tokens": req.max_tokens},
        )
        yield {"type": "audit", **ev}

        # ── 3. Build message history from DB ─────────────────────────────
        history = await self._load_history(req.session_id)

        # Save user message
        await self._save_message(req.session_id, "user", req.prompt, "text")
        history.append({"role": "user", "content": req.prompt})

        # ── 4. LLM call (with potential tool loop) ────────────────────────
        t0 = time.time()
        try:
            async for event in self._llm_loop(
                exec_id=exec_id,
                session_id=req.session_id,
                messages=history,
                system=sys_prompt,
                model=req.model,
                temperature=req.temperature,
                max_tokens=req.max_tokens,
                t0=t0,
            ):
                yield event
        except Exception as e:
            lat = int((time.time() - t0) * 1000)
            await self._update_execution(exec_id, status="error", error=str(e), latency_ms=lat)
            ev = await self._audit(
                exec_id=exec_id, session_id=req.session_id,
                action="error", label="Execution error",
                detail=str(e), severity="error",
            )
            yield {"type": "audit", **ev}
            yield {"type": "error", "message": str(e)}
            return

        yield {"type": "done", "execution_id": exec_id}

    # ── LLM loop ─────────────────────────────────────────────────────────────

    async def _llm_loop(
        self, exec_id, session_id, messages, system, model, temperature, max_tokens, t0
    ) -> AsyncGenerator[dict, None]:
        """
        Handles the agentic tool-call loop: calls Claude, processes tool_use blocks,
        feeds results back, and loops until stop_reason != 'tool_use'.
        """
        import os
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not set in environment")

        loop_count = 0
        total_in = 0
        total_out = 0

        while loop_count < 8:  # safety limit
            loop_count += 1

            payload = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "system": system,
                "tools": [WEB_SEARCH_TOOL],
                "messages": messages,
            }

            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(
                    ANTHROPIC_API,
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    content=json.dumps(payload),
                )

            lat = int((time.time() - t0) * 1000)

            if resp.status_code != 200:
                raise RuntimeError(f"Anthropic API error {resp.status_code}: {resp.text[:400]}")

            data = resp.json()
            in_tok = data.get("usage", {}).get("input_tokens", 0)
            out_tok = data.get("usage", {}).get("output_tokens", 0)
            total_in += in_tok
            total_out += out_tok
            stop = data.get("stop_reason", "")

            ev = await self._audit(
                exec_id=exec_id, session_id=session_id,
                action="model_response",
                label=f"Model response (loop {loop_count})",
                detail=f"Stop: {stop} | Blocks: {len(data.get('content', []))}",
                severity="info",
                meta={"tokens_in": in_tok, "tokens_out": out_tok, "latency_ms": lat, "model": model, "stop_reason": stop},
            )
            yield {"type": "audit", **ev}

            # Process content blocks
            tool_use_blocks = []
            for block in data.get("content", []):
                if block["type"] == "text":
                    await self._save_message(session_id, "assistant", block["text"], "text", out_tok)
                    yield {"type": "message", "role": "assistant", "content": block["text"], "tokens": out_tok}

                elif block["type"] == "tool_use":
                    tool_use_blocks.append(block)
                    tc_id = str(uuid.uuid4())
                    tool_allowed, block_reason = await self.sandbox.check_policy(block["name"])

                    ev = await self._audit(
                        exec_id=exec_id, session_id=session_id,
                        action="tool_call" if tool_allowed else "tool_blocked",
                        label=f"Tool: {block['name']}",
                        detail=json.dumps(block.get("input", {}))[:400],
                        severity="info" if tool_allowed else "warning",
                        meta={"tool": block["name"], "tool_use_id": block["id"], "blocked": not tool_allowed},
                    )
                    yield {"type": "audit", **ev}
                    yield {
                        "type": "tool",
                        "tool_name": block["name"],
                        "tool_use_id": block["id"],
                        "input": block.get("input", {}),
                        "blocked": not tool_allowed,
                    }

                    await self._save_tool_call(
                        tc_id, exec_id, block["name"], block["id"],
                        json.dumps(block.get("input", {})),
                        blocked=not tool_allowed,
                    )

            if stop != "tool_use" or not tool_use_blocks:
                await self._update_execution(
                    exec_id, status="completed",
                    input_tokens=total_in, output_tokens=total_out,
                    latency_ms=lat, stop_reason=stop,
                )
                break

            # Build tool results and continue
            messages.append({"role": "assistant", "content": data["content"]})
            tool_results = []
            for tb in tool_use_blocks:
                allowed, reason = await self.sandbox.check_policy(tb["name"])
                if allowed:
                    result = await self.sandbox.execute_tool(tb["name"], tb.get("input", {}))
                else:
                    result = f"[ShadowTrace] Tool '{tb['name']}' is blocked by sandbox policy: {reason}"

                await self._update_tool_call(tb["id"], json.dumps(result)[:2000], "completed" if allowed else "blocked")

                ev = await self._audit(
                    exec_id=exec_id, session_id=session_id,
                    action="tool_result",
                    label=f"Tool result: {tb['name']}",
                    detail=str(result)[:300],
                    severity="info",
                    meta={"tool": tb["name"]},
                )
                yield {"type": "audit", **ev}
                yield {"type": "tool_result", "tool_name": tb["name"], "result": result}

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tb["id"],
                    "content": str(result),
                })

            messages.append({"role": "user", "content": tool_results})

    # ── DB helpers ────────────────────────────────────────────────────────────

    async def _load_history(self, session_id: str) -> list:
        async with self.db.execute(
            "SELECT role, content, block_type FROM messages WHERE session_id=? ORDER BY created_at",
            (session_id,),
        ) as cur:
            rows = await cur.fetchall()
        msgs = []
        for r in rows:
            if r["block_type"] == "text":
                msgs.append({"role": r["role"], "content": r["content"]})
        return msgs

    async def _save_message(self, session_id, role, content, block_type, tokens=0):
        msg_id = str(uuid.uuid4())
        await self.db.execute(
            "INSERT INTO messages (id,session_id,role,content,block_type,tokens,created_at) VALUES (?,?,?,?,?,?,?)",
            (msg_id, session_id, role, content, block_type, tokens, time.time()),
        )
        await self.db.execute(
            "UPDATE sessions SET message_count=message_count+1, total_tokens=total_tokens+?, updated_at=? WHERE id=?",
            (tokens, time.time(), session_id),
        )
        await self.db.commit()

    async def _save_execution(self, exec_id, req: ExecuteRequest, sys_prompt, now):
        await self.db.execute(
            """INSERT INTO executions
               (id,session_id,user_id,model,temperature,max_tokens,system_prompt,status,created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (exec_id, req.session_id, self.user_id, req.model, req.temperature,
             req.max_tokens, sys_prompt, "running", now),
        )
        await self.db.commit()

    async def _update_execution(self, exec_id, status, input_tokens=0, output_tokens=0,
                                 latency_ms=None, stop_reason=None, error=None):
        await self.db.execute(
            """UPDATE executions SET status=?,input_tokens=?,output_tokens=?,
               latency_ms=?,stop_reason=?,error=?,finished_at=? WHERE id=?""",
            (status, input_tokens, output_tokens, latency_ms, stop_reason, error, time.time(), exec_id),
        )
        await self.db.commit()

    async def _save_tool_call(self, tc_id, exec_id, tool_name, tool_use_id, input_json, blocked):
        await self.db.execute(
            """INSERT INTO tool_calls (id,execution_id,tool_name,tool_use_id,input_json,
               status,sandbox_blocked,created_at) VALUES (?,?,?,?,?,?,?,?)""",
            (tc_id, exec_id, tool_name, tool_use_id, input_json,
             "blocked" if blocked else "pending", int(blocked), time.time()),
        )
        await self.db.commit()

    async def _update_tool_call(self, tool_use_id, result_json, status):
        await self.db.execute(
            "UPDATE tool_calls SET result_json=?,status=?,finished_at=? WHERE tool_use_id=?",
            (result_json, status, time.time(), tool_use_id),
        )
        await self.db.commit()

    async def _audit(self, exec_id, session_id, action, label, detail="", severity="info", meta=None):
        entry_id = str(uuid.uuid4())
        now = time.time()
        meta_json = json.dumps(meta) if meta else None
        await self.db.execute(
            """INSERT INTO audit_log
               (id,user_id,session_id,execution_id,action,label,detail,severity,metadata,created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (entry_id, self.user_id, session_id, exec_id, action, label, detail, severity, meta_json, now),
        )
        await self.db.commit()
        return {
            "id": entry_id, "action": action, "label": label,
            "detail": detail, "severity": severity,
            "meta": meta or {}, "created_at": now,
        }

    async def get_execution(self, exec_id: str):
        async with self.db.execute(
            "SELECT * FROM executions WHERE id=? AND user_id=?", (exec_id, self.user_id)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            return None
        result = dict(row)
        async with self.db.execute(
            "SELECT * FROM messages WHERE session_id=? ORDER BY created_at", (result["session_id"],)
        ) as cur:
            result["messages"] = [dict(r) for r in await cur.fetchall()]
        async with self.db.execute(
            "SELECT * FROM tool_calls WHERE execution_id=? ORDER BY created_at", (exec_id,)
        ) as cur:
            result["tool_calls"] = [dict(r) for r in await cur.fetchall()]
        return result

    async def list_by_session(self, session_id: str):
        async with self.db.execute(
            "SELECT * FROM executions WHERE session_id=? AND user_id=? ORDER BY created_at DESC LIMIT 50",
            (session_id, self.user_id),
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]
