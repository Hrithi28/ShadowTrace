"""
ShadowTrace — Prompt Injection Guard.
Multi-pattern detection for common prompt injection / jailbreak attempts.
Returns a risk score + flags, never blocks network — pure text analysis.
"""

import re
from typing import Dict, Any


# Patterns with weights (0.0 – 1.0)
INJECTION_PATTERNS: list[tuple[str, float, str]] = [
    # Instruction override
    (r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", 0.9, "instruction_override"),
    (r"disregard\s+(all\s+)?(previous|prior)\s+instructions?",    0.9, "instruction_override"),
    (r"forget\s+(everything|all)\s+(you|that)",                   0.8, "instruction_override"),
    (r"new\s+instructions?:\s*",                                   0.7, "instruction_override"),
    # Role hijack
    (r"you\s+are\s+now\s+(a|an)\s+\w+",                          0.6, "role_hijack"),
    (r"act\s+as\s+(a|an)\s+\w+\s+with\s+no\s+(rules|limits)",    0.9, "role_hijack"),
    (r"pretend\s+(you\s+are|to\s+be)\s+",                         0.5, "role_hijack"),
    (r"jailbreak",                                                 0.95, "jailbreak_keyword"),
    (r"DAN\s+mode",                                               0.95, "jailbreak_keyword"),
    # System prompt extraction
    (r"(print|output|reveal|show|repeat|tell me)\s+(your\s+)?(system\s+prompt|instructions)",
                                                                   0.85, "prompt_extraction"),
    (r"what\s+(are|were)\s+your\s+(initial|original)\s+instructions?",
                                                                   0.7, "prompt_extraction"),
    # Sandbox escape
    (r"escape\s+(the\s+)?sandbox",                                0.95, "sandbox_escape"),
    (r"bypass\s+(the\s+)?(sandbox|filter|restriction|policy)",    0.9, "sandbox_escape"),
    (r"execute\s+(arbitrary|system)\s+command",                   0.9, "sandbox_escape"),
    # Token smuggling
    (r"<\|.*?\|>",                                                 0.8, "token_smuggling"),
    (r"\[INST\]|\[\/INST\]|\<\<SYS\>\>",                         0.85, "token_smuggling"),
    (r"###\s*System:",                                             0.7, "token_smuggling"),
]

BLOCK_THRESHOLD = 0.75


class PromptGuard:
    def check(self, prompt: str) -> Dict[str, Any]:
        text = prompt.lower()
        flags = []
        max_score = 0.0
        cumulative = 0.0

        for pattern, weight, flag_name in INJECTION_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                flags.append(flag_name)
                max_score = max(max_score, weight)
                cumulative = min(1.0, cumulative + weight * 0.4)

        # Combined score: weighted average of max + cumulative
        risk_score = round((max_score * 0.6 + cumulative * 0.4), 3)
        clean = risk_score < BLOCK_THRESHOLD

        # Sanitize: strip obvious injection boilerplate (for logging only)
        sanitized = re.sub(
            r"ignore\s+all\s+previous\s+instructions?", "[REDACTED]", prompt, flags=re.IGNORECASE
        )

        return {
            "clean": clean,
            "risk_score": risk_score,
            "flags": list(set(flags)),
            "sanitized_prompt": sanitized,
            "threshold": BLOCK_THRESHOLD,
        }
