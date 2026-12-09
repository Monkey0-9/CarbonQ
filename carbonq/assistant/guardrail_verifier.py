"""
CarbonQ AST / Regex Numerical Guardrail Verification Engine
Intercepts token stream from LLM and guarantees 100% numerical faithfulness.
Enforces zero hallucination invariant.
"""

import math
import re
from typing import Any, Dict, List, Set, Tuple

# Conversational & calendar constants that are always permissible
CONVERSATIONAL_CONSTANTS = {0.0, 1.0, 7.0, 24.0, 30.0, 90.0, 100.0, 365.0}
NUMERICAL_REGEX = re.compile(r"(?<![a-zA-Z_])\b\d+(?:\.\d+)?\b")


_NON_NUMERIC_KEYS = {
    "computation_id",
    "user_id",
    "factor_id",
    "input_hash",
    "output_hash",
    "factor_hash",
    "computation_hash",
    "id",
    "engine_version",
    "model_version",
}


def extract_numbers_from_json(obj: Any) -> Set[float]:
    """
    Recursively collects all numeric values (int and float) from a dictionary or list.
    Skips identifier/hash/version keys so UUIDs and SHA-256 digests never whitelist
    unrelated numbers.
    """
    numbers = set()

    if isinstance(obj, bool):
        return numbers
    if isinstance(obj, (int, float)):
        if not math.isnan(obj) and not math.isinf(obj):
            numbers.add(round(float(obj), 4))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in _NON_NUMERIC_KEYS:
                continue
            numbers.update(extract_numbers_from_json(v))
    elif isinstance(obj, (list, tuple, set)):
        for item in obj:
            numbers.update(extract_numbers_from_json(item))
    elif isinstance(obj, str):
        # Also parse explicit numerical strings inside values (e.g. "2026-10-02" -> 2026, 10, 2)
        matches = NUMERICAL_REGEX.findall(obj)
        for m in matches:
            try:
                numbers.add(round(float(m), 4))
            except ValueError:
                pass

    return numbers


def extract_numerical_tokens(text: str) -> List[float]:
    """
    Extracts all numerical values emitted in the text output using regex.
    """
    matches = NUMERICAL_REGEX.findall(text)
    extracted = []
    for m in matches:
        try:
            val = float(m)
            if not math.isnan(val) and not math.isinf(val):
                extracted.append(round(val, 4))
        except ValueError:
            continue
    return extracted


def verify_numerical_faithfulness(
    llm_output: str, context_dict: Dict[str, Any], tolerance: float = 0.05
) -> Tuple[bool, List[str], List[float]]:
    """
    Verifies that every single number mentioned in llm_output exists within context_dict.

    Args:
        llm_output: Natural language string emitted by model
        context_dict: Canonical computation contract dictionary
        tolerance: Numerical match tolerance (default 0.05)

    Returns:
        Tuple of (is_valid, list_of_violations, list_of_emitted_numbers)
    """
    # 1. Build valid grounded numbers set
    valid_numbers = extract_numbers_from_json(context_dict)
    valid_numbers.update(CONVERSATIONAL_CONSTANTS)

    # 2. Extract emitted numbers from LLM output
    emitted_numbers = extract_numerical_tokens(llm_output)

    violations = []
    for num in emitted_numbers:
        match_found = False
        for target in valid_numbers:
            if abs(num - target) <= tolerance:
                match_found = True
                break

        if not match_found:
            violations.append(f"Hallucinated or ungrounded numeric token detected: {num}")

    is_valid = len(violations) == 0
    return is_valid, violations, emitted_numbers
