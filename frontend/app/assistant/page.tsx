'use client';

import React, { useEffect, useState } from 'react';
import { ApiError, fetchCalculationReceipts, fetchAuditProvenance, queryAssistant } from '../../lib/api';
import type { CalculationReceipt } from '../../types/carbon';

interface ChatMessage {
  id: string;
  sender: 'assistant' | 'user';
  text: string;
  verificationLine?: string;
}

interface Provenance {
  metrics: { baseline_co2e: number; ml_residual_applied: number; final_hybrid_co2e: number };
  top_drivers: Array<{ feature: string; attribution_kg: number }>;
}

export default function AssistantPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      sender: 'assistant',
      text: 'Hello. I am your carbon metrology auditor. I explain the footprint and uncertainty envelope from the stored, hashed computation contract. Numbers outside that contract are blocked by the AST guardrail.',
    },
  ]);
  const [inputVal, setInputVal] = useState('');
  const [loading, setLoading] = useState(false);
  const [receipt, setReceipt] = useState<CalculationReceipt | null>(null);
  const [provenance, setProvenance] = useState<Provenance | null>(null);
  const [contextError, setContextError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchCalculationReceipts({ limit: 1 })
      .then(async (receipts) => {
        if (cancelled) return;
        const latest = receipts[0] ?? null;
        setReceipt(latest);
        if (latest) {
          const raw = await fetchAuditProvenance(latest.calculation_id);
          if (!cancelled) setProvenance(raw as unknown as Provenance);
        }
      })
      .catch((err) => {
        if (!cancelled) setContextError(err instanceof ApiError ? err.message : 'Unable to load the latest contract.');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const suggestedQueries = [
    'Why was today high?',
    'Explain my uncertainty',
    'Compare car vs metro',
    'Top contributor?',
  ];

  const handleSend = async (text: string) => {
    if (!text.trim() || loading) return;
    if (!receipt) {
      setContextError('No calculation contract exists yet. Log activities and run a calculation first.');
      return;
    }

    const userMsg: ChatMessage = { id: `u-${Date.now()}`, sender: 'user', text };
    setMessages((prev) => [...prev, userMsg]);
    setInputVal('');
    setLoading(true);

    try {
      const data = await queryAssistant({ user_message: text, calculation_id: receipt.calculation_id });
      const verification =
        data.guardrail_status === 'passed'
          ? `✓ AST VERIFIED · ${data.verified_numbers_count} NUMBERS GROUNDED`
          : `✓ DETERMINISTIC FALLBACK · ${data.guardrail_status.toUpperCase()}`;
      setMessages((prev) => [
        ...prev,
        { id: `a-${Date.now()}`, sender: 'assistant', text: data.response_text, verificationLine: verification },
      ]);
    } catch (err) {
      const message = err instanceof ApiError ? err.message : 'The assistant request failed.';
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          sender: 'assistant',
          text: `Request failed: ${message}`,
          verificationLine: '✕ NO ANSWER GENERATED · BACKEND GUARDRAIL NOT BYPASSED',
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const interval = receipt?.conformal_90_interval ?? null;
  const topDriver = provenance?.top_drivers?.[0] ?? null;

  return (
    <div className="assistant-page">
      <div className="page-header-block">
        <h1 className="page-main-title">Audit Intelligence Assistant</h1>
        <p className="page-subtitle">
          Verified natural language audit engine strictly grounded in the stored computation contract
        </p>
      </div>

      {contextError && (
        <div
          role="alert"
          style={{
            backgroundColor: '#FEF2F2',
            border: '1px solid #FECACA',
            color: '#B91C1C',
            borderRadius: 'var(--radius-sm)',
            padding: '12px 16px',
            marginBottom: '16px',
            fontSize: '13px',
          }}
        >
          {contextError}
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 340px', gap: '20px', alignItems: 'start' }}>
        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', height: '620px' }}>
          <div
            style={{
              flex: 1,
              overflowY: 'auto',
              padding: '12px 4px',
              display: 'flex',
              flexDirection: 'column',
              gap: '16px',
            }}
          >
            {messages.map((m) => {
              const isUser = m.sender === 'user';
              return (
                <div
                  key={m.id}
                  style={{
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: isUser ? 'flex-end' : 'flex-start',
                    maxWidth: '85%',
                    alignSelf: isUser ? 'flex-end' : 'flex-start',
                  }}
                >
                  <div
                    style={{
                      backgroundColor: isUser ? '#0F172A' : '#F8FAFC',
                      color: isUser ? '#FFFFFF' : 'var(--text-primary)',
                      border: isUser ? 'none' : '1px solid var(--border-subtle)',
                      borderRadius: isUser ? '14px 14px 2px 14px' : '14px 14px 14px 2px',
                      padding: '14px 18px',
                      fontSize: '13px',
                      lineHeight: 1.5,
                      boxShadow: 'var(--shadow-sm)',
                      whiteSpace: 'pre-wrap',
                    }}
                  >
                    {m.text}

                    {m.verificationLine && (
                      <div
                        style={{
                          marginTop: '10px',
                          paddingTop: '8px',
                          borderTop: '1px solid var(--border-subtle)',
                          fontSize: '10.5px',
                          fontWeight: 700,
                          color: m.verificationLine.startsWith('✕') ? 'var(--color-red)' : 'var(--color-emerald)',
                          fontFamily: 'var(--font-mono)',
                          letterSpacing: '0.04em',
                        }}
                      >
                        {m.verificationLine}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}

            {loading && (
              <div
                style={{
                  alignSelf: 'flex-start',
                  backgroundColor: '#F8FAFC',
                  padding: '10px 16px',
                  borderRadius: '12px',
                  fontSize: '12px',
                  color: 'var(--text-tertiary)',
                  fontFamily: 'var(--font-mono)',
                }}
              >
                Verifying numeric tokens against the contract…
              </div>
            )}
          </div>

          <div
            style={{
              display: 'flex',
              gap: '8px',
              paddingTop: '12px',
              paddingBottom: '12px',
              flexWrap: 'wrap',
              borderTop: '1px solid var(--border-subtle)',
            }}
          >
            {suggestedQueries.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => void handleSend(q)}
                disabled={!receipt || loading}
                style={{
                  padding: '4px 10px',
                  borderRadius: 'var(--radius-pill)',
                  backgroundColor: '#FFFFFF',
                  border: '1px solid var(--border-color)',
                  color: 'var(--text-secondary)',
                  fontSize: '11.5px',
                  cursor: receipt ? 'pointer' : 'not-allowed',
                  opacity: receipt ? 1 : 0.5,
                }}
              >
                {q}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', gap: '8px', paddingTop: '4px' }}>
            <input
              type="text"
              className="form-input"
              style={{ flex: 1, padding: '10px 14px', borderRadius: 'var(--radius-sm)' }}
              placeholder={
                receipt
                  ? 'Ask about emission drivers, uncertainty intervals, or factor citations…'
                  : 'Log activities and run a calculation to enable the assistant'
              }
              value={inputVal}
              disabled={!receipt}
              onChange={(e) => setInputVal(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') void handleSend(inputVal);
              }}
            />
            <button
              type="button"
              className="btn-solid-dark"
              style={{ padding: '0 22px', opacity: !receipt || loading ? 0.6 : 1 }}
              disabled={!receipt || loading}
              onClick={() => void handleSend(inputVal)}
            >
              Query
            </button>
          </div>
        </div>

        <div className="card-box" style={{ position: 'sticky', top: '76px' }}>
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>STRUCTURED CARBON CONTEXT</div>
          <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginBottom: '16px', lineHeight: 1.4 }}>
            The verifier may only cite values from this stored contract:
          </div>

          {!receipt ? (
            <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>No contract loaded.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '12px' }}>
              {[
                ['Calculation ID', receipt.calculation_id.slice(0, 18) + '…'],
                ['Date', receipt.calculation_date],
                ['Final estimate', `${receipt.final_kgco2e.toFixed(2)} kg`],
                ['Scientific baseline', `${receipt.baseline_kgco2e.toFixed(2)} kg`],
                ['ML adjustment', `${receipt.ml_residual_applied >= 0 ? '+' : ''}${receipt.ml_residual_applied.toFixed(2)} kg`],
                ['Uncertainty range', interval ? `[${interval[0].toFixed(2)} – ${interval[1].toFixed(2)}] kg` : 'not stored'],
                ['Top driver', topDriver ? `${topDriver.feature.replace(/_/g, ' ')} (${topDriver.attribution_kg >= 0 ? '+' : ''}${topDriver.attribution_kg.toFixed(2)} kg)` : 'not stored'],
                ['Engine', receipt.engine_version],
              ].map(([label, value]) => (
                <div
                  key={label}
                  style={{ display: 'flex', justifyContent: 'space-between', gap: '12px', paddingBottom: '6px', borderBottom: '1px solid var(--border-subtle)' }}
                >
                  <span style={{ color: 'var(--text-secondary)' }}>{label}:</span>
                  <span className="font-mono" style={{ fontWeight: 700, color: 'var(--text-primary)', textAlign: 'right' }}>
                    {value}
                  </span>
                </div>
              ))}

              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-secondary)' }}>AST guardrail:</span>
                <span className="font-mono" style={{ fontWeight: 700, color: 'var(--color-emerald)' }}>
                  ENFORCED SERVER-SIDE
                </span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
