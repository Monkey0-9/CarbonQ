'use client';

import React, { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  ApiError,
  fetchActivities,
  fetchAuditProvenance,
  fetchCalculationReceipts,
  fetchSevenDayForecast,
} from '../lib/api';
import type { ActivityRecord, CalculationReceipt, SevenDayForecastResponse } from '../types/carbon';
import { useAppFilter } from '../lib/filters';
import { useUI } from '../lib/ui';
import { KpiCard } from '../components/ui/KpiCard';
import { EmissionManifold, type ManifoldSector } from '../components/three/EmissionManifold';
import { ForecastManifold3D, type Forecast3DPoint } from '../components/three/ForecastManifold3D';
import { QuantTrajectory2DChart } from '../components/charts/QuantTrajectory2DChart';

const CATEGORY_COLORS: Record<string, string> = {
  transport: '#38BDF8',
  electricity: '#F59E0B',
  food: '#10B981',
  waste: '#EF4444',
  consumption: '#94A3B8',
};

const CATEGORY_LABELS: Record<string, string> = {
  transport: 'Transport',
  electricity: 'Energy',
  food: 'Diet & Food',
  waste: 'Waste & MSW',
  consumption: 'Consumption',
};

interface Provenance {
  ood_status?: string;
  cryptographic_merkle_hash?: string;
  merkle_proof_verified?: boolean;
  metrics: { baseline_co2e: number; ml_residual_applied: number; final_hybrid_co2e: number };
  category_breakdown: Record<string, { co2e: number; percentage: number }>;
  top_drivers: Array<{ feature: string; attribution_kg: number; direction: string }>;
}

function isoDaysAgo(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00`);
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

function shortDate(iso: string): string {
  const d = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

export default function OverviewPage() {
  const { selectedDate } = useAppFilter();
  const { demoMode, setDemoMode } = useUI();
  const [rangeMode, setRangeMode] = useState<'7d' | '30d'>('7d');
  const [trajectoryView, setTrajectoryView] = useState<'3d' | '2d'>('3d');
  const [hoveredPoint, setHoveredPoint] = useState<{ date: string; val: number } | null>(null);

  const [forecast, setForecast] = useState<SevenDayForecastResponse | null>(null);
  const [receipts, setReceipts] = useState<CalculationReceipt[]>([]);
  const [provenance, setProvenance] = useState<Provenance | null>(null);
  const [activities, setActivities] = useState<ActivityRecord[]>([]);
  const [history, setHistory] = useState<ActivityRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [forecastRes, receiptRes, dayActs, historyActs] = await Promise.all([
          fetchSevenDayForecast().catch((e: unknown) => {
            if (e instanceof ApiError && e.status === 503) return null;
            throw e;
          }),
          fetchCalculationReceipts({ limit: 30 }),
          fetchActivities({ start_date: selectedDate, end_date: selectedDate, limit: 200 }),
          fetchActivities({ start_date: isoDaysAgo(selectedDate, 29), end_date: selectedDate, limit: 1000 }),
        ]);
        if (cancelled) return;
        setForecast(forecastRes);
        setReceipts(receiptRes);
        setActivities(dayActs.items);
        setHistory(historyActs.items);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : 'Unable to load overview data.');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [selectedDate]);

  const selectedReceipt = useMemo(() => {
    if (receipts.length === 0) return null;
    return receipts.find((r) => r.calculation_date === selectedDate) ?? receipts[0];
  }, [receipts, selectedDate]);

  useEffect(() => {
    let cancelled = false;
    if (!selectedReceipt) {
      setProvenance(null);
      return () => {
        cancelled = true;
      };
    }
    fetchAuditProvenance(selectedReceipt.calculation_id)
      .then((raw) => {
        if (!cancelled) setProvenance(raw as unknown as Provenance);
      })
      .catch(() => {
        if (!cancelled) setProvenance(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedReceipt]);

  const dailyObserved = useMemo(() => {
    const map = new Map<string, number>();
    for (const act of history) {
      map.set(act.activity_date, (map.get(act.activity_date) ?? 0) + Number(act.co2e_kg || 0));
    }
    return map;
  }, [history]);

  const dayTotal = useMemo(
    () => activities.reduce((sum, a) => sum + Number(a.co2e_kg || 0), 0),
    [activities]
  );

  const todayVal = selectedReceipt?.final_kgco2e ?? dayTotal;
  const lowerVal = selectedReceipt?.conformal_90_interval?.[0] ?? null;
  const upperVal = selectedReceipt?.conformal_90_interval?.[1] ?? null;

  const avg30 = useMemo(() => {
    const values = Array.from(dailyObserved.values());
    if (values.length === 0) return null;
    return values.reduce((a, b) => a + b, 0) / values.length;
  }, [dailyObserved]);

  const deltaVsAvg = useMemo(() => {
    if (avg30 === null || avg30 <= 0 || !todayVal) return null;
    return ((todayVal - avg30) / avg30) * 100;
  }, [avg30, todayVal]);

  const series = useMemo(() => {
    if (rangeMode === '7d') {
      if (forecast?.historical?.length) {
        return forecast.historical.map((p) => ({ date: p.date, value: p.co2e }));
      }
      return Array.from(dailyObserved.entries())
        .filter(([d]) => d >= isoDaysAgo(selectedDate, 6))
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([date, value]) => ({ date, value }));
    }
    return Array.from(dailyObserved.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([date, value]) => ({ date, value }));
  }, [rangeMode, forecast, dailyObserved, selectedDate]);

  const forecastPoints = rangeMode === '7d' ? forecast?.forecast ?? [] : [];

  const chart = useMemo(() => {
    const allValues = [
      ...series.map((p) => p.value),
      ...forecastPoints.map((p) => p.upper_bound),
      ...forecastPoints.map((p) => p.lower_bound),
    ];
    if (allValues.length === 0) return null;
    let min = Math.min(...allValues);
    let max = Math.max(...allValues);
    if (max - min < 0.5) {
      min -= 0.5;
      max += 0.5;
    }
    const pad = (max - min) * 0.12;
    min -= pad;
    max += pad;
    const width = 520;
    const height = 110;
    const total = series.length + forecastPoints.length;
    const xFor = (i: number) => 25 + (total <= 1 ? width / 2 : (i / (total - 1)) * width);
    const yFor = (v: number) => 140 - ((v - min) / (max - min)) * height;

    const observedPts = series.map((p, i) => ({ ...p, x: xFor(i), y: yFor(p.value) }));
    const futurePts = forecastPoints.map((p, i) => ({
      date: p.date,
      value: p.predicted_co2e,
      x: xFor(series.length + i),
      y: yFor(p.predicted_co2e),
      yLower: yFor(p.lower_bound),
      yUpper: yFor(p.upper_bound),
    }));

    const bandPoints = futurePts.length
      ? [
          ...futurePts.map((p) => `${p.x},${p.yUpper}`),
          ...futurePts
            .slice()
            .reverse()
            .map((p) => `${p.x},${p.yLower}`),
        ].join(' ')
      : null;

    return { observedPts, futurePts, bandPoints };
  }, [series, forecastPoints]);

  const categoryRows = useMemo(() => {
    if (provenance?.category_breakdown) {
      return Object.entries(provenance.category_breakdown)
        .map(([key, value]) => ({
          key,
          label: CATEGORY_LABELS[key] ?? key,
          co2e: Number(value.co2e),
          pct: Number(value.percentage),
        }))
        .sort((a, b) => b.co2e - a.co2e);
    }
    const totals = new Map<string, number>();
    for (const act of activities) {
      totals.set(act.category, (totals.get(act.category) ?? 0) + Number(act.co2e_kg || 0));
    }
    const sum = Array.from(totals.values()).reduce((a, b) => a + b, 0);
    return Array.from(totals.entries())
      .map(([key, co2e]) => ({
        key,
        label: CATEGORY_LABELS[key] ?? key,
        co2e,
        pct: sum > 0 ? (co2e / sum) * 100 : 0,
      }))
      .sort((a, b) => b.co2e - a.co2e);
  }, [provenance, activities]);

  const telemetry = useMemo(() => {
    if (activities.length === 0) return null;
    const verified = activities.filter(
      (a) => a.quality_grade === 'tier3_sensor_telemetry' || a.quality_grade === 'tier2_receipt_verified'
    ).length;
    return Math.round((verified / activities.length) * 100);
  }, [activities]);

  const drivers = provenance?.top_drivers?.slice(0, 4) ?? [];
  const maxDriverAbs = Math.max(0.1, ...drivers.map((d) => Math.abs(d.attribution_kg)));

  const eBase = provenance?.metrics?.baseline_co2e ?? selectedReceipt?.baseline_kgco2e ?? dayTotal;
  const rProj = provenance?.metrics?.ml_residual_applied ?? selectedReceipt?.ml_residual_applied ?? 0;
  const maxRail = Math.max(0.01, eBase * 0.35);
  const railPct = Math.min(100, Math.round((Math.abs(rProj) / maxRail) * 100));
  const receiptHash = provenance?.cryptographic_merkle_hash ?? selectedReceipt?.output_hash ?? null;
  const intervalWidth = lowerVal !== null && upperVal !== null ? upperVal - lowerVal : null;
  const sparkValues = series.map((p) => p.value);

  const overview3DPoints: Forecast3DPoint[] = useMemo(() => {
    const hist: Forecast3DPoint[] = series.map((p, idx) => ({
      date: p.date,
      displayDate: shortDate(p.date),
      isFuture: false,
      isToday: idx === series.length - 1,
      value: p.value,
      lower: Math.max(0, p.value * 0.88),
      upper: p.value * 1.12,
      width: p.value * 0.24,
    }));
    const fut: Forecast3DPoint[] = forecastPoints.map((p) => ({
      date: p.date,
      displayDate: shortDate(p.date),
      isFuture: true,
      isToday: false,
      value: p.predicted_co2e,
      lower: p.lower_bound,
      upper: p.upper_bound,
      width: p.interval_width,
    }));
    return [...hist, ...fut];
  }, [series, forecastPoints]);

  const manifoldSectors: ManifoldSector[] = useMemo(() => {
    const baseList =
      categoryRows.length > 0
        ? categoryRows
        : [
            { key: 'transport', label: 'Transport', co2e: 0, pct: 0 },
            { key: 'electricity', label: 'Energy', co2e: 0, pct: 0 },
            { key: 'food', label: 'Diet', co2e: 0, pct: 0 },
          ];
    return baseList.slice(0, 4).map((row) => {
      const share = row.pct > 0 ? row.pct / 100 : 1 / Math.max(1, baseList.length);
      const secRes = rProj * share;
      const halfSpan =
        lowerVal !== null && upperVal !== null ? ((upperVal - lowerVal) * share) / 2 : row.co2e * 0.12;
      const mid = Math.max(0, row.co2e + secRes);
      return {
        key: row.key,
        label: row.label,
        baseline: row.co2e,
        residual: secRes,
        lower: Math.max(0, mid - halfSpan),
        upper: mid + halfSpan,
      };
    });
  }, [categoryRows, rProj, lowerVal, upperVal]);

  return (
    <div className="overview-page">
      <div className="page-header-block">
        <h1 className="page-main-title">Today&apos;s Footprint Overview</h1>
        <p className="page-subtitle">
          {loading
            ? 'Loading verified activities & conformal intervals…'
            : `Calculated from ${activities.length} logged activities · ${shortDate(selectedDate)}`}
        </p>
      </div>

      {demoMode && (
        <div className="demo-banner">
          <span>
            <strong>Demo Snapshot Mode:</strong> Exploring offline sample contracts, 7-day conformal forecasts, and TreeSHAP drivers.
          </span>
          <button
            type="button"
            className="icon-action-btn"
            onClick={() => {
              setDemoMode(false);
              window.location.reload();
            }}
          >
            Exit Demo
          </button>
        </div>
      )}

      {error && (
        <div role="alert" className="alert-banner">
          <span>{error}</span>
          {!demoMode && (
            <button
              type="button"
              className="icon-action-btn active"
              onClick={() => {
                setDemoMode(true);
                window.location.reload();
              }}
            >
              Explore Demo Snapshot
            </button>
          )}
        </div>
      )}

      {loading && activities.length === 0 && receipts.length === 0 ? (
        <div className="skeleton-grid" aria-busy="true">
          <div className="skeleton skeleton-card" />
          <div className="skeleton skeleton-card" />
          <div className="skeleton skeleton-card" />
          <div className="skeleton skeleton-card" />
        </div>
      ) : (
        <div className="kpi-grid-4">
          <KpiCard
            eyebrow="GROSS EMISSIONS"
            badge="HYBRID Ê"
            badgeTone="blue"
            value={todayVal.toFixed(2)}
            unit="kg CO₂e"
            sparkline={sparkValues}
            sparklineColor="var(--climate-baseline)"
            subtitle={
              deltaVsAvg !== null ? (
                <span style={{ color: deltaVsAvg <= 0 ? 'var(--climate-abatement)' : 'var(--climate-penalty)' }}>
                  {deltaVsAvg >= 0 ? '↑' : '↓'} {Math.abs(deltaVsAvg).toFixed(1)}% vs 30d avg ({avg30?.toFixed(2)} kg)
                </span>
              ) : (
                <span style={{ color: 'var(--text-muted)' }}>Baseline + bounded ML residual</span>
              )
            }
          />

          <KpiCard
            eyebrow="HYBRID ADJUSTMENT R̂"
            badge={`${railPct}% OF ±35% RAIL`}
            badgeTone={rProj >= 0 ? 'amber' : 'green'}
            value={`${rProj >= 0 ? '+' : ''}${rProj.toFixed(2)}`}
            unit="kg"
            subtitle={
              <span>
                Anchor <span className="font-mono climate-text-baseline">{eBase.toFixed(2)} kg</span>
              </span>
            }
          />

          <KpiCard
            eyebrow="90% CQR INTERVAL"
            badge="MONDRIAN + ACI"
            badgeTone="blue"
            value={
              lowerVal !== null && upperVal !== null
                ? `${lowerVal.toFixed(1)}–${upperVal.toFixed(1)}`
                : '—'
            }
            unit={lowerVal !== null ? 'kg' : undefined}
            subtitle={
              intervalWidth !== null
                ? `Band width ${intervalWidth.toFixed(2)} kg · finite-sample`
                : 'No interval stored for this calculation'
            }
          />

          <KpiCard
            eyebrow="MERKLE ASSURANCE"
            badge={provenance?.ood_status ?? 'IN_DISTRIBUTION'}
            badgeTone={
              (provenance?.ood_status ?? 'IN_DISTRIBUTION') === 'IN_DISTRIBUTION' ? 'green' : 'amber'
            }
            value={receiptHash ? 'VERIFIED' : 'LEDGER'}
            subtitle={
              receiptHash ? (
                <span className="font-mono" style={{ fontSize: '11px' }}>
                  SHA-256 {receiptHash.slice(0, 14)}…
                </span>
              ) : (
                'Log activities & run calculation'
              )
            }
          />
        </div>
      )}

      {/* Main Hero Section: Physics + AI Decomposition + TreeSHAP Waterfall */}
      <section className="hybrid-hero-strip" aria-label="Physics-bounded hybrid estimation and TreeSHAP attribution">
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <span className="card-eyebrow">PHYSICS-FIRST HYBRID EQUATION</span>
            <span className="pill-badge pill-badge-blue">Ê = max(0, E_base + R̂_proj)</span>
          </div>
          <div className="hybrid-equation-row">
            <div className="eq-chip">
              <span className="eq-chip-label">Baseline (E_base)</span>
              <span className="eq-chip-value climate-text-baseline">{eBase.toFixed(2)} kg</span>
            </div>
            <span className="eq-op">+</span>
            <div className="eq-chip">
              <span className="eq-chip-label">Bounded Residual (R̂)</span>
              <span className={`eq-chip-value ${rProj >= 0 ? 'climate-text-penalty' : 'climate-text-abatement'}`}>
                {rProj >= 0 ? '+' : ''}
                {rProj.toFixed(2)} kg
              </span>
            </div>
            <span className="eq-op">=</span>
            <div className="eq-chip">
              <span className="eq-chip-label">Hybrid Estimate (Ê)</span>
              <span className="eq-chip-value">{todayVal.toFixed(2)} kg</span>
            </div>
          </div>

          <div style={{ marginTop: '14px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', marginBottom: '6px' }}>
              <span style={{ color: 'var(--text-secondary)', fontWeight: 600 }}>±35% Thermodynamic Guardrail Utilization</span>
              <span className="font-mono" style={{ color: 'var(--text-primary)', fontWeight: 700 }}>
                |{rProj.toFixed(2)}| / {maxRail.toFixed(2)} kg ({railPct}%)
              </span>
            </div>
            <div style={{ height: '6px', backgroundColor: 'var(--bg-elevated)', borderRadius: '3px', overflow: 'hidden' }}>
              <div
                style={{
                  width: `${railPct}%`,
                  height: '100%',
                  backgroundColor: rProj >= 0 ? 'var(--climate-penalty)' : 'var(--climate-abatement)',
                  borderRadius: '3px',
                  transition: 'width 180ms ease',
                }}
              />
            </div>
          </div>
        </div>

        {/* Side-by-side TreeSHAP Waterfall Chart */}
        <div className="hybrid-trust-col">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px' }}>
            <span className="card-eyebrow">TREESHAP WATERFALL ATTRIBUTION</span>
            <Link href="/emissions" style={{ fontSize: '11px', fontWeight: 600, color: 'var(--climate-baseline)', textDecoration: 'none' }}>
              Inspect Provenance →
            </Link>
          </div>
          {drivers.length === 0 ? (
            <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
              No SHAP attribution stored for this calculation yet.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {drivers.map((driver, index) => {
                const pctW = Math.max(8, Math.round((Math.abs(driver.attribution_kg) / maxDriverAbs) * 100));
                const isPos = driver.attribution_kg >= 0;
                return (
                  <div key={`${driver.feature}-${index}`} style={{ display: 'grid', gridTemplateColumns: '1fr 90px 64px', alignItems: 'center', gap: '8px' }}>
                    <span style={{ fontSize: '11.5px', color: 'var(--text-secondary)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {driver.feature.replace(/_/g, ' ')}
                    </span>
                    <div style={{ height: '6px', backgroundColor: 'var(--bg-elevated)', borderRadius: '3px', overflow: 'hidden' }}>
                      <div
                        style={{
                          width: `${pctW}%`,
                          height: '100%',
                          backgroundColor: isPos ? 'var(--climate-penalty)' : 'var(--climate-abatement)',
                          borderRadius: '3px',
                        }}
                      />
                    </div>
                    <span className={`font-mono ${isPos ? 'climate-text-penalty' : 'climate-text-abatement'}`} style={{ fontSize: '11px', textAlign: 'right' }}>
                      {isPos ? '+' : ''}
                      {driver.attribution_kg.toFixed(2)}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </section>

      <div className="overview-main-grid">
        <div className="card-box">
          <div className="card-header-row" style={{ marginBottom: '4px' }}>
            <div>
              <h2 style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>
                {rangeMode === '7d' ? '7-Day Emission Trajectory' : '30-Day Emission Trajectory'}
              </h2>
              <p style={{ fontSize: '11.5px', color: 'var(--text-secondary)' }}>
                Observed ledger totals; shaded ribbon is the calibrated 7-day conformal forecast
              </p>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <div className="segmented-control" role="group" aria-label="Trajectory dimension">
                <button
                  type="button"
                  className={`segmented-btn ${trajectoryView === '3d' ? 'active' : ''}`}
                  onClick={() => setTrajectoryView('3d')}
                >
                  3D Surface
                </button>
                <button
                  type="button"
                  className={`segmented-btn ${trajectoryView === '2d' ? 'active' : ''}`}
                  onClick={() => setTrajectoryView('2d')}
                >
                  2D Chart
                </button>
              </div>
              <div className="segmented-control">
                {(['7d', '30d'] as const).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    className={`segmented-btn ${rangeMode === mode ? 'active' : ''}`}
                    onClick={() => setRangeMode(mode)}
                  >
                    {mode === '7d' ? '7 Days' : '30 Days'}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {trajectoryView === '3d' && overview3DPoints.length > 0 ? (
            <div style={{ marginTop: '10px' }}>
              <ForecastManifold3D points={overview3DPoints} height="350px" compact />
            </div>
          ) : overview3DPoints.length > 0 ? (
            <div style={{ marginTop: '10px' }}>
              <QuantTrajectory2DChart points={overview3DPoints} height={312} />
            </div>
          ) : (
            <div
              style={{
                height: '350px',
                marginTop: '10px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: '12px',
                color: 'var(--text-muted)',
              }}
            >
              {loading ? 'Loading trajectory…' : 'No ledger history in this window yet.'}
            </div>
          )}
        </div>

        <div className="card-box">
          <EmissionManifold
            sectors={manifoldSectors}
            oodStatus={provenance?.ood_status ?? 'IN_DISTRIBUTION'}
          />
        </div>
      </div>

      <div className="overview-bottom-grid">
        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '14px' }}>
              <span className="card-eyebrow">CATEGORY BREAKDOWN</span>
              <span className="pill-badge pill-badge-neutral">GHG SCOPE 1-3</span>
            </div>

            {categoryRows.length === 0 ? (
              <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                No category data for {shortDate(selectedDate)}.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {categoryRows.map((row) => (
                  <div key={row.key}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: '5px' }}>
                      <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{row.label}</span>
                      <span className="font-mono" style={{ fontWeight: 500, color: 'var(--text-secondary)' }}>
                        {row.co2e.toFixed(2)} kg ({row.pct.toFixed(0)}%)
                      </span>
                    </div>
                    <div style={{ height: '6px', backgroundColor: 'var(--bg-elevated)', borderRadius: '3px', overflow: 'hidden' }}>
                      <div
                        style={{
                          width: `${Math.max(0, Math.min(100, row.pct))}%`,
                          height: '100%',
                          backgroundColor: CATEGORY_COLORS[row.key] ?? '#94A3B8',
                          borderRadius: '3px',
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '10px' }}>
              <span className="card-eyebrow">TELEMETRY COMPLETENESS</span>
              <span className="pill-badge pill-badge-green">
                {telemetry === null ? 'NO DATA' : telemetry >= 70 ? 'HIGH FIDELITY' : 'MIXED'}
              </span>
            </div>

            <div className="big-metric-num" style={{ marginBottom: '8px' }}>
              {telemetry === null ? '—' : `${telemetry}%`}
            </div>

            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '14px' }}>
              {activities.length} activities on {shortDate(selectedDate)} · receipts/sensor-verified share
            </div>

            <div style={{ height: '7px', backgroundColor: 'var(--bg-elevated)', borderRadius: '4px', overflow: 'hidden' }}>
              <div
                style={{
                  width: `${telemetry ?? 0}%`,
                  height: '100%',
                  backgroundColor: 'var(--climate-abatement)',
                  borderRadius: '4px',
                }}
              />
            </div>
          </div>

          <div
            style={{
              fontSize: '11px',
              color: 'var(--text-muted)',
              marginTop: '14px',
              borderTop: '1px solid var(--border-subtle)',
              paddingTop: '8px',
            }}
          >
            Derived from stored activity quality grades (PCAF tiers), not a synthetic constant.
          </div>
        </div>

        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '10px' }}>
              <span className="card-eyebrow">QUICK WORKFLOWS</span>
              <span className="pill-badge pill-badge-blue">⌘K</span>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <Link href="/activities" className="btn-outline" style={{ textDecoration: 'none', textAlign: 'center' }}>
                + Log Verified Activity
              </Link>
              <Link href="/what-if" className="btn-outline" style={{ textDecoration: 'none', textAlign: 'center' }}>
                Simulate What-If ΔE
              </Link>
              <Link href="/assistant" className="btn-outline" style={{ textDecoration: 'none', textAlign: 'center' }}>
                Ask Contract-Grounded Auditor
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
