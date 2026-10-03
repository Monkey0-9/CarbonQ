'use client';

import React, { useState } from 'react';

export default function ForecastPage() {
  const [hoveredPoint, setHoveredPoint] = useState<{
    label: string;
    value: string;
    band?: string;
  } | null>(null);

  return (
    <div className="forecast-page">
      {/* Page Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">7-Day Forward Carbon Projection</h1>
        <p className="page-subtitle">
          Analytical forecast with Conformal Quantile Regression (CQR) prediction interval
        </p>
      </div>

      {/* Main Forecast Card */}
      <div className="card-box" style={{ marginBottom: '20px' }}>
        <div className="card-header-row" style={{ marginBottom: '20px' }}>
          <h2 style={{ fontSize: '13.5px', fontWeight: 700, color: 'var(--text-primary)' }}>
            Observed Historical vs 7-Day Predicted CO₂e (kg/day)
          </h2>
          <span className="pill-badge pill-badge-neutral">Horizon: 7 Days</span>
        </div>

        {/* Forecast Chart */}
        <div style={{ position: 'relative', width: '100%', height: '260px' }}>
          <svg
            viewBox="0 0 800 240"
            style={{ width: '100%', height: '100%', overflow: 'visible' }}
          >
            <defs>
              <linearGradient id="forecastBandGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#3B82F6" stopOpacity="0.22" />
                <stop offset="100%" stopColor="#3B82F6" stopOpacity="0.05" />
              </linearGradient>
            </defs>

            {/* Subtle horizontal grid lines */}
            <line x1="40" y1="60" x2="760" y2="60" stroke="#F1F5F9" strokeWidth="1" />
            <line x1="40" y1="120" x2="760" y2="120" stroke="#F1F5F9" strokeWidth="1" />
            <line x1="40" y1="180" x2="760" y2="180" stroke="#F1F5F9" strokeWidth="1" />

            {/* Vertical divider at Today (Oct 02) -> x = 400 */}
            <line
              x1="400"
              y1="30"
              x2="400"
              y2="210"
              stroke="#94A3B8"
              strokeWidth="1.5"
              strokeDasharray="4,4"
            />

            {/* Conformal prediction ribbon (from x=400 to x=760) */}
            <polygon
              points="400,128 460,110 520,95 580,102 640,85 700,88 760,82 760,42 700,48 640,40 580,56 520,50 460,68 400,128"
              fill="url(#forecastBandGrad)"
            />

            {/* Observed historical line (x=60 to x=400) */}
            <polyline
              points="60,150 145,135 230,145 315,125 360,138 400,128"
              fill="none"
              stroke="#0F172A"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />

            {/* Predicted future line (x=400 to x=760, dashed blue) */}
            <polyline
              points="400,128 460,90 520,74 580,78 640,62 700,66 760,60"
              fill="none"
              stroke="#2563EB"
              strokeWidth="2.5"
              strokeDasharray="6,4"
              strokeLinecap="round"
              strokeLinejoin="round"
            />

            {/* Historical dots */}
            <circle cx="60" cy="150" r="3" fill="#0F172A" />
            <circle cx="145" cy="135" r="3" fill="#0F172A" />
            <circle cx="230" cy="145" r="3" fill="#0F172A" />
            <circle cx="315" cy="125" r="3" fill="#0F172A" />
            <circle cx="360" cy="138" r="3" fill="#0F172A" />

            {/* Today Dot (prominent) */}
            <circle
              cx="400"
              cy="128"
              r="5.5"
              fill="#0F172A"
              stroke="#FFFFFF"
              strokeWidth="2"
              style={{ cursor: 'pointer' }}
              onMouseEnter={() =>
                setHoveredPoint({
                  label: 'Today (Oct 02)',
                  value: '5.42 kg CO₂e',
                  band: '[4.71 — 6.28] kg',
                })
              }
              onMouseLeave={() => setHoveredPoint(null)}
            />

            {/* Future point markers */}
            <circle
              cx="520"
              cy="74"
              r="3.5"
              fill="#2563EB"
              style={{ cursor: 'pointer' }}
              onMouseEnter={() =>
                setHoveredPoint({
                  label: 'Oct 05 (Predicted)',
                  value: '5.85 kg CO₂e',
                  band: '[4.80 — 6.70] kg',
                })
              }
              onMouseLeave={() => setHoveredPoint(null)}
            />
            <circle
              cx="760"
              cy="60"
              r="3.5"
              fill="#2563EB"
              style={{ cursor: 'pointer' }}
              onMouseEnter={() =>
                setHoveredPoint({
                  label: 'Oct 09 (Horizon)',
                  value: '6.12 kg CO₂e',
                  band: '[5.05 — 7.20] kg',
                })
              }
              onMouseLeave={() => setHoveredPoint(null)}
            />
          </svg>

          {/* X-axis date labels */}
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              fontSize: '11px',
              fontFamily: 'var(--font-mono)',
              color: 'var(--text-tertiary)',
              padding: '0 20px',
              marginTop: '4px',
            }}
          >
            <span>Sep 25 (Past)</span>
            <span>Sep 28</span>
            <span style={{ fontWeight: 700, color: 'var(--text-primary)' }}>Oct 02 (Today)</span>
            <span>Oct 05</span>
            <span>Oct 09 (Forecast Horizon)</span>
          </div>

          {/* Hover tooltip */}
          {hoveredPoint && (
            <div
              style={{
                position: 'absolute',
                top: '12px',
                right: '20px',
                backgroundColor: '#0F172A',
                color: '#FFFFFF',
                padding: '6px 10px',
                borderRadius: '6px',
                fontSize: '11.5px',
                fontFamily: 'var(--font-mono)',
              }}
            >
              <div>{hoveredPoint.label}: <strong>{hoveredPoint.value}</strong></div>
              {hoveredPoint.band && (
                <div style={{ color: '#94A3B8', fontSize: '10.5px' }}>
                  90% CQR: {hoveredPoint.band}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* 4 Bottom KPI Stat Cards in a grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(4, 1fr)',
          gap: '16px',
        }}
      >
        <div className="card-box" style={{ padding: '16px 20px' }}>
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>
            FORECAST HORIZON
          </div>
          <div style={{ fontSize: '20px', fontWeight: 800, color: 'var(--text-primary)' }}>
            7 Days
          </div>
        </div>

        <div className="card-box" style={{ padding: '16px 20px' }}>
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>
            FORECASTING MODEL
          </div>
          <div style={{ fontSize: '20px', fontWeight: 800, color: 'var(--text-primary)' }}>
            Hybrid-XGB v1.3
          </div>
        </div>

        <div className="card-box" style={{ padding: '16px 20px' }}>
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>
            TRAINING DATA
          </div>
          <div style={{ fontSize: '20px', fontWeight: 800, color: 'var(--text-primary)' }}>
            Dataset v2.1
          </div>
        </div>

        <div className="card-box" style={{ padding: '16px 20px' }}>
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>
            INTERVAL COVERAGE
          </div>
          <div style={{ fontSize: '20px', fontWeight: 800, color: 'var(--color-emerald)' }}>
            91.4% (Pass)
          </div>
        </div>
      </div>
    </div>
  );
}
