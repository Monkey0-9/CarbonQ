'use client';

import React, { useEffect, useState } from 'react';
import { fetchForecastEvaluation, fetchSevenDayForecast } from '../../lib/api';
import {
  ForecastEvaluationResponse,
  SevenDayForecastResponse,
} from '../../types/carbon';
import { ForecastManifold3D } from '../../components/three/ForecastManifold3D';
import { QuantTrajectory2DChart } from '../../components/charts/QuantTrajectory2DChart';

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
  const [selectedHorizonTab, setSelectedHorizonTab] = useState<'3d' | 'chart' | 'table'>('3d');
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
            <div className="segmented-control">
              <button
                type="button"
                className={`segmented-btn ${selectedHorizonTab === '3d' ? 'active' : ''}`}
                onClick={() => setSelectedHorizonTab('3d')}
              >
                3D Manifold
              </button>
              <button
                type="button"
                className={`segmented-btn ${selectedHorizonTab === 'chart' ? 'active' : ''}`}
                onClick={() => setSelectedHorizonTab('chart')}
              >
                2D Chart
              </button>
              <button
                type="button"
                className={`segmented-btn ${selectedHorizonTab === 'table' ? 'active' : ''}`}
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
        ) : selectedHorizonTab === '3d' ? (
          <ForecastManifold3D points={chartPoints} />
        ) : selectedHorizonTab === 'chart' ? (
          <QuantTrajectory2DChart points={chartPoints} height={410} />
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
                backgroundColor: 'var(--text-primary)',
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
                backgroundColor: 'var(--climate-baseline)',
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
                backgroundColor: 'var(--climate-conformal-fill)',
                borderRadius: '2px',
                border: '1px solid var(--climate-conformal-border)',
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
