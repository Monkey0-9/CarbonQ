'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { ApiError, fetchCalculationReceipts, fetchAuditProvenance, queryAssistant } from '../../lib/api';
import type { CalculationReceipt } from '../../types/carbon';

interface ChatMessage {
  id: string;
  sender: 'assistant' | 'user';
  text: string;
  verificationLine?: string;
}

interface Provenance {
  cryptographic_merkle_hash?: string;
  metrics: { baseline_co2e: number; ml_residual_applied: number; final_hybrid_co2e: number };
  top_drivers: Array<{ feature: string; attribution_kg: number }>;
}

export default function AssistantPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      sender: 'assistant',
      text: 'Hello. I am your carbon metrology auditor. I explain the footprint and uncertainty envelope strictly from the pinned computation contract. Any ungrounded numeric claim is blocked by the AST/semantic verifier.',
    },
  ]);
  const [inputVal, setInputVal] = useState('');
  const [loading, setLoading] = useState(false);
  const [showRawJson, setShowRawJson] = useState(false);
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
          ? `CONTRACT VERIFIED (±0.05) · ${data.verified_numbers_count} NUMBERS GROUNDED`
          : `DETERMINISTIC FALLBACK · ${data.guardrail_status.toUpperCase()}`;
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
  const merkleHash = provenance?.cryptographic_merkle_hash ?? receipt?.output_hash ?? '';

  return (
    <div className="assistant-page">
      <div className="page-header-block">
        <h1 className="page-main-title">Audit Intelligence Assistant</h1>
        <p className="page-subtitle">
          Split-pane contract-grounded auditor: every numeric token is verified (±0.05) against the signed ledger
        </p>
      </div>

      {contextError && (
        <div role="alert" className="alert-banner">
          <span>{contextError}</span>
        </div>
      )}

      <div className="assistant-grid">
        {/* Left Pane: Pinned Calculation Contract JSON & Merkle Hash */}
        <div className="card-box" style={{ position: 'sticky', top: '66px' }}>
          <div className="card-header-row" style={{ marginBottom: '10px' }}>
            <span className="card-eyebrow">PINNED CALCULATION CONTRACT</span>
            <span className="pill-badge pill-badge-green">AST ±0.05</span>
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginBottom: '14px', lineHeight: 1.45 }}>
            Numeric claims outside this contract are rejected server-side:
          </div>

          {!receipt ? (
            <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>No contract loaded.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '9px', fontSize: '12px' }}>
              {[
                ['Calculation ID', `${receipt.calculation_id.slice(0, 18)}…`],
                ['Merkle / Output Hash', merkleHash ? `${merkleHash.slice(0, 16)}…` : 'pending'],
                ['Date', receipt.calculation_date],
                ['Final estimate (Ê)', `${receipt.final_kgco2e.toFixed(2)} kg`],
                ['Baseline (E_base)', `${receipt.baseline_kgco2e.toFixed(2)} kg`],
                ['ML adjustment (R̂)', `${receipt.ml_residual_applied >= 0 ? '+' : ''}${receipt.ml_residual_applied.toFixed(2)} kg`],
                ['90% CQR interval', interval ? `[${interval[0].toFixed(2)}, ${interval[1].toFixed(2)}] kg` : 'not stored'],
                ['Top SHAP driver', topDriver ? `${topDriver.feature.replace(/_/g, ' ')} (${topDriver.attribution_kg >= 0 ? '+' : ''}${topDriver.attribution_kg.toFixed(2)} kg)` : 'not stored'],
              ].map(([label, value]) => (
                <div
                  key={label}
                  style={{ display: 'flex', justifyContent: 'space-between', gap: '10px', paddingBottom: '6px', borderBottom: '1px solid var(--border-subtle)' }}
                >
                  <span style={{ color: 'var(--text-secondary)' }}>{label}</span>
                  <span className="font-mono" style={{ fontWeight: 600, color: 'var(--text-primary)', textAlign: 'right' }}>
                    {value}
                  </span>
                </div>
              ))}

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: '4px' }}>
                <button
                  type="button"
                  className="icon-action-btn"
                  onClick={() => setShowRawJson((v) => !v)}
                >
                  {showRawJson ? 'Hide Contract JSON' : 'Inspect Contract JSON'}
                </button>
                <div style={{ display: 'flex', gap: '10px' }}>
                  <Link href="/emissions" style={{ fontSize: '11.5px', fontWeight: 600, color: 'var(--climate-baseline)', textDecoration: 'none' }}>
                    Receipt →
                  </Link>
                  <Link href="/factors" style={{ fontSize: '11.5px', fontWeight: 600, color: 'var(--climate-baseline)', textDecoration: 'none' }}>
                    Factors →
                  </Link>
                </div>
              </div>

              {showRawJson && (
                <pre
                  className="font-mono"
                  style={{
                    marginTop: '6px',
                    padding: '10px',
                    borderRadius: 'var(--radius-sm)',
                    backgroundColor: 'var(--bg-canvas)',
                    border: '1px solid var(--border-hairline)',
                    fontSize: '10.5px',
                    color: 'var(--text-secondary)',
                    maxHeight: '220px',
                    overflow: 'auto',
                  }}
                >
                  {JSON.stringify({ receipt, provenance }, null, 2)}
                </pre>
              )}
            </div>
          )}
        </div>

        {/* Right Pane: Grounded Auditor Chat */}
        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', height: '620px' }}>
          <div
            style={{
              flex: 1,
              overflowY: 'auto',
              padding: '8px 4px',
              display: 'flex',
              flexDirection: 'column',
              gap: '14px',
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
                    maxWidth: '86%',
                    alignSelf: isUser ? 'flex-end' : 'flex-start',
                  }}
                >
                  <div
                    style={{
                      backgroundColor: isUser ? 'var(--climate-baseline-soft)' : 'var(--bg-elevated)',
                      color: 'var(--text-primary)',
                      border: isUser ? '1px solid var(--climate-baseline-border)' : '1px solid var(--border-hairline)',
                      borderRadius: isUser ? '10px 10px 2px 10px' : '10px 10px 10px 2px',
                      padding: '12px 16px',
                      fontSize: '13px',
                      lineHeight: 1.55,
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
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          gap: '8px',
                          flexWrap: 'wrap',
                        }}
                      >
                        <span
                          className={`pill-badge ${
                            m.verificationLine.startsWith('✕')
                              ? 'pill-badge-red'
                              : m.verificationLine.startsWith('CONTRACT VERIFIED')
                                ? 'pill-badge-green'
                                : 'pill-badge-blue'
                          }`}
                        >
                          {m.verificationLine}
                        </span>
                        {receipt && !m.verificationLine.startsWith('✕') && (
                          <Link
                            href="/emissions"
                            style={{ fontSize: '11px', fontWeight: 600, color: 'var(--climate-baseline)', textDecoration: 'none' }}
                          >
                            View Receipt →
                          </Link>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}

            {loading && (
              <div
                className="font-mono"
                style={{
                  alignSelf: 'flex-start',
                  backgroundColor: 'var(--bg-elevated)',
                  border: '1px solid var(--border-hairline)',
                  padding: '9px 14px',
                  borderRadius: '8px',
                  fontSize: '11.5px',
                  color: 'var(--text-muted)',
                }}
              >
                Verifying numeric tokens against the pinned contract…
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
                className="icon-action-btn"
                onClick={() => void handleSend(q)}
                disabled={!receipt || loading}
                style={{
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
              style={{ flex: 1, padding: '10px 14px' }}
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
              style={{ padding: '0 20px', opacity: !receipt || loading ? 0.6 : 1 }}
              disabled={!receipt || loading}
              onClick={() => void handleSend(inputVal)}
            >
              Query
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
