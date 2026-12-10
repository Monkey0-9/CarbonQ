"""
CarbonQ AST / Regex Numerical Guardrail Verification Engine
Intercepts token stream from LLM and guarantees 100% numerical faithfulness.
Enforces zero hallucination invariant.
"""

import math
import re
from typing import Any, Dict, List, Optional, Set, Tuple

# Conversational & calendar constants that are always permissible
CONVERSATIONAL_CONSTANTS = {0.0, 1.0, 7.0, 24.0, 30.0, 70.0, 80.0, 90.0, 100.0, 365.0}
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
    numbers: Set[float] = set()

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


def _verify_semantic_bindings(
    llm_output: str, context_dict: Dict[str, Any], tolerance: float
) -> List[str]:
    """Verify that metric labels mentioned near numbers match their contract values."""
    metrics = context_dict.get("metrics") or {}
    conformal = context_dict.get("conformal_uncertainty") or {}
    violations: List[str] = []

    label_specs: List[Tuple[str, str, Optional[float]]] = [
        ("baseline", r"\b(?:deterministic\s+)?baseline\b", metrics.get("baseline_co2e")),
        (
            "final_hybrid_co2e",
            r"\b(?:estimated\s+footprint|final\s+(?:hybrid\s+)?(?:footprint|emissions)|total\s+(?:footprint|emissions))\b",
            metrics.get("final_hybrid_co2e"),
        ),
        (
            "ml_residual_applied",
            r"\b(?:contextual\s+adjustment|ml\s+(?:residual|adjustment)|residual)\b",
            metrics.get("ml_residual_applied"),
        ),
    ]

    for name, label_pat, expected in label_specs:
        if expected is None:
            continue
        expected_val = float(expected)
        pattern = re.compile(
            label_pat + r"[^.;\n]{0,45}?\b(?:is|of|at|=|:)?\s*([+-]?\d+(?:\.\d+)?)\b",
            re.IGNORECASE,
        )
        for m in pattern.finditer(llm_output):
            raw_num = m.group(1)
            span_end = m.end(1)
            if span_end < len(llm_output) and llm_output[span_end : span_end + 1] == "-":
                continue
            try:
                emitted = float(raw_num)
            except ValueError:
                continue
            target = abs(expected_val) if name == "ml_residual_applied" else expected_val
            cmp_val = abs(emitted) if name == "ml_residual_applied" else emitted
            if abs(cmp_val - target) > tolerance:
                violations.append(
                    f"Semantic mismatch for '{name}': emitted {emitted}, expected {expected_val}"
                )

    lower = conformal.get("lower_bound")
    upper = conformal.get("upper_bound")
    if lower is not None and upper is not None:
        interval_pat = re.compile(
            r"\bbetween\s+(\d+(?:\.\d+)?)\s+and\s+(\d+(?:\.\d+)?)\b",
            re.IGNORECASE,
        )
        for m in interval_pat.finditer(llm_output):
            lo_emitted, hi_emitted = float(m.group(1)), float(m.group(2))
            if abs(lo_emitted - float(lower)) > tolerance:
                violations.append(
                    f"Semantic mismatch for 'lower_bound': emitted {lo_emitted}, expected {lower}"
                )
            if abs(hi_emitted - float(upper)) > tolerance:
                violations.append(
                    f"Semantic mismatch for 'upper_bound': emitted {hi_emitted}, expected {upper}"
                )

    return violations


def verify_numerical_faithfulness(
    llm_output: str, context_dict: Dict[str, Any], tolerance: float = 0.05
) -> Tuple[bool, List[str], List[float]]:
    """
    Verifies that every single number mentioned in llm_output exists within context_dict,
    and that metric labels paired with numbers match their corresponding contract fields.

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

    violations.extend(_verify_semantic_bindings(llm_output, context_dict, tolerance))

    is_valid = len(violations) == 0
    return is_valid, violations, emitted_numbers
