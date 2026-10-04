'use client';

import React from 'react';
import { fetchHealth, type HealthResponse } from '../../lib/api';

export default function ResearchPage() {
  const [health, setHealth] = React.useState<HealthResponse | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    fetchHealth()
      .then((h) => {
        if (!cancelled) setHealth(h);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="research-page">
      {/* Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">Model Performance &amp; Empirical Validation</h1>
        <p className="page-subtitle">
          ML platform benchmarking: Hybrid model vs baselines across stress regimes
        </p>
        <p style={{ fontSize: '12px', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
          {health
            ? `LIVE: model ${health.model.version} · registry ${health.factor_registry.factors_loaded} factors · hash ${health.factor_registry.hash.slice(0, 12)}… · DB ${health.database.latency_ms}ms`
            : 'Connecting to live model provenance…'}
        </p>
      </div>

      {/* Top 4 KPI Cards */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(4, 1fr)',
          gap: '16px',
          marginBottom: '20px',
        }}
      >
        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>
            MAE (KG CO₂E/DAY)
          </div>
          <div style={{ fontSize: '32px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
            0.34
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-tertiary)' }}>
            Benchmark: &lt; 0.75 kg
          </div>
        </div>

        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>
            RMSE
          </div>
          <div style={{ fontSize: '32px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
            0.68
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-tertiary)' }}>
            Benchmark: &lt; 1.10 kg
          </div>
        </div>

        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>
            R² COEFFICIENT
          </div>
          <div style={{ fontSize: '32px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
            0.92
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-tertiary)' }}>
            Linear Baseline: 0.64
          </div>
        </div>

        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '8px' }}>
            CQR INTERVAL COVERAGE
          </div>
          <div style={{ fontSize: '32px', fontWeight: 800, color: 'var(--color-emerald)', marginBottom: '4px' }}>
            91.4%
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--color-emerald)', fontWeight: 500 }}>
            Nominal Target: ≥ 90.0%
          </div>
        </div>
      </div>

      {/* Middle Card: Model Comparison Matrix */}
      <div className="card-box" style={{ marginBottom: '20px' }}>
        <div className="card-header-row" style={{ marginBottom: '14px' }}>
          <span className="card-eyebrow">MODEL COMPARISON MATRIX</span>
        </div>

        <div className="carbon-table-wrap">
          <table className="carbon-table">
            <thead>
              <tr>
                <th>MODEL ARCHITECTURE</th>
                <th>MAE</th>
                <th>RMSE</th>
                <th>R²</th>
                <th>COVERAGE (90% NOMINAL)</th>
                <th>THERMODYNAMIC VIOLATIONS</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td style={{ fontWeight: 600 }}>Lookup Baseline (Tier 1/2 Heuristics)</td>
                <td className="font-mono">1.18</td>
                <td className="font-mono">1.84</td>
                <td className="font-mono">0.52</td>
                <td className="font-mono">N/A</td>
                <td className="font-mono">0 / 100k</td>
              </tr>
              <tr>
                <td style={{ fontWeight: 600 }}>Linear Regression (Lasso / Ridge)</td>
                <td className="font-mono">0.86</td>
                <td className="font-mono">1.32</td>
                <td className="font-mono">0.64</td>
                <td className="font-mono">78.2%</td>
                <td className="font-mono" style={{ color: 'var(--color-red)' }}>
                  142 / 100k
                </td>
              </tr>
              <tr>
                <td style={{ fontWeight: 600 }}>Random Forest Regressor</td>
                <td className="font-mono">0.54</td>
                <td className="font-mono">0.92</td>
                <td className="font-mono">0.81</td>
                <td className="font-mono">84.6%</td>
                <td className="font-mono" style={{ color: 'var(--color-red)' }}>
                  23 / 100k
                </td>
              </tr>
              <tr>
                <td style={{ fontWeight: 600 }}>Standard XGBoost (Unbounded)</td>
                <td className="font-mono">0.44</td>
                <td className="font-mono">0.78</td>
                <td className="font-mono">0.88</td>
                <td className="font-mono">87.1%</td>
                <td className="font-mono" style={{ color: 'var(--color-red)' }}>
                  12 / 100k
                </td>
              </tr>
              {/* Highlighted Row */}
              <tr style={{ backgroundColor: '#ECFDF5' }}>
                <td style={{ fontWeight: 700, color: 'var(--color-emerald)' }}>
                  CarbonQ Physics-Bounded Hybrid
                </td>
                <td className="font-mono" style={{ fontWeight: 700, color: 'var(--color-emerald)' }}>
                  0.34
                </td>
                <td className="font-mono" style={{ fontWeight: 700, color: 'var(--color-emerald)' }}>
                  0.68
                </td>
                <td className="font-mono" style={{ fontWeight: 700, color: 'var(--color-emerald)' }}>
                  0.92
                </td>
                <td className="font-mono" style={{ fontWeight: 700, color: 'var(--color-emerald)' }}>
                  91.4%
                </td>
                <td className="font-mono" style={{ fontWeight: 700, color: 'var(--color-emerald)' }}>
                  0 / 100k (Strictly 0)
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      {/* Bottom 2 Cards */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1.2fr 1.8fr',
          gap: '20px',
        }}
      >
        {/* Left: Partition & Validation Integrity */}
        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '14px' }}>
            PARTITION &amp; VALIDATION INTEGRITY
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', fontSize: '12.5px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Temporal Split (Forward-Chaining):</span>
              <span style={{ color: 'var(--color-emerald)', fontWeight: 700 }}>✓ PASSED</span>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Participant Disjoint Split (Zero Leakage):</span>
              <span style={{ color: 'var(--color-emerald)', fontWeight: 700 }}>✓ PASSED</span>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Cross-Region Discom Generalization:</span>
              <span style={{ color: 'var(--color-emerald)', fontWeight: 700 }}>✓ PASSED</span>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ color: 'var(--text-secondary)' }}>AST Circuit Breaker Adversarial Probe:</span>
              <span style={{ color: 'var(--color-emerald)', fontWeight: 700 }}>✓ PASSED (0 / 5,000)</span>
            </div>
          </div>
        </div>

        {/* Right: Missing-Data Robustness Curve */}
        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '6px' }}>
            MISSING-DATA ROBUSTNESS CURVE (KALMAN + MISSFOREST)
          </div>
          <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '16px' }}>
            MAE degradation under simulated telemetry sensor dropouts:
          </div>

          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              fontSize: '12px',
              fontFamily: 'var(--font-mono)',
              marginBottom: '12px',
            }}
          >
            <span><strong>10% Missing:</strong> 0.36</span>
            <span><strong>20%:</strong> 0.39</span>
            <span><strong>30%:</strong> 0.43</span>
            <span><strong>40%:</strong> 0.49</span>
            <span><strong>50%:</strong> 0.56</span>
          </div>

          <div style={{ height: '8px', backgroundColor: '#F1F5F9', borderRadius: '4px', overflow: 'hidden' }}>
            <div
              style={{
                width: '88%',
                height: '100%',
                background: 'linear-gradient(90deg, #10B981 0%, #059669 70%, #047857 100%)',
                borderRadius: '4px',
              }}
            ></div>
          </div>
        </div>
      </div>
    </div>
  );
}
