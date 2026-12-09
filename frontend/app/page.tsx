'use client';

import React, { useEffect, useMemo, useState } from 'react';
import {
  ApiError,
  fetchActivities,
  fetchAuditProvenance,
  fetchCalculationReceipts,
  fetchSevenDayForecast,
} from '../lib/api';
import type { ActivityRecord, CalculationReceipt, SevenDayForecastResponse } from '../types/carbon';
import { useAppFilter } from '../lib/filters';

const CATEGORY_COLORS: Record<string, string> = {
  transport: '#0F172A',
  electricity: '#2563EB',
  food: '#64748B',
  waste: '#94A3B8',
  consumption: '#CBD5E1',
};

const CATEGORY_LABELS: Record<string, string> = {
  transport: 'Transport',
  electricity: 'Energy',
  food: 'Diet & Food',
  waste: 'Waste & MSW',
  consumption: 'Consumption',
};

interface Provenance {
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
  const [rangeMode, setRangeMode] = useState<'7d' | '30d'>('7d');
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

  const drivers = provenance?.top_drivers?.slice(0, 3) ?? [];

  return (
    <div className="overview-page">
      <div className="page-header-block">
        <h1 className="page-main-title">Today&apos;s Footprint Overview</h1>
        <p className="page-subtitle">
          {loading
            ? 'Loading verified activities…'
            : `Calculated from ${activities.length} logged activities · ${shortDate(selectedDate)}`}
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

      <div style={{ display: 'grid', gridTemplateColumns: '1.4fr 1fr 1fr', gap: '16px', marginBottom: '16px' }}>
        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '10px' }}>
              <span className="card-eyebrow">TODAY&apos;S CO₂E</span>
              <span className="pill-badge pill-badge-neutral">HYBRID ESTIMATE</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '4px' }}>
              <span className="big-metric-num tabular-nums">{todayVal.toFixed(2)}</span>
              <span className="big-metric-unit">kg</span>
            </div>
            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '6px' }}>
              {lowerVal !== null && upperVal !== null ? (
                <>
                  Likely range: <strong>{lowerVal.toFixed(2)} — {upperVal.toFixed(2)} kg</strong>{' '}
                  <span style={{ color: 'var(--text-tertiary)' }}>(CQR 90%)</span>
                </>
              ) : (
                <span style={{ color: 'var(--text-tertiary)' }}>
                  No conformal interval stored for this calculation.
                </span>
              )}
            </div>
          </div>

          <div
            style={{
              borderTop: '1px solid var(--border-subtle)',
              paddingTop: '10px',
              marginTop: '16px',
              fontSize: '12px',
              color: deltaVsAvg !== null && deltaVsAvg <= 0 ? 'var(--color-emerald)' : 'var(--color-red)',
              fontWeight: 500,
              display: 'flex',
              alignItems: 'center',
              gap: '4px',
            }}
          >
            {deltaVsAvg !== null ? (
              <>
                <span>
                  {deltaVsAvg >= 0 ? '↑' : '↓'} {Math.abs(deltaVsAvg).toFixed(1)}%
                </span>
                <span style={{ color: 'var(--text-secondary)' }}>
                  vs your 30-day average ({avg30?.toFixed(2)} kg)
                </span>
              </>
            ) : (
              <span style={{ color: 'var(--text-tertiary)' }}>Not enough history for a 30-day comparison.</span>
            )}
          </div>
        </div>

        {categoryRows.slice(0, 2).map((row) => (
          <div key={row.key} className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
            <div>
              <div className="card-header-row" style={{ marginBottom: '10px' }}>
                <span className="card-eyebrow">{row.label.toUpperCase()}</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: '4px' }}>
                <span className="big-metric-num tabular-nums">{row.co2e.toFixed(2)}</span>
                <span className="big-metric-unit">kg</span>
              </div>
              <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '6px' }}>
                {row.pct.toFixed(0)}% of daily total
              </div>
            </div>
            <div
              style={{
                fontSize: '11.5px',
                color: 'var(--text-tertiary)',
                marginTop: '16px',
                borderTop: '1px solid var(--border-subtle)',
                paddingTop: '10px',
              }}
            >
              {activities.filter((a) => a.category === row.key).length} activities · registry factors
            </div>
          </div>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1.8fr 1.2fr', gap: '16px', marginBottom: '16px' }}>
        <div className="card-box">
          <div className="card-header-row" style={{ marginBottom: '4px' }}>
            <div>
              <h2 style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>
                {rangeMode === '7d' ? '7-Day Emission Trajectory' : '30-Day Emission Trajectory'}
              </h2>
              <p style={{ fontSize: '11.5px', color: 'var(--text-secondary)' }}>
                Observed ledger totals; shaded band is the calibrated 7-day forecast
              </p>
            </div>
            <div style={{ display: 'flex', gap: '4px', backgroundColor: '#F1F5F9', padding: '2px', borderRadius: '6px' }}>
              {(['7d', '30d'] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setRangeMode(mode)}
                  style={{
                    padding: '3px 8px',
                    fontSize: '11px',
                    fontWeight: 600,
                    border: 'none',
                    borderRadius: '4px',
                    cursor: 'pointer',
                    backgroundColor: rangeMode === mode ? '#FFFFFF' : 'transparent',
                    color: rangeMode === mode ? 'var(--text-primary)' : 'var(--text-tertiary)',
                    boxShadow: rangeMode === mode ? '0 1px 2px rgba(0,0,0,0.05)' : 'none',
                  }}
                >
                  {mode === '7d' ? '7 Days' : '30 Days'}
                </button>
              ))}
            </div>
          </div>

          <div style={{ position: 'relative', width: '100%', height: '170px', marginTop: '10px' }}>
            {chart && chart.observedPts.length > 0 ? (
              <svg viewBox="0 0 570 150" style={{ width: '100%', height: '100%', overflow: 'visible' }}>
                <defs>
                  <linearGradient id="cqrBandGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#3B82F6" stopOpacity="0.18" />
                    <stop offset="100%" stopColor="#3B82F6" stopOpacity="0.04" />
                  </linearGradient>
                </defs>

                {chart.bandPoints && <polygon points={chart.bandPoints} fill="url(#cqrBandGrad)" />}

                <polyline
                  points={chart.observedPts.map((p) => `${p.x},${p.y}`).join(' ')}
                  fill="none"
                  stroke="#0F172A"
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />

                {chart.futurePts.length > 0 && (
                  <polyline
                    points={chart.futurePts.map((p) => `${p.x},${p.y}`).join(' ')}
                    fill="none"
                    stroke="#3B82F6"
                    strokeWidth="2"
                    strokeDasharray="4 4"
                  />
                )}

                {chart.observedPts.map((pt, i) => (
                  <circle
                    key={`${pt.date}-${i}`}
                    cx={pt.x}
                    cy={pt.y}
                    r={3.5}
                    fill="#0F172A"
                    style={{ cursor: 'pointer' }}
                    onMouseEnter={() => setHoveredPoint({ date: pt.date, val: Number(pt.value.toFixed(2)) })}
                    onMouseLeave={() => setHoveredPoint(null)}
                  />
                ))}
                {chart.futurePts.map((pt, i) => (
                  <circle
                    key={`f-${pt.date}-${i}`}
                    cx={pt.x}
                    cy={pt.y}
                    r={3}
                    fill="#3B82F6"
                    style={{ cursor: 'pointer' }}
                    onMouseEnter={() => setHoveredPoint({ date: pt.date, val: Number(pt.value.toFixed(2)) })}
                    onMouseLeave={() => setHoveredPoint(null)}
                  />
                ))}
              </svg>
            ) : (
              <div
                style={{
                  height: '100%',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: '12px',
                  color: 'var(--text-tertiary)',
                }}
              >
                {loading ? 'Loading trajectory…' : 'No ledger history in this window yet.'}
              </div>
            )}

            {chart && chart.observedPts.length > 0 && (
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '10.5px',
                  color: 'var(--text-tertiary)',
                  fontFamily: 'var(--font-mono)',
                  marginTop: '6px',
                  padding: '0 10px',
                }}
              >
                <span>{shortDate(series[0].date)}</span>
                <span>{shortDate(series[series.length - 1].date)}</span>
                {chart.futurePts.length > 0 && (
                  <span>{shortDate(chart.futurePts[chart.futurePts.length - 1].date)} (forecast)</span>
                )}
              </div>
            )}

            {hoveredPoint && (
              <div
                style={{
                  position: 'absolute',
                  top: '10px',
                  right: '16px',
                  backgroundColor: '#0F172A',
                  color: '#FFFFFF',
                  padding: '4px 8px',
                  borderRadius: '4px',
                  fontSize: '11px',
                  fontFamily: 'var(--font-mono)',
                }}
              >
                {shortDate(hoveredPoint.date)}: <strong>{hoveredPoint.val} kg CO₂e</strong>
              </div>
            )}
          </div>
        </div>

        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '16px' }}>
              <h2 style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>Category Breakdown</h2>
              <span className="pill-badge pill-badge-neutral">GHG Scope 1-3</span>
            </div>

            {categoryRows.length === 0 ? (
              <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>
                No category data for {shortDate(selectedDate)}.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                {categoryRows.map((row) => (
                  <div key={row.key}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: '5px' }}>
                      <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{row.label}</span>
                      <span className="tabular-nums" style={{ fontWeight: 500, color: 'var(--text-secondary)' }}>
                        {row.co2e.toFixed(2)} kg ({row.pct.toFixed(0)}%)
                      </span>
                    </div>
                    <div style={{ height: '6px', backgroundColor: '#F1F5F9', borderRadius: '3px', overflow: 'hidden' }}>
                      <div
                        style={{
                          width: `${Math.max(0, Math.min(100, row.pct))}%`,
                          height: '100%',
                          backgroundColor: CATEGORY_COLORS[row.key] ?? '#94A3B8',
                          borderRadius: '3px',
                        }}
                      ></div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1.6fr 1.4fr', gap: '16px' }}>
        <div className="card-box">
          <div className="card-header-row" style={{ marginBottom: '14px' }}>
            <span className="card-eyebrow">TOP EMISSION DRIVERS</span>
            <span className="pill-badge pill-badge-neutral">TREESHAP ATTRIBUTED</span>
          </div>

          {drivers.length === 0 ? (
            <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>
              No SHAP attribution stored for this calculation.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {drivers.map((driver, index) => (
                <div
                  key={`${driver.feature}-${index}`}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '9px 12px',
                    backgroundColor: '#F8FAFC',
                    borderRadius: '6px',
                    border: '1px solid var(--border-subtle)',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <span style={{ fontSize: '12px', fontWeight: 700, color: 'var(--text-tertiary)', width: '12px' }}>
                      {index + 1}
                    </span>
                    <span style={{ fontWeight: 600, fontSize: '12.5px', color: 'var(--text-primary)' }}>
                      {driver.feature.replace(/_/g, ' ')}
                    </span>
                  </div>
                  <span
                    className="tabular-nums"
                    style={{
                      fontWeight: 700,
                      fontSize: '12.5px',
                      color: driver.attribution_kg >= 0 ? 'var(--text-primary)' : 'var(--color-emerald)',
                    }}
                  >
                    {driver.attribution_kg >= 0 ? '+' : ''}
                    {driver.attribution_kg.toFixed(2)} kg
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '10px' }}>
              <span className="card-eyebrow">TELEMETRY DATA COMPLETENESS</span>
              <span className="pill-badge pill-badge-green">
                {telemetry === null ? 'NO DATA' : telemetry >= 70 ? 'HIGH FIDELITY' : 'MIXED'}
              </span>
            </div>

            <div className="big-metric-num tabular-nums" style={{ marginBottom: '8px' }}>
              {telemetry === null ? '—' : `${telemetry}%`}
            </div>

            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '14px' }}>
              {activities.length} activities on {shortDate(selectedDate)} · receipts/sensor-verified share
            </div>

            <div style={{ height: '7px', backgroundColor: '#F1F5F9', borderRadius: '4px', overflow: 'hidden' }}>
              <div
                style={{
                  width: `${telemetry ?? 0}%`,
                  height: '100%',
                  backgroundColor: 'var(--color-emerald)',
                  borderRadius: '4px',
                }}
              ></div>
            </div>
          </div>

          <div
            style={{
              fontSize: '11px',
              color: 'var(--text-tertiary)',
              marginTop: '16px',
              borderTop: '1px solid var(--border-subtle)',
              paddingTop: '8px',
            }}
          >
            Derived from stored activity quality grades (PCAF tiers), not a synthetic constant.
          </div>
        </div>
      </div>
    </div>
  );
}
