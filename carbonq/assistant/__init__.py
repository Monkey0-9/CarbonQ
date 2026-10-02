"""CarbonQ Assistant Package"""
from carbonq.assistant.system_prompt import AUDITOR_SYSTEM_PROMPT
from carbonq.assistant.guardrail_verifier import (
    verify_numerical_faithfulness,
    extract_numbers_from_json,
    extract_numerical_tokens,
    CONVERSATIONAL_CONSTANTS
)
from carbonq.assistant.circuit_breaker import generate_fallback_explanation, FALLBACK_TEMPLATE
from carbonq.assistant.ollama_client import GuardrailedAssistantService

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
