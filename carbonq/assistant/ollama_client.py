"""
CarbonQ Local AI Reasoning Adapter with AST/Regex Guardrail and Circuit Breaker
Interfaces with local Ollama daemon (qwen2.5:7b / llama3.2:3b) with 3.5s timeout.
Target Standard: Enterprise ESG Audit Compliance.
"""

import json
import time

import httpx

from carbonq.assistant.circuit_breaker import generate_fallback_explanation
from carbonq.assistant.guardrail_verifier import (
    extract_numbers_from_json,
    verify_numerical_faithfulness,
)
from carbonq.assistant.system_prompt import AUDITOR_SYSTEM_PROMPT
from carbonq.core.config import Settings
from carbonq.schemas.contracts import AssistantChatResponse, ImmutableCarbonComputationContract

# Fresh read at import so importlib.reload() picks up env overrides
# (containerized deployments set OLLAMA_BASE_URL per environment).
_settings = Settings()
OLLAMA_BASE_URL = _settings.OLLAMA_BASE_URL
DEFAULT_MODEL = _settings.OLLAMA_MODEL
MAX_TIMEOUT_SECONDS = 3.5


def _mock_ollama_enabled() -> bool:
    """OLLAMA_ENABLED=false routes the auditor straight to the deterministic
    explanation path. Explicit offline mode for tests/development only —
    production must run with OLLAMA_ENABLED=true.

    Reads a fresh Settings each call so tests can toggle via environment.
    """
    from carbonq.core.config import Settings

    return not Settings().OLLAMA_ENABLED


class GuardrailedAssistantService:
    def __init__(
        self,
        base_url: str = OLLAMA_BASE_URL,
        model: str = DEFAULT_MODEL,
        timeout: float = MAX_TIMEOUT_SECONDS,
    ):
        self.base_url = base_url
        self.model = model
        self.timeout = timeout

    async def chat_explain(
        self, contract: ImmutableCarbonComputationContract, user_message: str
    ) -> AssistantChatResponse:
        """
        Executes guardrailed reasoning call through Ollama with AST/Regex verification
        and deterministic circuit breaker fallback.
        """
        t0 = time.time()
        contract_dict = contract.model_dump()
        contract_json_str = json.dumps(contract_dict, indent=2)

        prompt = AUDITOR_SYSTEM_PROMPT.format(
            injected_contract_json=contract_json_str, user_message=user_message
        )

        valid_grounded_numbers = sorted(list(extract_numbers_from_json(contract_dict)))
        grounded_sample = valid_grounded_numbers[:10]

        # 1. Attempt call to local Ollama
        raw_response_text = None
        ollama_failed = False

        if _mock_ollama_enabled():
            # Explicit offline mode: skip the network call entirely.
            ollama_failed = True
        else:
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    res = await client.post(
                        f"{self.base_url}/api/generate",
                        json={
                            "model": self.model,
                            "prompt": prompt,
                            "stream": False,
                            "options": {
                                "temperature": 0.1,  # Low temperature for factual compliance
                                "num_predict": 256,
                            },
                        },
                    )
                    if res.status_code == 200:
                        data = res.json()
                        raw_response_text = data.get("response", "").strip()
                    else:
                        ollama_failed = True
            except Exception:
                # Unreachable daemon, timeout, or transport failure.
                ollama_failed = True

        elapsed = round(time.time() - t0, 3)

        # 2. If Ollama was unreachable, timed out, or crashed -> engage Circuit Breaker
        if ollama_failed or not raw_response_text:
            fallback_text = generate_fallback_explanation(contract)
            return AssistantChatResponse(
                response_text=fallback_text,
                guardrail_status="fallback_engaged",
                latency_seconds=elapsed,
                fallback_engaged=True,
                verified_numbers_count=len(valid_grounded_numbers),
                grounded_numbers_sample=grounded_sample,
            )

        # 3. Pass through AST / Regex Numerical Guardrail Verifier
        is_valid, violations, emitted_nums = verify_numerical_faithfulness(
            llm_output=raw_response_text, context_dict=contract_dict, tolerance=0.05
        )

        if not is_valid:
            # Hallucination detected! Intercept and suppress output
            from carbonq.core.metrics import metrics_collector

            metrics_collector.record_assistant_block()
            fallback_text = generate_fallback_explanation(contract)
            return AssistantChatResponse(
                response_text=fallback_text,
                guardrail_status="failed_hallucination_detected",
                latency_seconds=elapsed,
                fallback_engaged=True,
                verified_numbers_count=len(emitted_nums),
                grounded_numbers_sample=grounded_sample,
            )

        # 4. Verified zero-hallucination response delivered to user
        return AssistantChatResponse(
            response_text=raw_response_text,
            guardrail_status="passed",
            latency_seconds=elapsed,
            fallback_engaged=False,
            verified_numbers_count=len(emitted_nums),
            grounded_numbers_sample=grounded_sample,
        )
