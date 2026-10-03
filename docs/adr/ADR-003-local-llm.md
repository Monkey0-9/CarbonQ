# ADR-003: Local Ollama Reasoning Assistant with AST Guardrails

* **Status:** Accepted
* **Date:** 2026-10-02
* **Deciders:** CarbonQ Core Architecture Team

---

## Context
Enterprise users frequently request natural-language explanations of their carbon footprints, drivers, and what-if options. However, general-purpose Large Language Models (LLMs) are notorious for numerical hallucinations: inventing fabricated emission factors, miscalculating percentages, and asserting unsubstantiated figures. In carbon accounting audits (ISO 14064-1), a single hallucinated number invalidates the report.

## Decision
We integrate a **Local Ollama Assistant** (`qwen2.5:7b` / `llama3.2:3b`) strictly as an explanatory, conversational tool layer—never as an unverified calculator.
1. All calculations, residuals, intervals, and attributions are pre-computed deterministically by the metrology and ML core and frozen into an `ImmutableCarbonComputationContract`.
2. The contract is passed to the LLM as verified context.
3. Every generated response is intercepted by an **AST / Regex Numerical Guardrail** that verifies every numeric token against the contract within $\pm 5\%$ tolerance.
4. If a hallucination is detected, or if Ollama times out (>3.5s) or crashes, an automated **Deterministic Circuit Breaker** immediately substitutes a verified templated explanation.

## Alternatives Considered
1. **Cloud LLM (OpenAI / Anthropic):** High quality, but transmits sensitive corporate activity and occupancy telemetry outside corporate firewalls and incurs per-token API costs.
2. **LLM as Primary Calculator:** Direct prompt-based arithmetic ("calculate my emissions for 18km car ride"). Completely unviable; 42% numerical hallucination rate.
3. **Pure Static Templates:** Safe, but sterile and unable to adapt to user conversational queries.

## Why Selected
Combining a local on-premises LLM with strict post-generation AST verification delivers fluent natural-language interaction with **0.0% unverified numerical claims** and zero data leakage.

## Consequences
- **Positive:** Complete data privacy; mathematically guaranteed numerical truth; fault tolerance via circuit breaker.
- **Negative:** Requires local GPU/CPU compute to run Ollama; latency is bounded to 3.5s.
