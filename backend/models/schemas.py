"""
ShadowTrace — Pydantic models (request/response schemas).
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Any, Dict
from enum import Enum


# ── Enums ─────────────────────────────────────────────────────────────────────

class AgentType(str, Enum):
    analyst = "analyst"
    coder   = "coder"
    critic  = "critic"

class Severity(str, Enum):
    debug   = "debug"
    info    = "info"
    warning = "warning"
    error   = "error"
    critical = "critical"

class ToolName(str, Enum):
    web_search   = "web_search"
    run_code     = "run_code"
    memory_store = "memory_store"
    file_io      = "file_io"
    network_raw  = "network_raw"


# ── Auth ──────────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    email: EmailStr
    password: str = Field(..., min_length=8)

class LoginRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    username: str
    role: str
    expires_at: float

class UserOut(BaseModel):
    id: str
    username: str
    email: str
    role: str
    created_at: float
    last_login: Optional[float]


# ── Sessions ──────────────────────────────────────────────────────────────────

class SessionCreate(BaseModel):
    agent: AgentType = AgentType.analyst
    title: Optional[str] = None

class SessionOut(BaseModel):
    id: str
    thread_id: str
    agent: str
    title: Optional[str]
    created_at: float
    updated_at: float
    message_count: int
    total_tokens: int


# ── Executions ────────────────────────────────────────────────────────────────

class ExecuteRequest(BaseModel):
    session_id: str
    prompt: str = Field(..., min_length=1, max_length=8000)
    system_prompt: Optional[str] = None
    model: str = "claude-sonnet-4-20250514"
    temperature: float = Field(default=0.7, ge=0.0, le=1.0)
    max_tokens: int = Field(default=1024, ge=64, le=4096)
    agent: AgentType = AgentType.analyst

class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    block_type: str
    tokens: int
    created_at: float

class ExecutionOut(BaseModel):
    id: str
    session_id: str
    model: str
    temperature: float
    max_tokens: int
    input_tokens: int
    output_tokens: int
    latency_ms: Optional[int]
    stop_reason: Optional[str]
    status: str
    error: Optional[str]
    created_at: float
    finished_at: Optional[float]
    messages: List[MessageOut] = []
    tool_calls: List[Dict[str, Any]] = []


# ── Audit ─────────────────────────────────────────────────────────────────────

class AuditEntry(BaseModel):
    id: str
    user_id: Optional[str]
    session_id: Optional[str]
    execution_id: Optional[str]
    action: str
    label: str
    detail: Optional[str]
    severity: str
    metadata: Optional[Dict[str, Any]]
    ip_address: Optional[str]
    created_at: float

class AuditFilter(BaseModel):
    session_id: Optional[str] = None
    execution_id: Optional[str] = None
    action: Optional[str] = None
    severity: Optional[str] = None
    limit: int = Field(default=100, le=500)
    offset: int = 0


# ── Tools ─────────────────────────────────────────────────────────────────────

class ToolCallOut(BaseModel):
    id: str
    execution_id: str
    tool_name: str
    tool_use_id: Optional[str]
    input_json: Optional[str]
    result_json: Optional[str]
    status: str
    sandbox_blocked: bool
    latency_ms: Optional[int]
    created_at: float
    finished_at: Optional[float]

class SandboxPolicyUpdate(BaseModel):
    tool_name: ToolName
    allowed: bool
    max_calls: int = Field(default=100, ge=0, le=1000)
    require_approval: bool = False


# ── Prompt Injection ──────────────────────────────────────────────────────────

class InjectionCheckResult(BaseModel):
    clean: bool
    risk_score: float
    flags: List[str]
    sanitized_prompt: str
