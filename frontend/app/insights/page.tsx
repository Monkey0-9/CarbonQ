'use client';

import React, { useEffect, useMemo, useState } from 'react';
import { ApiError, fetchAuditProvenance, fetchCalculationReceipts } from '../../lib/api';
import type { CalculationReceipt } from '../../types/carbon';

interface Provenance {
  calculation_date?: string;
  metrics: { baseline_co2e: number; ml_residual_applied: number; final_hybrid_co2e: number };
  metrics_summary?: {
    baseline_co2e: number;
    ml_residual_applied: number;
    final_hybrid_co2e: number;
    conformal_90_interval: [number, number];
  };
  category_breakdown: Record<string, { co2e: number; percentage: number }>;
  top_drivers: Array<{ feature: string; attribution_kg: number; direction: string }>;
}

export default function InsightsPage() {
  const [receipt, setReceipt] = useState<CalculationReceipt | null>(null);
  const [provenance, setProvenance] = useState<Provenance | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const receipts = await fetchCalculationReceipts({ limit: 1 });
        if (cancelled) return;
        const latest = receipts[0] ?? null;
        setReceipt(latest);
        if (latest) {
          const raw = await fetchAuditProvenance(latest.calculation_id);
          if (!cancelled) setProvenance(raw as unknown as Provenance);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : 'Unable to load attribution data.');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const baseline = provenance?.metrics?.baseline_co2e ?? receipt?.baseline_kgco2e ?? null;
  const residual = provenance?.metrics?.ml_residual_applied ?? receipt?.ml_residual_applied ?? null;
  const final = provenance?.metrics?.final_hybrid_co2e ?? receipt?.final_kgco2e ?? null;
  const interval = receipt?.conformal_90_interval ?? provenance?.metrics_summary?.conformal_90_interval ?? null;

  const drivers = provenance?.top_drivers ?? [];

  const shares = useMemo(() => {
    if (!provenance?.category_breakdown) return [];
    return Object.entries(provenance.category_breakdown)
      .map(([key, value]) => ({ key, co2e: Number(value.co2e), pct: Number(value.percentage) }))
      .sort((a, b) => b.co2e - a.co2e);
  }, [provenance]);

  const bracket = useMemo(() => {
    if (!interval || final === null) return null;
    const [lo, hi] = interval;
    if (hi <= lo) return null;
    return Math.max(0, Math.min(100, ((final - lo) / (hi - lo)) * 100));
  }, [interval, final]);

  return (
    <div className="insights-page">
      <div className="page-header-block">
        <h1 className="page-main-title">Emission Explanation &amp; Model Attributions</h1>
        <p className="page-subtitle">
          Multi-tier decomposition: scientific baseline + ML adjustment = hybrid estimate
        </p>
      </div>

      {error && (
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
          {error}
        </div>
      )}

      {!loading && !receipt ? (
        <div className="card-box" style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
          No calculation contract exists yet. Log activities and run a calculation; attributions are only ever read
          from a stored, hashed contract.
        </div>
      ) : (
        <>
          <div className="card-box" style={{ marginBottom: '20px' }}>
            <div className="card-header-row" style={{ marginBottom: '10px' }}>
              <span className="card-eyebrow">YOUR EMISSION EXPLANATION</span>
              <span className="pill-badge pill-badge-neutral">
                {receipt ? receipt.calculation_date : 'loading…'}
              </span>
            </div>

            <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px', marginBottom: '20px' }}>
              <span style={{ fontSize: '38px', fontWeight: 800, letterSpacing: '-0.03em', color: 'var(--text-primary)' }}>
                {final !== null ? final.toFixed(2) : '—'}
              </span>
              <span style={{ fontSize: '24px', fontWeight: 700, color: 'var(--text-primary)' }}>kg CO₂e</span>
            </div>

            <div
              style={{
                backgroundColor: '#F8FAFC',
                borderRadius: 'var(--radius-sm)',
                border: '1px solid var(--border-subtle)',
                padding: '24px',
                display: 'grid',
                gridTemplateColumns: '1fr auto 1fr auto 1fr',
                alignItems: 'center',
                textAlign: 'center',
                marginBottom: '28px',
              }}
            >
              <div>
                <div style={{ fontSize: '10.5px', fontWeight: 700, color: 'var(--text-tertiary)', letterSpacing: '0.06em', marginBottom: '6px' }}>
                  SCIENTIFIC BASELINE (E_BASE)
                </div>
                <div style={{ fontSize: '26px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
                  {baseline !== null ? baseline.toFixed(2) : '—'}
                </div>
                <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>Registry factor lookup</div>
              </div>

              <div style={{ fontSize: '20px', fontWeight: 700, color: 'var(--text-tertiary)', padding: '0 16px' }}>+</div>

              <div>
                <div style={{ fontSize: '10.5px', fontWeight: 700, color: 'var(--text-tertiary)', letterSpacing: '0.06em', marginBottom: '6px' }}>
                  ML RESIDUAL ADJUSTMENT (R̂)
                </div>
                <div style={{ fontSize: '26px', fontWeight: 800, color: 'var(--color-blue)', marginBottom: '4px' }}>
                  {residual !== null ? `${residual >= 0 ? '+' : ''}${residual.toFixed(2)}` : '—'}
                </div>
                <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>Bounded contextual model</div>
              </div>

              <div style={{ fontSize: '20px', fontWeight: 700, color: 'var(--text-tertiary)', padding: '0 16px' }}>=</div>

              <div>
                <div style={{ fontSize: '10.5px', fontWeight: 700, color: 'var(--text-tertiary)', letterSpacing: '0.06em', marginBottom: '6px' }}>
                  HYBRID ESTIMATE (Ê_TOTAL)
                </div>
                <div style={{ fontSize: '26px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
                  {final !== null ? final.toFixed(2) : '—'}
                </div>
                <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--color-emerald)' }}>Physics-bounded</div>
              </div>
            </div>

            <div
              style={{
                backgroundColor: '#F8FAFC',
                borderRadius: 'var(--radius-sm)',
                border: '1px solid var(--border-subtle)',
                padding: '20px 24px',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
                <span style={{ fontSize: '11px', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.05em' }}>
                  CONFORMAL UNCERTAINTY BRACKET (90% FINITE-SAMPLE TARGET)
                </span>
                <span className="pill-badge pill-badge-blue">CQR α=0.10</span>
              </div>

              {interval && bracket !== null ? (
                <div style={{ position: 'relative', margin: '24px 0 16px 0' }}>
                  <div style={{ height: '3px', backgroundColor: '#CBD5E1', borderRadius: '2px', position: 'relative' }}>
                    <div
                      style={{
                        position: 'absolute',
                        left: `${bracket}%`,
                        top: '50%',
                        transform: 'translate(-50%, -50%)',
                        width: '14px',
                        height: '14px',
                        borderRadius: '50%',
                        backgroundColor: '#FFFFFF',
                        border: '3px solid #0F172A',
                        boxShadow: '0 1px 3px rgba(0,0,0,0.15)',
                      }}
                    />
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginTop: '12px' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>
                      Lower bound: <strong>{Number(interval[0]).toFixed(2)} kg</strong>
                    </span>
                    <span style={{ fontWeight: 700, color: 'var(--text-primary)' }}>
                      Point estimate: {final !== null ? final.toFixed(2) : '—'} kg
                    </span>
                    <span style={{ color: 'var(--text-secondary)' }}>
                      Upper bound: <strong>{Number(interval[1]).toFixed(2)} kg</strong>
                    </span>
                  </div>
                </div>
              ) : (
                <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>
                  No conformal interval is stored for this calculation.
                </div>
              )}

              <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginTop: '8px' }}>
                Finite-sample valid without assuming Gaussianity or homoscedastic noise.
              </div>
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1.5fr 1fr', gap: '20px' }}>
            <div className="card-box">
              <div className="card-header-row" style={{ marginBottom: '16px' }}>
                <span className="card-eyebrow">WHY DID THE RESIDUAL DEPART FROM BASELINE?</span>
                <span className="pill-badge pill-badge-neutral">TREESHAP</span>
              </div>

              {drivers.length === 0 ? (
                <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>
                  No SHAP attributions are stored for this calculation.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                  {drivers.map((driver, index) => (
                    <div
                      key={`${driver.feature}-${index}`}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        padding: '12px 16px',
                        backgroundColor: '#F8FAFC',
                        borderRadius: 'var(--radius-sm)',
                        border: '1px solid var(--border-subtle)',
                      }}
                    >
                      <div>
                        <div style={{ fontSize: '13px', fontWeight: 700, color: 'var(--text-primary)' }}>
                          {driver.feature.replace(/_/g, ' ')}
                        </div>
                        <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '2px' }}>
                          {driver.direction === 'increase' ? 'Increases estimate' : 'Reduces estimate'}
                        </div>
                      </div>
                      <div
                        className="font-mono"
                        style={{
                          fontSize: '14px',
                          fontWeight: 700,
                          color: driver.attribution_kg >= 0 ? 'var(--color-red)' : 'var(--color-emerald)',
                        }}
                      >
                        {driver.attribution_kg >= 0 ? '+' : ''}
                        {driver.attribution_kg.toFixed(2)} kg
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card-box">
              <div className="card-header-row" style={{ marginBottom: '16px' }}>
                <span className="card-eyebrow">CATEGORY SHARE</span>
              </div>

              {shares.length === 0 ? (
                <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>No category breakdown stored.</div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  {shares.map((row) => (
                    <div key={row.key}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: '4px' }}>
                        <span style={{ fontWeight: 600 }}>{row.key}</span>
                        <span className="tabular-nums" style={{ color: 'var(--text-secondary)' }}>
                          {row.co2e.toFixed(2)} kg ({row.pct.toFixed(0)}%)
                        </span>
                      </div>
                      <div style={{ height: '6px', backgroundColor: '#F1F5F9', borderRadius: '3px', overflow: 'hidden' }}>
                        <div
                          style={{
                            width: `${Math.max(0, Math.min(100, row.pct))}%`,
                            height: '100%',
                            backgroundColor: '#0F172A',
                          }}
                        ></div>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {receipt && (
                <div style={{ marginTop: '18px', paddingTop: '12px', borderTop: '1px solid var(--border-subtle)', fontSize: '10.5px', color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)', wordBreak: 'break-all' }}>
                  input hash {receipt.input_hash}
                  <br />
                  output hash {receipt.output_hash}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
