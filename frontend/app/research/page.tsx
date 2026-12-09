'use client';

import React, { useEffect, useMemo, useState } from 'react';
import {
  ApiError,
  fetchForecastEvaluation,
  fetchHealth,
  fetchResearchArtifacts,
  type HealthResponse,
  type ResearchArtifactsResponse,
} from '../../lib/api';
import type { ForecastEvaluationResponse } from '../../types/carbon';

type Row = Record<string, unknown>;

function pick(row: Row, key: string): string {
  const value = row[key];
  if (value === null || value === undefined) return '—';
  if (typeof value === 'number') return Number.isInteger(value) ? String(value) : value.toFixed(4);
  return String(value);
}

function RowTable({ rows }: { rows: Row[] }) {
  if (rows.length === 0) return <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>No rows.</div>;
  const columns = Object.keys(rows[0]);
  return (
    <div className="carbon-table-wrap">
      <table className="carbon-table">
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col}>{col.toUpperCase()}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {columns.map((col) => (
                <td key={col} className={col.toLowerCase().includes('tier') || col.toLowerCase().includes('architecture') ? '' : 'font-mono'}>
                  {pick(row, col)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function ResearchPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [evaluation, setEvaluation] = useState<ForecastEvaluationResponse | null>(null);
  const [artifacts, setArtifacts] = useState<ResearchArtifactsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [healthRes, evalRes, artifactRes] = await Promise.all([
          fetchHealth().catch(() => null),
          fetchForecastEvaluation().catch((e: unknown) => {
            if (e instanceof ApiError && (e.status === 404 || e.status === 500)) return null;
            throw e;
          }),
          fetchResearchArtifacts().catch((e: unknown) => {
            if (e instanceof ApiError && e.status === 404) return null;
            throw e;
          }),
        ]);
        if (cancelled) return;
        setHealth(healthRes);
        setEvaluation(evalRes);
        setArtifacts(artifactRes);
      } catch (err) {
        if (!cancelled) setError(err instanceof ApiError ? err.message : 'Unable to load research artifacts.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const forecastModel = evaluation?.overall_models?.carbonq_forecast_cqr;
  const rolling7 = evaluation?.overall_models?.rolling_7d_mean_baseline;
  const persistence = evaluation?.overall_models?.persistence_naive_baseline;

  const vsRolling = useMemo(() => {
    if (!forecastModel || !rolling7 || rolling7.mae_kg <= 0) return null;
    return ((forecastModel.mae_kg - rolling7.mae_kg) / rolling7.mae_kg) * 100;
  }, [forecastModel, rolling7]);

  const coverage = forecastModel?.empirical_coverage_pct ?? null;
  const nominal = evaluation?.nominal_coverage_pct ?? 90;

  return (
    <div className="research-page">
      <div className="page-header-block">
        <h1 className="page-main-title">Model Performance &amp; Empirical Validation</h1>
        <p className="page-subtitle">
          Numbers below are read directly from the committed evaluation artifacts — never hardcoded.
        </p>
        <p style={{ fontSize: '12px', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
          {health
            ? `LIVE: model ${health.model.version} · registry ${health.factor_registry.factors_loaded} factors · hash ${health.factor_registry.hash.slice(0, 12)}… · DB ${health.database.latency_ms}ms`
            : loading
              ? 'Connecting to live model provenance…'
              : 'Live health probe unavailable.'}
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

      {!loading && !evaluation && (
        <div className="card-box" style={{ marginBottom: '20px', fontSize: '13px', color: 'var(--text-secondary)' }}>
          Forecast evaluation artifact is missing. Run <code>carbonq/benchmarks/exp_g_forecast.py</code> to generate
          genuine metrics; the UI will not substitute placeholder numbers.
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '16px', marginBottom: '20px' }}>
        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>FORECAST MAE (KG CO₂E/DAY)</div>
          <div style={{ fontSize: '32px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
            {forecastModel ? forecastModel.mae_kg.toFixed(3) : '—'}
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-tertiary)' }}>
            Rolling-7d baseline: {rolling7 ? rolling7.mae_kg.toFixed(3) : '—'}
          </div>
        </div>

        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>FORECAST RMSE</div>
          <div style={{ fontSize: '32px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
            {forecastModel ? forecastModel.rmse_kg.toFixed(3) : '—'}
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-tertiary)' }}>
            Persistence: {persistence ? persistence.rmse_kg.toFixed(3) : '—'}
          </div>
        </div>

        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>MAE VS ROLLING-7D</div>
          <div
            style={{
              fontSize: '32px',
              fontWeight: 800,
              marginBottom: '4px',
              color: vsRolling === null ? 'var(--text-primary)' : vsRolling <= 0 ? 'var(--color-emerald)' : 'var(--color-red)',
            }}
          >
            {vsRolling === null ? '—' : `${vsRolling >= 0 ? '+' : ''}${vsRolling.toFixed(1)}%`}
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-tertiary)' }}>
            Negative is better. Reported honestly, including losses.
          </div>
        </div>

        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>CQR COVERAGE</div>
          <div
            style={{
              fontSize: '32px',
              fontWeight: 800,
              marginBottom: '4px',
              color: coverage !== null && coverage >= nominal ? 'var(--color-emerald)' : 'var(--color-red)',
            }}
          >
            {coverage !== null ? `${coverage.toFixed(2)}%` : '—'}
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-tertiary)' }}>
            Nominal target: {nominal.toFixed(1)}% · width {forecastModel ? `${forecastModel.mean_interval_width_kg.toFixed(2)} kg` : '—'}
          </div>
        </div>
      </div>

      {evaluation && (
        <div className="card-box" style={{ marginBottom: '20px' }}>
          <div className="card-header-row" style={{ marginBottom: '14px' }}>
            <span className="card-eyebrow">FORECAST BACKTEST — BY HORIZON</span>
            <span className="pill-badge pill-badge-neutral">
              {evaluation.evaluated_sample_count} samples · {evaluation.evaluated_personas_count} personas
            </span>
          </div>
          <RowTable
            rows={Object.entries(evaluation.by_horizon || {}).map(([horizon, m]) => ({
              Horizon: horizon.replace('_', ' '),
              'Forecast MAE': m.forecast_mae,
              'Persistence MAE': m.persistence_mae,
              'Rolling-7 MAE': m.rolling7_mae,
              'Coverage %': m.coverage_pct,
              'Width kg': m.interval_width_kg,
            }))}
          />
        </div>
      )}

      <div className="card-box" style={{ marginBottom: '20px' }}>
        <div className="card-header-row" style={{ marginBottom: '14px' }}>
          <span className="card-eyebrow">MODEL COMPARISON MATRIX (results/models.json)</span>
        </div>
        {artifacts?.models ? (
          <RowTable rows={artifacts.models} />
        ) : (
          <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>Artifact unavailable.</div>
        )}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1.4fr 1fr', gap: '20px' }}>
        <div className="card-box">
          <div className="card-header-row" style={{ marginBottom: '14px' }}>
            <span className="card-eyebrow">ABLATION TIERS (results/ablation.json)</span>
          </div>
          {artifacts?.ablation ? (
            <RowTable rows={artifacts.ablation} />
          ) : (
            <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>Artifact unavailable.</div>
          )}
        </div>

        <div className="card-box">
          <div className="card-header-row" style={{ marginBottom: '14px' }}>
            <span className="card-eyebrow">UNCERTAINTY METHODS (results/uncertainty.json)</span>
          </div>
          {artifacts?.uncertainty ? (
            <RowTable rows={artifacts.uncertainty} />
          ) : (
            <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>Artifact unavailable.</div>
          )}
        </div>
      </div>

      {artifacts && artifacts.missing_artifacts.length > 0 && (
        <div className="card-box" style={{ marginTop: '20px', fontSize: '12px', color: 'var(--text-secondary)' }}>
          Missing artifacts: {artifacts.missing_artifacts.join(', ')}. The UI reports gaps instead of inventing values.
        </div>
      )}
    </div>
  );
}
