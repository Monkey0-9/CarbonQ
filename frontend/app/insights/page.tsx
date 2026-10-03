'use client';

import React from 'react';

export default function InsightsPage() {
  return (
    <div className="insights-page">
      {/* Page Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">Emission Explanation &amp; Model Attributions</h1>
        <p className="page-subtitle">
          Multi-tier decomposition: Scientific Baseline + ML Adjustment = Hybrid Estimate
        </p>
      </div>

      {/* Top Box: Explanation & Decomposition */}
      <div className="card-box" style={{ marginBottom: '20px' }}>
        <div className="card-eyebrow" style={{ marginBottom: '10px' }}>
          YOUR EMISSION EXPLANATION
        </div>

        <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px', marginBottom: '20px' }}>
          <span style={{ fontSize: '38px', fontWeight: 800, letterSpacing: '-0.03em', color: 'var(--text-primary)' }}>
            5.42
          </span>
          <span style={{ fontSize: '24px', fontWeight: 700, color: 'var(--text-primary)' }}>
            kg CO₂e
          </span>
        </div>

        {/* 3-Box Decomposition equation */}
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
          {/* Box 1: Baseline */}
          <div>
            <div style={{ fontSize: '10.5px', fontWeight: 700, color: 'var(--text-tertiary)', letterSpacing: '0.06em', marginBottom: '6px' }}>
              SCIENTIFIC BASELINE (E_BASE)
            </div>
            <div style={{ fontSize: '26px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
              4.91 kg
            </div>
            <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>
              CEA &amp; ARAI Lookup
            </div>
          </div>

          {/* Plus */}
          <div style={{ fontSize: '20px', fontWeight: 700, color: 'var(--text-tertiary)', padding: '0 16px' }}>
            +
          </div>

          {/* Box 2: ML Residual */}
          <div>
            <div style={{ fontSize: '10.5px', fontWeight: 700, color: 'var(--text-tertiary)', letterSpacing: '0.06em', marginBottom: '6px' }}>
              ML RESIDUAL ADJUSTMENT (R̂)
            </div>
            <div style={{ fontSize: '26px', fontWeight: 800, color: 'var(--color-blue)', marginBottom: '4px' }}>
              +0.51 kg
            </div>
            <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>
              Weather &amp; Congestion Idling
            </div>
          </div>

          {/* Equals */}
          <div style={{ fontSize: '20px', fontWeight: 700, color: 'var(--text-tertiary)', padding: '0 16px' }}>
            =
          </div>

          {/* Box 3: Hybrid Estimate */}
          <div>
            <div style={{ fontSize: '10.5px', fontWeight: 700, color: 'var(--text-tertiary)', letterSpacing: '0.06em', marginBottom: '6px' }}>
              HYBRID ESTIMATE (Ê_TOTAL)
            </div>
            <div style={{ fontSize: '26px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
              5.42 kg
            </div>
            <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--color-emerald)' }}>
              Physics-Bounded
            </div>
          </div>
        </div>

        {/* Conformal Uncertainty Bracket */}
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
              CONFORMAL UNCERTAINTY BRACKET (90% FINITE-SAMPLE GUARANTEED)
            </span>
            <span className="pill-badge pill-badge-blue">CQR α=0.10</span>
          </div>

          {/* Bracket line with marker */}
          <div style={{ position: 'relative', margin: '24px 0 16px 0' }}>
            {/* Base line */}
            <div style={{ height: '3px', backgroundColor: '#CBD5E1', borderRadius: '2px', position: 'relative' }}>
              {/* Marker at 45% */}
              <div
                style={{
                  position: 'absolute',
                  left: '45%',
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

            {/* Labels under bracket */}
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginTop: '12px' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Lower Bound: <strong>4.71 kg</strong></span>
              <span style={{ fontWeight: 700, color: 'var(--text-primary)' }}>Point Estimate: 5.42 kg</span>
              <span style={{ color: 'var(--text-secondary)' }}>Upper Bound: <strong>6.28 kg</strong></span>
            </div>
          </div>

          <div style={{ fontSize: '11px', color: 'var(--text-tertiary)', marginTop: '8px' }}>
            Rule: Never hide uncertainty. Finite-sample valid without assuming Gaussianity or homoscedastic noise.
          </div>
        </div>
      </div>

      {/* Bottom Box: TreeSHAP Attributions */}
      <div className="card-box">
        <div className="card-header-row" style={{ marginBottom: '16px' }}>
          <span className="card-eyebrow">
            WHY DID THE RESIDUAL DEPART FROM BASELINE? (TREESHAP ATTRIBUTIONS)
          </span>
          <span className="pill-badge pill-badge-neutral">LIGHTGBM C++ ENGINE</span>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {/* Row 1 */}
          <div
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
                Traffic Congestion Idling Penalty
              </div>
              <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '2px' }}>
                Congestion index 1.35x vs nominal free-flow speed
              </div>
            </div>
            <div className="font-mono" style={{ fontSize: '14px', fontWeight: 700, color: 'var(--color-red)' }}>
              +0.34 kg
            </div>
          </div>

          {/* Row 2 */}
          <div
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
                Ambient Temperature HVAC Thermal Load
              </div>
              <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '2px' }}>
                32.0°C ambient temperature (Cooling Degree Day surge)
              </div>
            </div>
            <div className="font-mono" style={{ fontSize: '14px', fontWeight: 700, color: 'var(--color-red)' }}>
              +0.22 kg
            </div>
          </div>

          {/* Row 3 */}
          <div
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
                Co-Occupant Baseload Sharing
              </div>
              <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '2px' }}>
                2 occupants sharing home baseload electricity
              </div>
            </div>
            <div className="font-mono" style={{ fontSize: '14px', fontWeight: 700, color: 'var(--color-emerald)' }}>
              -0.05 kg
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
