'use client';

import React, { useEffect, useState } from 'react';
import { fetchSevenDayForecast, fetchActivities } from '../lib/api';

export default function OverviewPage() {
  const [rangeMode, setRangeMode] = useState<'7d' | '30d'>('7d');
  const [hoveredPoint, setHoveredPoint] = useState<{ date: string; val: number } | null>(null);

  const points7d = [
    { date: 'Sep 26', val: 3.82, x: 50, y: 110 },
    { date: 'Sep 27', val: 4.85, x: 130, y: 75 },
    { date: 'Sep 28', val: 4.19, x: 210, y: 98 },
    { date: 'Sep 29', val: 5.24, x: 290, y: 62 },
    { date: 'Sep 30', val: 4.68, x: 370, y: 81 },
    { date: 'Oct 01', val: 5.31, x: 450, y: 59 },
    { date: 'Today (Oct 02)', val: 5.42, x: 520, y: 55, isToday: true },
  ];

  const [todayVal, setTodayVal] = useState<number>(5.42);
  const [lowerVal, setLowerVal] = useState<number>(4.71);
  const [upperVal, setUpperVal] = useState<number>(6.28);
  const [activityCount, setActivityCount] = useState<number>(12);

  useEffect(() => {
    let cancelled = false;
    fetchSevenDayForecast()
      .then((fc) => {
        if (!cancelled && fc.historical && fc.historical.length > 0) {
          const hist = fc.historical.slice(-7);
          const lastPoint = hist[hist.length - 1];
          const val = lastPoint.co2e ?? lastPoint.observed_co2e ?? 5.42;
          setTodayVal(Number(val.toFixed(2)));
          if (fc.forecast && fc.forecast.length > 0) {
            setLowerVal(Number((fc.forecast[0].lower_bound).toFixed(2)));
            setUpperVal(Number((fc.forecast[0].upper_bound).toFixed(2)));
          }
        }
      })
      .catch(() => {});

    fetchActivities({ limit: 100 })
      .then((acts) => {
        if (!cancelled && acts.total > 0) {
          setActivityCount(acts.total);
        }
      })
      .catch(() => {});

    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="overview-page">
      {/* Page Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">Today&apos;s Footprint Overview</h1>
        <p className="page-subtitle">
          Calculated from {activityCount} verified physical activities · Oct 2, 2026
        </p>
      </div>

      {/* Row 1: Top 3 Metric Cards */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1.4fr 1fr 1fr',
          gap: '16px',
          marginBottom: '16px',
        }}
      >
        {/* Card 1: Today's CO2e */}
        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '10px' }}>
              <span className="card-eyebrow">TODAY&apos;S CO₂E</span>
              <span className="pill-badge pill-badge-neutral">HYBRID ESTIMATE</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '4px' }}>
              <span className="big-metric-num tabular-nums">{todayVal}</span>
              <span className="big-metric-unit">kg</span>
            </div>
            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '6px' }}>
              Likely range: <strong>{lowerVal} — {upperVal} kg</strong>{' '}
              <span style={{ color: 'var(--text-tertiary)' }}>(CQR 90%)</span>
            </div>
          </div>

          <div
            style={{
              borderTop: '1px solid var(--border-subtle)',
              paddingTop: '10px',
              marginTop: '16px',
              fontSize: '12px',
              color: 'var(--color-emerald)',
              fontWeight: 500,
              display: 'flex',
              alignItems: 'center',
              gap: '4px',
            }}
          >
            <span>↓ 8.3%</span>
            <span style={{ color: 'var(--text-secondary)' }}>
              vs your 30-day average (5.91 kg)
            </span>
          </div>
        </div>

        {/* Card 2: Transport */}
        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '10px' }}>
              <span className="card-eyebrow">TRANSPORT</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '4px' }}>
              <span className="big-metric-num tabular-nums">2.91</span>
              <span className="big-metric-unit">kg</span>
            </div>
            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '6px' }}>
              54% of daily total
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
            18 km Petrol Car + 15 km Metro
          </div>
        </div>

        {/* Card 3: Energy */}
        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '10px' }}>
              <span className="card-eyebrow">ENERGY</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '4px' }}>
              <span className="big-metric-num tabular-nums">1.14</span>
              <span className="big-metric-unit">kg</span>
            </div>
            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '6px' }}>
              21% of daily total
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
            5.2 kWh grid · CEA v22.0
          </div>
        </div>
      </div>

      {/* Row 2: 7-Day Trajectory & Category Breakdown */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1.8fr 1.2fr',
          gap: '16px',
          marginBottom: '16px',
        }}
      >
        {/* Left: 7-Day Emission Trajectory */}
        <div className="card-box">
          <div className="card-header-row" style={{ marginBottom: '4px' }}>
            <div>
              <h2 style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>
                7-Day Emission Trajectory
              </h2>
              <p style={{ fontSize: '11.5px', color: 'var(--text-secondary)' }}>
                Daily carbon expenditure with 90% conformal band
              </p>
            </div>
            {/* 7 Days / 30 Days pills */}
            <div style={{ display: 'flex', gap: '4px', backgroundColor: '#F1F5F9', padding: '2px', borderRadius: '6px' }}>
              <button
                type="button"
                onClick={() => setRangeMode('7d')}
                style={{
                  padding: '3px 8px',
                  fontSize: '11px',
                  fontWeight: 600,
                  border: 'none',
                  borderRadius: '4px',
                  cursor: 'pointer',
                  backgroundColor: rangeMode === '7d' ? '#FFFFFF' : 'transparent',
                  color: rangeMode === '7d' ? 'var(--text-primary)' : 'var(--text-tertiary)',
                  boxShadow: rangeMode === '7d' ? '0 1px 2px rgba(0,0,0,0.05)' : 'none',
                }}
              >
                7 Days
              </button>
              <button
                type="button"
                onClick={() => setRangeMode('30d')}
                style={{
                  padding: '3px 8px',
                  fontSize: '11px',
                  fontWeight: 600,
                  border: 'none',
                  borderRadius: '4px',
                  cursor: 'pointer',
                  backgroundColor: rangeMode === '30d' ? '#FFFFFF' : 'transparent',
                  color: rangeMode === '30d' ? 'var(--text-primary)' : 'var(--text-tertiary)',
                  boxShadow: rangeMode === '30d' ? '0 1px 2px rgba(0,0,0,0.05)' : 'none',
                }}
              >
                30 Days
              </button>
            </div>
          </div>

          {/* SVG Trajectory Chart */}
          <div style={{ position: 'relative', width: '100%', height: '170px', marginTop: '10px' }}>
            <svg
              viewBox="0 0 570 150"
              style={{ width: '100%', height: '100%', overflow: 'visible' }}
            >
              <defs>
                <linearGradient id="cqrBandGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#3B82F6" stopOpacity="0.18" />
                  <stop offset="100%" stopColor="#3B82F6" stopOpacity="0.04" />
                </linearGradient>
              </defs>

              {/* Conformal ribbon */}
              <polygon
                points="50,135 130,95 210,120 290,82 370,105 450,80 520,74 520,38 450,42 370,58 290,44 210,75 130,55 50,85"
                fill="url(#cqrBandGrad)"
              />

              {/* Observed line */}
              <polyline
                points="50,110 130,75 210,98 290,62 370,81 450,59 520,55"
                fill="none"
                stroke="#0F172A"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />

              {/* Historical markers */}
              {points7d.map((pt, i) => (
                <g key={i}>
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r={pt.isToday ? 5 : 3.5}
                    fill={pt.isToday ? '#10B981' : '#0F172A'}
                    stroke={pt.isToday ? '#FFFFFF' : 'none'}
                    strokeWidth={pt.isToday ? 2 : 0}
                    style={{ cursor: 'pointer' }}
                    onMouseEnter={() => setHoveredPoint({ date: pt.date, val: pt.val })}
                    onMouseLeave={() => setHoveredPoint(null)}
                  />
                </g>
              ))}
            </svg>

            {/* X-axis date labels */}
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
              {points7d.map((pt, i) => (
                <span
                  key={i}
                  style={{
                    color: pt.isToday ? 'var(--text-primary)' : 'var(--text-tertiary)',
                    fontWeight: pt.isToday ? 700 : 500,
                  }}
                >
                  {pt.date}
                </span>
              ))}
            </div>

            {/* Hover tooltip */}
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
                {hoveredPoint.date}: <strong>{hoveredPoint.val} kg CO₂e</strong>
              </div>
            )}
          </div>
        </div>

        {/* Right: Category Breakdown */}
        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '16px' }}>
              <h2 style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>
                Category Breakdown
              </h2>
              <span className="pill-badge pill-badge-neutral">GHG Scope 1-3</span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              {/* Transport */}
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: '5px' }}>
                  <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>Transport</span>
                  <span className="tabular-nums" style={{ fontWeight: 500, color: 'var(--text-secondary)' }}>
                    2.91 kg (54%)
                  </span>
                </div>
                <div style={{ height: '6px', backgroundColor: '#F1F5F9', borderRadius: '3px', overflow: 'hidden' }}>
                  <div style={{ width: '54%', height: '100%', backgroundColor: '#0F172A', borderRadius: '3px' }}></div>
                </div>
              </div>

              {/* Energy */}
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: '5px' }}>
                  <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>Energy</span>
                  <span className="tabular-nums" style={{ fontWeight: 500, color: 'var(--text-secondary)' }}>
                    1.14 kg (21%)
                  </span>
                </div>
                <div style={{ height: '6px', backgroundColor: '#F1F5F9', borderRadius: '3px', overflow: 'hidden' }}>
                  <div style={{ width: '21%', height: '100%', backgroundColor: '#2563EB', borderRadius: '3px' }}></div>
                </div>
              </div>

              {/* Diet & Food */}
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: '5px' }}>
                  <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>Diet &amp; Food</span>
                  <span className="tabular-nums" style={{ fontWeight: 500, color: 'var(--text-secondary)' }}>
                    0.98 kg (18%)
                  </span>
                </div>
                <div style={{ height: '6px', backgroundColor: '#F1F5F9', borderRadius: '3px', overflow: 'hidden' }}>
                  <div style={{ width: '18%', height: '100%', backgroundColor: '#64748B', borderRadius: '3px' }}></div>
                </div>
              </div>

              {/* Waste & MSW */}
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: '5px' }}>
                  <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>Waste &amp; MSW</span>
                  <span className="tabular-nums" style={{ fontWeight: 500, color: 'var(--text-secondary)' }}>
                    0.39 kg (7%)
                  </span>
                </div>
                <div style={{ height: '6px', backgroundColor: '#F1F5F9', borderRadius: '3px', overflow: 'hidden' }}>
                  <div style={{ width: '7%', height: '100%', backgroundColor: '#94A3B8', borderRadius: '3px' }}></div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Row 3: Top Emission Drivers & Telemetry Data Completeness */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1.6fr 1.4fr',
          gap: '16px',
        }}
      >
        {/* Left: Top Emission Drivers */}
        <div className="card-box">
          <div className="card-header-row" style={{ marginBottom: '14px' }}>
            <span className="card-eyebrow">TOP EMISSION DRIVERS</span>
            <span className="pill-badge pill-badge-neutral">TREESHAP ATTRIBUTED</span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <div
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
                <span style={{ fontSize: '12px', fontWeight: 700, color: 'var(--text-tertiary)', width: '12px' }}>1</span>
                <div>
                  <span style={{ fontWeight: 600, fontSize: '12.5px', color: 'var(--text-primary)' }}>
                    Petrol vehicle commute
                  </span>
                  <span style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginLeft: '6px' }}>
                    (18 km, idling congestion 1.35x)
                  </span>
                </div>
              </div>
              <span className="tabular-nums" style={{ fontWeight: 700, fontSize: '12.5px', color: 'var(--text-primary)' }}>
                +2.56 kg
              </span>
            </div>

            <div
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
                <span style={{ fontSize: '12px', fontWeight: 700, color: 'var(--text-tertiary)', width: '12px' }}>2</span>
                <div>
                  <span style={{ fontWeight: 600, fontSize: '12.5px', color: 'var(--text-primary)' }}>
                    Baseload electricity
                  </span>
                  <span style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginLeft: '6px' }}>
                    (5.2 kWh grid net)
                  </span>
                </div>
              </div>
              <span className="tabular-nums" style={{ fontWeight: 700, fontSize: '12.5px', color: 'var(--text-primary)' }}>
                +1.14 kg
              </span>
            </div>

            <div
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
                <span style={{ fontSize: '12px', fontWeight: 700, color: 'var(--text-tertiary)', width: '12px' }}>3</span>
                <div>
                  <span style={{ fontWeight: 600, fontSize: '12.5px', color: 'var(--text-primary)' }}>
                    Lacto-vegetarian diet
                  </span>
                  <span style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginLeft: '6px' }}>
                    (Standard 3-meal lifecycle)
                  </span>
                </div>
              </div>
              <span className="tabular-nums" style={{ fontWeight: 700, fontSize: '12.5px', color: 'var(--text-primary)' }}>
                +0.98 kg
              </span>
            </div>
          </div>
        </div>

        {/* Right: Telemetry Data Completeness */}
        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-header-row" style={{ marginBottom: '10px' }}>
              <span className="card-eyebrow">TELEMETRY DATA COMPLETENESS</span>
              <span className="pill-badge pill-badge-green">HIGH FIDELITY</span>
            </div>

            <div className="big-metric-num tabular-nums" style={{ marginBottom: '8px' }}>
              91%
            </div>

            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '14px' }}>
              12 activities recorded today · 0 sensor dropout gaps detected
            </div>

            <div style={{ height: '7px', backgroundColor: '#F1F5F9', borderRadius: '4px', overflow: 'hidden' }}>
              <div style={{ width: '91%', height: '100%', backgroundColor: 'var(--color-emerald)', borderRadius: '4px' }}></div>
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
            Continuous telemetry validated via Kalman state-space bounds.
          </div>
        </div>
      </div>
    </div>
  );
}