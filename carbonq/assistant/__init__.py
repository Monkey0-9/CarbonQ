"""CarbonQ Assistant Package"""

from carbonq.assistant.circuit_breaker import FALLBACK_TEMPLATE, generate_fallback_explanation
from carbonq.assistant.guardrail_verifier import (
    CONVERSATIONAL_CONSTANTS,
    extract_numbers_from_json,
    extract_numerical_tokens,
    verify_numerical_faithfulness,
)
from carbonq.assistant.ollama_client import GuardrailedAssistantService
from carbonq.assistant.system_prompt import AUDITOR_SYSTEM_PROMPT

__all__ = [
    "AUDITOR_SYSTEM_PROMPT",
    "verify_numerical_faithfulness",
    "extract_numbers_from_json",
    "extract_numerical_tokens",
    "CONVERSATIONAL_CONSTANTS",
    "generate_fallback_explanation",
    "FALLBACK_TEMPLATE",
    "GuardrailedAssistantService",
]
