# ADR 0004: Contract-Grounded Local AI Assistant with Deterministic Fallback

* **Status:** Accepted
* **Date:** 2026-10-02
* **Deciders:** CarbonLab Core Architecture Team
* **Target Audience:** AI Safety, Enterprise System Architecture, LLMOps

---

## Context & Problem Statement

Generative AI assistants offer powerful user engagement for summarizing reports and answering questions. However, deploying raw LLMs in quantitative compliance and carbon accounting carries severe enterprise risks:
1. **Arithmetic Hallucinations:** LLMs cannot reliably perform mental arithmetic, frequently reporting inconsistent sums or incorrect percentage reductions.
2. **Fabricated Citations:** LLMs invent non-existent regulatory standards, bogus factor values, or inaccurate GWP numbers.
3. **Overclaimed Guarantees:** Naive regex checkers cannot catch verbal hallucinations like *"roughly six kilograms"* or subtle narrative errors.

## Decision Drivers

- **Zero Tolerance for Unapproved Numbers:** Natural-language answers must not emit arbitrary unverified numeric figures.
- **Contract Grounding:** All quantitative values in the conversation must originate from the immutable calculation receipt.
- **Circuit-Breaker Safety:** If the LLM generates unverified numbers, the system must deterministically block the output and substitute a verified template.

## Considered Options

1. **Option A:** Direct LLM generation with prompt-engineering instructions ("do not hallucinate").
2. **Option B:** Post-hoc Regex/AST numerical extraction checking against contract numbers.
3. **Option C:** Tool-based structured JSON generation + strict contract validation + deterministic circuit breaker fallback.

## Decision Outcome

Chosen **Option C: Contract-Grounded Generation with Deterministic Circuit Breaker**.

### Request & Verification Lifecycle
```
User Question
     ↓
Deterministic Tool Calling (Fetches Immutable Contract JSON)
     ↓
Local LLM Prompt with Structured Context
     ↓
LLM Emits Response Text
     ↓
Contract Verifier (Extracts all numbers via AST/Regex, checks tolerance ±0.05 against contract)
     ├── Pass  → Emits verified response with linked receipt citations
     └── Fail  → Circuit Breaker Engaged: Returns deterministic rule-based template
```

### Key Safety Invariants
- The LLM is strictly read-only and cannot alter calculations, factors, or user records.
- If the LLM response contains any number not present in the contract, `guardrail_status` is marked as `fallback_engaged` and a deterministic summary is emitted.
- All response claims bind to explicit `calculation_id` and `evidence_ids`.

### Consequences

#### Positive
- Prevents compliance-destroying arithmetic hallucinations in customer-facing reports.
- Works offline with local open-weight models (Ollama / Llama.cpp / Mistral / Gemma).
- Provides deterministic availability: even if the LLM crashes or times out (>3.5s), the user always receives a verified response.

#### Negative / Trade-Offs
- Highly constrained output format; limits open-ended conversational creativity.
- Rejection threshold may occasionally trigger on benign rounding differences (mitigated by $\pm 0.05$ tolerance window).
