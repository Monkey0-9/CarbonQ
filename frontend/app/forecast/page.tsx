'use client';

import React, { useEffect, useState } from 'react';
import { fetchForecastEvaluation, fetchSevenDayForecast } from '../../lib/api';
import {
  ForecastEvaluationResponse,
  SevenDayForecastResponse,
} from '../../types/carbon';

function fmt(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return value.toFixed(digits);
}

interface ChartPoint {
  date: string;
  displayDate: string;
  isFuture: boolean;
  isToday: boolean;
  value: number;
  lower?: number;
  upper?: number;
  width?: number;
  isImputed?: boolean;
  dataQuality?: string;
}

export default function ForecastPage() {
  const [forecastData, setForecastData] = useState<SevenDayForecastResponse | null>(null);
  const [evaluationData, setEvaluationData] = useState<ForecastEvaluationResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [hoveredPoint, setHoveredPoint] = useState<ChartPoint | null>(null);
  const [selectedHorizonTab, setSelectedHorizonTab] = useState<'chart' | 'table'>('chart');
  const cqrMetrics = evaluationData?.overall_models?.carbonq_forecast_cqr;
  const persistenceMetrics = evaluationData?.overall_models?.persistence_naive_baseline;
  const evaluatedCount = evaluationData?.evaluated_sample_count;

  useEffect(() => {
    async function loadData() {
      setLoading(true);
      setError(null);
      try {
        const [fc, ev] = await Promise.all([
          fetchSevenDayForecast(),
          fetchForecastEvaluation().catch(() => null),
        ]);
        setForecastData(fc);
        setEvaluationData(ev);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load forecast');
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  // Format dates for display
  const formatDateLabel = (dStr: string) => {
    try {
      const parts = dStr.split('-');
      if (parts.length === 3) {
        const d = new Date(parseInt(parts[0]), parseInt(parts[1]) - 1, parseInt(parts[2]));
        return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
      }
      return dStr;
    } catch {
      return dStr;
    }
  };

  // Combine historical and forecast series for the chart
  const chartPoints: ChartPoint[] = [];
  if (forecastData) {
    const hist = forecastData.historical || [];
    hist.forEach((h, idx) => {
      chartPoints.push({
        date: h.date,
        displayDate: formatDateLabel(h.date),
        isFuture: false,
        isToday: idx === hist.length - 1,
        value: h.co2e !== undefined ? h.co2e : (h.observed_co2e || 0),
        isImputed: h.is_imputed,
        dataQuality: h.data_quality,
      });
    });

    const fc = forecastData.forecast || [];
    fc.forEach((f) => {
      chartPoints.push({
        date: f.date,
        displayDate: formatDateLabel(f.date),
        isFuture: true,
        isToday: false,
        value: f.predicted_co2e,
        lower: f.lower_bound,
        upper: f.upper_bound,
        width: f.interval_width,
      });
    });
  }

  // Calculate chart layout bounds
  const values = chartPoints.map((p) => p.value);
  const uppers = chartPoints.filter((p) => p.upper !== undefined).map((p) => p.upper as number);
  const lowers = chartPoints.filter((p) => p.lower !== undefined).map((p) => p.lower as number);
  const allY = [...values, ...uppers, ...lowers];
  const minY = Math.max(0, Math.floor((Math.min(...(allY.length ? allY : [0])) - 1) * 2) / 2);
  const maxY = Math.ceil((Math.max(...(allY.length ? allY : [12])) + 1.5) * 2) / 2;
  const yRange = maxY - minY || 10;

  // SVG coordinate calculations
  const svgWidth = 860;
  const svgHeight = 280;
  const padLeft = 55;
  const padRight = 35;
  const padTop = 25;
  const padBottom = 40;
  const chartW = svgWidth - padLeft - padRight;
  const chartH = svgHeight - padTop - padBottom;

  const getX = (idx: number) => {
    if (chartPoints.length <= 1) return padLeft + chartW / 2;
    return padLeft + (idx / (chartPoints.length - 1)) * chartW;
  };

  const getY = (val: number) => {
    return padTop + chartH - ((val - minY) / yRange) * chartH;
  };

  // Build SVG path segments
  const todayIdx = chartPoints.findIndex((p) => p.isToday);
  const histPoints = chartPoints.slice(0, todayIdx + 1);
  const futurePoints = chartPoints.slice(todayIdx);

  const histPath = histPoints
    .map((p, idx) => `${idx === 0 ? 'M' : 'L'} ${getX(idx)} ${getY(p.value)}`)
    .join(' ');

  const futurePath = futurePoints
    .map((p, idx) => `${idx === 0 ? 'M' : 'L'} ${getX(todayIdx + idx)} ${getY(p.value)}`)
    .join(' ');

  // Prediction interval polygon ribbon
  let ribbonPolygon = '';
  if (futurePoints.length > 1) {
    const upperCoords: string[] = [];
    const lowerCoords: string[] = [];
    futurePoints.forEach((p, idx) => {
      const x = getX(todayIdx + idx);
      const topY = getY(p.upper !== undefined ? p.upper : p.value);
      const botY = getY(p.lower !== undefined ? p.lower : p.value);
      upperCoords.push(`${x},${topY}`);
      lowerCoords.unshift(`${x},${botY}`);
    });
    ribbonPolygon = `${upperCoords.join(' ')} ${lowerCoords.join(' ')}`;
  }

  // Upper and lower boundary lines
  const upperLinePath = futurePoints
    .map((p, idx) => {
      const y = getY(p.upper !== undefined ? p.upper : p.value);
      return `${idx === 0 ? 'M' : 'L'} ${getX(todayIdx + idx)} ${y}`;
    })
    .join(' ');

  const lowerLinePath = futurePoints
    .map((p, idx) => {
      const y = getY(p.lower !== undefined ? p.lower : p.value);
      return `${idx === 0 ? 'M' : 'L'} ${getX(todayIdx + idx)} ${y}`;
    })
    .join(' ');

  const yTicks = [
    minY,
    minY + yRange * 0.25,
    minY + yRange * 0.5,
    minY + yRange * 0.75,
    maxY,
  ];

  return (
    <div className="forecast-page">
      {/* Page Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">7-Day Forward Carbon Projection</h1>
        <p className="page-subtitle">
          Multi-horizon predictive inference calibrated with 90% Conformal Quantile Regression (CQR)
        </p>
      </div>

      {error && (
        <div
          role="alert"
          style={{
            backgroundColor: '#FEF2F2',
            border: '1px solid #FECACA',
            color: '#B91C1C',
            padding: '12px 18px',
            borderRadius: 'var(--radius-sm)',
            marginBottom: '18px',
            fontSize: '13px',
            fontWeight: 600,
          }}
        >
          {error}
        </div>
      )}

      {/* Main Forecast Visualization Card */}
      <div className="card-box" style={{ marginBottom: '22px' }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '10px',
            marginBottom: '18px',
          }}
        >
          <div>
            <div className="card-eyebrow">VERIFIED MULTI-HORIZON INFERENCE</div>
            <h2 style={{ fontSize: '15px', fontWeight: 700, marginTop: '2px' }}>
              Observed Historical vs 7-Day Predicted CO₂e (kg/day)
            </h2>
          </div>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            <span className="pill-badge pill-badge-neutral">
              Coverage: {forecastData?.nominal_coverage_pct || 90}% CQR
            </span>
            <span
              className={`pill-badge ${
                evaluationData?.validation_status === 'Pass'
                  ? 'pill-badge-green'
                  : 'pill-badge-neutral'
              }`}
            >
              {evaluationData?.validation_status === 'Pass'
                ? 'Calibration Validated (Pass)'
                : 'Calibration Pending'}
            </span>
            <div style={{ display: 'flex', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)' }}>
              <button
                className={`btn-outline ${selectedHorizonTab === 'chart' ? 'btn-solid-dark' : ''}`}
                style={{ padding: '4px 10px', fontSize: '11px', border: 'none' }}
                onClick={() => setSelectedHorizonTab('chart')}
              >
                Chart
              </button>
              <button
                className={`btn-outline ${selectedHorizonTab === 'table' ? 'btn-solid-dark' : ''}`}
                style={{ padding: '4px 10px', fontSize: '11px', border: 'none' }}
                onClick={() => setSelectedHorizonTab('table')}
              >
                Horizon Table
              </button>
            </div>
          </div>
        </div>

        {forecastData?.cold_start_warning && (
          <div
            style={{
              padding: '10px 14px',
              backgroundColor: '#FEF3C7',
              border: '1px solid #F59E0B',
              borderRadius: 'var(--radius-sm)',
              marginBottom: '16px',
              display: 'flex',
              alignItems: 'center',
              gap: '10px',
              fontSize: '12px',
              color: '#92400E',
            }}
          >
            <span style={{ fontWeight: 700 }}>⚠ Sparse History Notice:</span>
            <span>
              Fewer than 3 observed daily activity records exist in your account. The past 7-day baseline has been initialized using our calibrated urban commuter reference prior ({forecastData.history_coverage_pct}% observed). As you log activities, your historical baseline will automatically update to 100% empirical observation.
            </span>
          </div>
        )}

        {loading ? (
          <div
            style={{
              height: '280px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--text-tertiary)',
              fontSize: '13px',
            }}
          >
            Loading 7-day multi-horizon projection and conformal bands...
          </div>
        ) : selectedHorizonTab === 'chart' ? (
          <div style={{ position: 'relative', width: '100%', height: `${svgHeight}px` }}>
            <svg
              viewBox={`0 0 ${svgWidth} ${svgHeight}`}
              role="img"
              aria-label="Observed historical emissions with seven-day predicted values and a 90% conformal interval band"
              style={{ width: '100%', height: '100%', overflow: 'visible' }}
            >
              <defs>
                <linearGradient id="forecastBandGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#2563EB" stopOpacity="0.28" />
                  <stop offset="100%" stopColor="#2563EB" stopOpacity="0.06" />
                </linearGradient>
              </defs>

              {/* Horizontal Grid Lines & Y-Axis Numeric Labels */}
              {yTicks.map((yVal, i) => {
                const yPos = getY(yVal);
                return (
                  <g key={`y-tick-${i}`}>
                    <line
                      x1={padLeft}
                      y1={yPos}
                      x2={svgWidth - padRight}
                      y2={yPos}
                      stroke="#E2E8F0"
                      strokeWidth="1"
                      strokeDasharray="2,2"
                    />
                    <text
                      x={padLeft - 10}
                      y={yPos + 4}
                      textAnchor="end"
                      fill="#64748B"
                      fontSize="10.5"
                      fontFamily="var(--font-mono)"
                    >
                      {yVal.toFixed(1)}
                    </text>
                  </g>
                );
              })}

              {/* Y-Axis Title */}
              <text
                x={12}
                y={padTop + chartH / 2}
                textAnchor="middle"
                transform={`rotate(-90 12 ${padTop + chartH / 2})`}
                fill="#64748B"
                fontSize="10.5"
                fontWeight="600"
              >
                Emissions (kg CO₂e/day)
              </text>

              {/* Conformal Prediction Ribbon */}
              {ribbonPolygon && (
                <polygon points={ribbonPolygon} fill="url(#forecastBandGrad)" />
              )}

              {/* Upper & Lower Boundary Dashed Lines */}
              {upperLinePath && (
                <path
                  d={upperLinePath}
                  fill="none"
                  stroke="#3B82F6"
                  strokeWidth="1.2"
                  strokeDasharray="3,3"
                  opacity="0.85"
                />
              )}
              {lowerLinePath && (
                <path
                  d={lowerLinePath}
                  fill="none"
                  stroke="#3B82F6"
                  strokeWidth="1.2"
                  strokeDasharray="3,3"
                  opacity="0.85"
                />
              )}

              {/* Today Vertical Origin Divider */}
              {todayIdx >= 0 && (
                <g>
                  <line
                    x1={getX(todayIdx)}
                    y1={padTop - 5}
                    x2={getX(todayIdx)}
                    y2={padTop + chartH + 5}
                    stroke="#0F172A"
                    strokeWidth="1.5"
                    strokeDasharray="4,4"
                  />
                  <rect
                    x={getX(todayIdx) - 34}
                    y={padTop - 18}
                    width="68"
                    height="16"
                    rx="3"
                    fill="#0F172A"
                  />
                  <text
                    x={getX(todayIdx)}
                    y={padTop - 6}
                    textAnchor="middle"
                    fill="#FFFFFF"
                    fontSize="9.5"
                    fontWeight="700"
                    fontFamily="var(--font-mono)"
                  >
                    TODAY
                  </text>
                </g>
              )}

              {/* Observed Historical Line */}
              {histPath && (
                <path
                  d={histPath}
                  fill="none"
                  stroke="#0F172A"
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}

              {/* Predicted Future Line */}
              {futurePath && (
                <path
                  d={futurePath}
                  fill="none"
                  stroke="#2563EB"
                  strokeWidth="2.5"
                  strokeDasharray="6,4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}

              {/* Data Point Circles and X-Axis Labels */}
              {chartPoints.map((p, idx) => {
                const x = getX(idx);
                const y = getY(p.value);
                const isHovered = hoveredPoint?.date === p.date;

                return (
                  <g key={`pt-${p.date}`}>
                    {/* X-axis date label */}
                    <text
                      x={x}
                      y={padTop + chartH + 20}
                      textAnchor="middle"
                      fill={p.isToday ? '#0F172A' : '#64748B'}
                      fontWeight={p.isToday ? '800' : '500'}
                      fontSize="10"
                      fontFamily="var(--font-mono)"
                    >
                      {p.displayDate}
                    </text>

                    {/* Point Circle */}
                    <circle
                      cx={x}
                      cy={y}
                      r={p.isToday ? 5.5 : isHovered ? 5 : 3.5}
                      fill={p.isFuture ? '#2563EB' : '#0F172A'}
                      stroke="#FFFFFF"
                      strokeWidth={p.isToday ? 2 : 1.5}
                      style={{ cursor: 'pointer', transition: 'r 0.15s ease' }}
                      onMouseEnter={() => setHoveredPoint(p)}
                      onMouseLeave={() => setHoveredPoint(null)}
                    />
                  </g>
                );
              })}
            </svg>

            {/* Accessible Interactive Floating Tooltip */}
            {hoveredPoint && (
              <div
                style={{
                  position: 'absolute',
                  top: '12px',
                  right: '18px',
                  backgroundColor: '#FFFFFF',
                  border: '1px solid var(--border-color)',
                  boxShadow: '0 4px 12px rgba(0,0,0,0.08)',
                  borderRadius: 'var(--radius-sm)',
                  padding: '10px 14px',
                  fontSize: '12px',
                  minWidth: '190px',
                  pointerEvents: 'none',
                  zIndex: 20,
                }}
              >
                <div
                  style={{
                    fontWeight: 700,
                    marginBottom: '4px',
                    color: hoveredPoint.isFuture ? '#2563EB' : '#0F172A',
                    display: 'flex',
                    justifyContent: 'space-between',
                  }}
                >
                  <span>{hoveredPoint.displayDate}</span>
                  <span style={{ fontSize: '10.5px', textTransform: 'uppercase' }}>
                    {hoveredPoint.isFuture
                      ? 'Predicted'
                      : hoveredPoint.isToday
                      ? 'Today'
                      : 'Observed'}
                  </span>
                </div>
                <div style={{ fontSize: '15px', fontWeight: 800, color: 'var(--text-primary)' }}>
                  {hoveredPoint.value.toFixed(2)} kg CO₂e
                </div>
                {hoveredPoint.isFuture && hoveredPoint.lower !== undefined && hoveredPoint.upper !== undefined && (
                  <div
                    style={{
                      marginTop: '6px',
                      paddingTop: '6px',
                      borderTop: '1px solid var(--border-subtle)',
                      fontSize: '11px',
                      color: 'var(--text-secondary)',
                    }}
                  >
                    <div>
                      <strong>90% CQR Band:</strong> [{hoveredPoint.lower.toFixed(2)} – {hoveredPoint.upper.toFixed(2)}] kg
                    </div>
                    <div>
                      <strong>Band Width:</strong> {hoveredPoint.width?.toFixed(2)} kg
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          /* Multi-Horizon Table View */
          <div style={{ overflowX: 'auto' }}>
            <table
              style={{
                width: '100%',
                borderCollapse: 'collapse',
                textAlign: 'left',
                fontSize: '12.5px',
              }}
            >
              <thead>
                <tr
                  style={{
                    borderBottom: '1px solid var(--border-color)',
                    color: 'var(--text-tertiary)',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '11px',
                  }}
                >
                  <th style={{ padding: '8px 12px' }}>HORIZON</th>
                  <th style={{ padding: '8px 12px' }}>PROJECTED DATE</th>
                  <th style={{ padding: '8px 12px' }}>PREDICTED (KG)</th>
                  <th style={{ padding: '8px 12px' }}>90% CONFORMAL BAND</th>
                  <th style={{ padding: '8px 12px' }}>INTERVAL WIDTH</th>
                  <th style={{ padding: '8px 12px' }}>BENCHMARK MAE</th>
                  <th style={{ padding: '8px 12px' }}>HISTORICAL COVERAGE</th>
                </tr>
              </thead>
              <tbody>
                {forecastData?.forecast.map((fc) => {
                  const hMetric = evaluationData?.by_horizon?.[`day_${fc.horizon}`];
                  return (
                    <tr
                      key={`table-h-${fc.horizon}`}
                      style={{ borderBottom: '1px solid var(--border-subtle)' }}
                    >
                      <td style={{ padding: '9px 12px', fontWeight: 700 }}>Day +{fc.horizon}</td>
                      <td style={{ padding: '9px 12px' }}>{fc.date}</td>
                      <td style={{ padding: '9px 12px', fontWeight: 700, color: 'var(--color-blue)' }}>
                        {fc.predicted_co2e.toFixed(3)} kg
                      </td>
                      <td style={{ padding: '9px 12px', fontFamily: 'var(--font-mono)' }}>
                        [{fc.lower_bound.toFixed(2)} – {fc.upper_bound.toFixed(2)}] kg
                      </td>
                      <td style={{ padding: '9px 12px', color: 'var(--text-secondary)' }}>
                        ±{(fc.interval_width / 2).toFixed(2)} kg ({fc.interval_width.toFixed(2)} kg)
                      </td>
                      <td style={{ padding: '9px 12px' }}>
                        {hMetric ? `${hMetric.forecast_mae} kg` : '—'}
                      </td>
                      <td style={{ padding: '9px 12px', color: 'var(--color-emerald)', fontWeight: 600 }}>
                        {hMetric ? `${hMetric.coverage_pct}%` : '—'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Legend */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '24px',
            marginTop: '16px',
            paddingTop: '14px',
            borderTop: '1px solid var(--border-subtle)',
            fontSize: '12px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span
              style={{
                width: '18px',
                height: '3px',
                backgroundColor: '#0F172A',
                borderRadius: '2px',
              }}
            />
            <span style={{ color: 'var(--text-secondary)' }}>Observed Historical Baseline</span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span
              style={{
                width: '18px',
                height: '3px',
                backgroundColor: '#2563EB',
                borderTop: '1px dashed #2563EB',
              }}
            />
            <span style={{ color: 'var(--text-secondary)' }}>
              7-Day LightGBM Multi-Horizon Forecast
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span
              style={{
                width: '18px',
                height: '10px',
                backgroundColor: 'rgba(37, 99, 235, 0.22)',
                borderRadius: '2px',
                border: '1px solid #3B82F6',
              }}
            />
            <span style={{ color: 'var(--text-secondary)' }}>
              90% CQR Conformal Uncertainty Ribbon
            </span>
          </div>
        </div>
      </div>

      {/* 4 Bottom KPI Analytics Cards */}
      <div className="grid-4" style={{ marginBottom: '22px' }}>
        {/* Card 1: 7-Day Cumulative */}
        <div className="card-box">
          <div className="card-eyebrow">CUMULATIVE 7-DAY EMISSIONS</div>
          <div
            style={{
              fontSize: '28px',
              fontWeight: 800,
              color: 'var(--text-primary)',
              marginTop: '6px',
            }}
          >
            {forecastData ? forecastData.cumulative_projected_co2e.toFixed(1) : '—'}{' '}
            <span style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-secondary)' }}>
              kg CO₂e
            </span>
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '4px' }}>
            {forecastData
              ? `Avg ${(forecastData.cumulative_projected_co2e / 7).toFixed(2)} kg/day across next week`
              : 'No forecast available'}
          </div>
        </div>

        {/* Card 2: Backtested Error */}
        <div className="card-box">
          <div className="card-eyebrow">BACKTESTED MODEL ERROR (MAE)</div>
          <div
            style={{
              fontSize: '28px',
              fontWeight: 800,
              color: 'var(--color-blue)',
              marginTop: '6px',
            }}
          >
            {fmt(cqrMetrics?.mae_kg)}{' '}
            <span style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-secondary)' }}>
              kg
            </span>
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '4px' }}>
            {cqrMetrics
              ? `RMSE ${fmt(cqrMetrics.rmse_kg)} kg (WAPE ${fmt(cqrMetrics.wape_pct, 1)}%)`
              : 'Backtest unavailable'}
          </div>
        </div>

        {/* Card 3: Conformal Coverage */}
        <div className="card-box">
          <div className="card-eyebrow">EMPIRICAL CQR COVERAGE</div>
          <div
            style={{
              fontSize: '28px',
              fontWeight: 800,
              color: 'var(--color-emerald)',
              marginTop: '6px',
            }}
          >
            {evaluationData ? `${fmt(evaluationData.empirical_coverage_pct, 1)}%` : '—'}
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '4px' }}>
            {evaluationData
              ? `Nominal guarantee: 90.0% (${evaluationData.validation_status})`
              : 'Coverage evaluation unavailable'}
          </div>
        </div>

        {/* Card 4: Baseline Advantage */}
        <div className="card-box">
          <div className="card-eyebrow">VS PERSISTENCE NAÏVE BASELINE</div>
          <div
            style={{
              fontSize: '28px',
              fontWeight: 800,
              color: 'var(--color-emerald)',
              marginTop: '6px',
            }}
          >
            {evaluationData?.relative_advantage?.mae_reduction_vs_persistence_pct != null
              ? `+${fmt(evaluationData.relative_advantage.mae_reduction_vs_persistence_pct, 1)}%`
              : '—'}
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '4px' }}>
            {persistenceMetrics
              ? `Persistence MAE: ${fmt(persistenceMetrics.mae_kg)} kg`
              : 'Persistence baseline unavailable'}
          </div>
        </div>
      </div>

      {/* Model Provenance & Verification Audit Card */}
      <div className="card-box">
        <div className="card-eyebrow" style={{ marginBottom: '12px' }}>
          SCIENTIFIC PROVENANCE &amp; BACKTESTING AUDIT
        </div>
        <div className="grid-3" style={{ fontSize: '12px' }}>
          <div>
            <span style={{ color: 'var(--text-secondary)' }}>Model Registry Version: </span>
            <span className="font-mono" style={{ fontWeight: 600 }}>
              {forecastData?.model_version || 'carbonq-forecast-cqr:v1.0.0'}
            </span>
          </div>
          <div>
            <span style={{ color: 'var(--text-secondary)' }}>Evaluation Sample Count: </span>
            <span style={{ fontWeight: 600 }}>
              {evaluatedCount != null ? `${evaluatedCount.toLocaleString()} forecast points` : '—'}
            </span>
          </div>
          <div>
            <span style={{ color: 'var(--text-secondary)' }}>Evaluation Period: </span>
            <span style={{ fontWeight: 600 }}>
              {evaluationData?.evaluation_period || '—'}
            </span>
          </div>
          <div>
            <span style={{ color: 'var(--text-secondary)' }}>Dataset SHA-256: </span>
            <span className="font-mono" style={{ fontWeight: 600 }}>
              {evaluationData?.dataset_sha256
                ? `${evaluationData.dataset_sha256.slice(0, 16)}...`
                : '—'}
            </span>
          </div>
          <div>
            <span style={{ color: 'var(--text-secondary)' }}>Runtime Data Source: </span>
            <span style={{ fontWeight: 600, color: 'var(--color-emerald)' }}>
              {forecastData?.data_source === 'user_database'
                ? 'User Activity Ledger (PostgreSQL)'
                : 'Calibrated Reference Prior (Urban Cohort)'}
            </span>
          </div>
          <div>
            <span style={{ color: 'var(--text-secondary)' }}>Freshness Timestamp: </span>
            <span className="font-mono" style={{ color: 'var(--text-secondary)' }}>
              {forecastData?.freshness_timestamp
                ? new Date(forecastData.freshness_timestamp).toLocaleString()
                : 'Live'}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
