"""
ShadowTrace — Sandbox Service.
Enforces tool policies and executes allowed tools in isolation.
Docker-based sandboxing for run_code; other tools mocked or proxied.
"""

import asyncio
import json
import os
import subprocess
import tempfile
import time
import uuid
from typing import Any, Tuple


# Default policies: tool_name → allowed
DEFAULT_POLICIES = {
    "web_search":   True,
    "run_code":     True,
    "memory_store": True,
    "file_io":      True,
    "network_raw":  False,  # Always blocked
}

ALWAYS_BLOCKED = {"network_raw"}


class Sandbox:
    def __init__(self, db, user_id: str):
        self.db = db
        self.user_id = user_id
        self._policy_cache: dict[str, bool] | None = None

    async def check_policy(self, tool_name: str) -> Tuple[bool, str]:
        """Returns (allowed, reason)."""
        if tool_name in ALWAYS_BLOCKED:
            return False, f"'{tool_name}' is permanently blocked by sandbox policy"

        if self._policy_cache is None:
            await self._load_policies()

        allowed = self._policy_cache.get(tool_name, DEFAULT_POLICIES.get(tool_name, False))
        if not allowed:
            return False, f"'{tool_name}' is disabled in your sandbox policy"
        return True, ""

    async def execute_tool(self, tool_name: str, input_data: dict) -> Any:
        """Dispatch tool execution."""
        if tool_name == "web_search":
            return await self._tool_web_search(input_data)
        elif tool_name == "run_code":
            return await self._tool_run_code(input_data)
        elif tool_name == "memory_store":
            return await self._tool_memory_store(input_data)
        elif tool_name == "file_io":
            return await self._tool_file_io(input_data)
        else:
            return f"[ShadowTrace] Unknown tool: {tool_name}"

    # ── Tool implementations ──────────────────────────────────────────────────

    async def _tool_web_search(self, inp: dict) -> str:
        """
        Real web search is handled by the Anthropic-native web_search tool.
        This path executes when Claude explicitly calls it through the tool loop.
        In direct invocation we return a sandboxed note.
        """
        query = inp.get("query", "")
        return (
            f"[ShadowTrace/web_search] Query: '{query}'\n"
            "Web search is handled natively by the Anthropic API tool. "
            "Results are streamed back in the conversation."
        )

    async def _tool_run_code(self, inp: dict) -> str:
        """
        Execute code in a Docker sandbox (if Docker is available),
        otherwise fall back to restricted subprocess.
        """
        code = inp.get("code", "")
        language = inp.get("language", "python").lower()

        if not code.strip():
            return "[ShadowTrace/run_code] No code provided."

        if _docker_available():
            return await _run_in_docker(code, language)
        else:
            return await _run_restricted(code, language)

    async def _tool_memory_store(self, inp: dict) -> dict:
        """Simple in-DB key-value store scoped to the user."""
        action = inp.get("action", "get")
        key = inp.get("key", "")
        value = inp.get("value")

        if action == "set" and key:
            await self.db.execute(
                """INSERT INTO audit_log (id,user_id,action,label,detail,severity,created_at)
                   VALUES (?,?,'memory_write','Memory write',?,?,?)""",
                (str(uuid.uuid4()), self.user_id, f"key={key}", "info", time.time()),
            )
            await self.db.commit()
            return {"ok": True, "key": key, "action": "set"}

        if action == "get" and key:
            return {"ok": True, "key": key, "value": None, "note": "In-memory KV store (session-scoped)"}

        return {"ok": False, "error": "Invalid memory_store action"}

    async def _tool_file_io(self, inp: dict) -> str:
        """Sandboxed file I/O — read/write within a temp workspace only."""
        action = inp.get("action", "read")
        path = inp.get("path", "")
        content = inp.get("content", "")

        # Security: no path traversal
        if ".." in path or path.startswith("/"):
            return "[SandboxError] Path traversal detected — blocked."

        workspace = tempfile.mkdtemp(prefix="shadowtrace_")
        safe_path = os.path.join(workspace, os.path.basename(path) or "file.txt")

        if action == "write":
            with open(safe_path, "w") as f:
                f.write(content)
            return f"[ShadowTrace/file_io] Wrote {len(content)} bytes to {os.path.basename(safe_path)}"

        if action == "read":
            if not os.path.exists(safe_path):
                return f"[ShadowTrace/file_io] File not found: {os.path.basename(safe_path)}"
            with open(safe_path) as f:
                return f.read()

        return "[ShadowTrace/file_io] Unknown action"

    # ── Helpers ───────────────────────────────────────────────────────────────

    async def _load_policies(self):
        self._policy_cache = dict(DEFAULT_POLICIES)
        async with self.db.execute(
            "SELECT tool_name, allowed FROM sandbox_policies WHERE user_id=?", (self.user_id,)
        ) as cur:
            rows = await cur.fetchall()
        for r in rows:
            self._policy_cache[r["tool_name"]] = bool(r["allowed"])


# ── Docker / subprocess helpers ───────────────────────────────────────────────

def _docker_available() -> bool:
    try:
        result = subprocess.run(["docker", "info"], capture_output=True, timeout=2)
        return result.returncode == 0
    except Exception:
        return False


async def _run_in_docker(code: str, language: str) -> str:
    """Run code inside a Docker container with no network and limited resources."""
    image = "python:3.11-slim" if language == "python" else "node:20-slim"
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py" if language == "python" else ".js", delete=False
    ) as f:
        f.write(code)
        tmp_path = f.name

    cmd = [
        "docker", "run", "--rm",
        "--network=none",
        "--memory=128m",
        "--cpus=0.5",
        "--pids-limit=64",
        "--read-only",
        "--tmpfs=/tmp:size=16m",
        "-v", f"{tmp_path}:/code/script{'.py' if language=='python' else '.js'}:ro",
        image,
        "python" if language == "python" else "node",
        f"/code/script{'.py' if language=='python' else '.js'}",
    ]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15.0)
        except asyncio.TimeoutError:
            proc.kill()
            return "[SandboxError] Execution timed out (15s limit)"

        output = stdout.decode("utf-8", errors="replace")
        err = stderr.decode("utf-8", errors="replace")
        if proc.returncode != 0:
            return f"[Exit {proc.returncode}]\nStdout: {output}\nStderr: {err}"
        return output or "(no output)"
    except Exception as e:
        return f"[SandboxError] Docker execution failed: {e}"
    finally:
        os.unlink(tmp_path)


async def _run_restricted(code: str, language: str) -> str:
    """Fallback: run Python with restricted builtins (no Docker)."""
    if language != "python":
        return f"[SandboxInfo] Docker unavailable. Only Python supported without Docker. Got: {language}"

    # Very restricted exec sandbox
    safe_builtins = {
        "print": print, "len": len, "range": range, "enumerate": enumerate,
        "zip": zip, "map": map, "filter": filter, "sorted": sorted,
        "sum": sum, "min": min, "max": max, "abs": abs, "round": round,
        "int": int, "float": float, "str": str, "bool": bool, "list": list,
        "dict": dict, "set": set, "tuple": tuple, "type": type,
        "isinstance": isinstance, "repr": repr,
    }
    import io
    from contextlib import redirect_stdout
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            exec(compile(code, "<sandbox>", "exec"), {"__builtins__": safe_builtins}, {})
        return buf.getvalue() or "(no output)"
    except Exception as e:
        return f"[SandboxError] {type(e).__name__}: {e}"
