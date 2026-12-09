'use client';

import React, { useEffect, useState } from 'react';
import { evaluateScenario, fetchFactorRegistry, ApiError } from '../../lib/api';
import { EmissionFactorMetadata } from '../../types/carbon';

interface ScenarioMode {
  id: string;
  factorId: string;
  name: string;
  factor: number;
  subtitle: string;
  authority: string;
}

const BASELINE_FACTOR_ID = 'trans_car_petrol_compact_arai2024';
const BASELINE_FACTOR = 0.142;

// Static values are loading/offline fallbacks only; once /api/v1/factors
// answers, every coefficient below is replaced by the certified registry value.
const scenarioModes: ScenarioMode[] = [
  {
    id: 'metro',
    factorId: 'trans_metro_bmrcl_dmrc',
    name: 'Metro Rail Transit',
    factor: 0.038,
    subtitle: 'Urban Transit Electric Grid',
    authority: 'BMRCL Metro Disclosures',
  },
  {
    id: 'ev2w',
    factorId: 'trans_2w_ev_grid2024',
    name: 'Electric 2-Wheeler (EV)',
    factor: 0.0229,
    subtitle: 'Grid Powered 2-Wheeler',
    authority: 'ARAI / CEA Grid Lifecycle',
  },
  {
    id: 'bus',
    factorId: 'trans_bus_urban_diesel',
    name: 'Urban Diesel Bus',
    factor: 0.028,
    subtitle: 'Avg Occupancy 40 passengers',
    authority: 'Urban Public Transit Bus Factors',
  },
  {
    id: 'active',
    factorId: 'trans_active_mobility',
    name: 'Active Mobility (Bicycle / Walk)',
    factor: 0.0,
    subtitle: 'Zero direct tailpipe emissions',
    authority: 'GHG Protocol Corporate Standard',
  },
];

export default function WhatIfPage() {
  const [distance, setDistance] = useState<number>(18.0);
  const [selectedScenario, setSelectedScenario] = useState<ScenarioMode>(scenarioModes[0]);
  const [apiDelta, setApiDelta] = useState<{ delta: number; pct: number; current: number; scenario: number } | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [registry, setRegistry] = useState<Record<string, EmissionFactorMetadata> | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchFactorRegistry()
      .then((res) => {
        if (cancelled) return;
        const map: Record<string, EmissionFactorMetadata> = {};
        for (const factor of res.factors) map[factor.id] = factor;
        setRegistry(map);
      })
      .catch(() => {
        // Registry unreachable: fall back to the static coefficients above.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const factorValue = (factorId: string, fallback: number) =>
    registry?.[factorId]?.co2e_factor ?? fallback;

  const baselineFactor = factorValue(BASELINE_FACTOR_ID, BASELINE_FACTOR);
  const scenarioFactor = factorValue(selectedScenario.factorId, selectedScenario.factor);
  const localCurrent = distance * baselineFactor;
  const localScenario = distance * scenarioFactor;
  const currentFactor = baselineFactor;
  const currentFootprint = (apiDelta?.current ?? localCurrent).toFixed(2);
  const scenarioFootprint = (apiDelta?.scenario ?? localScenario).toFixed(2);
  const deltaKg = (apiDelta?.delta ?? localScenario - localCurrent).toFixed(2);
  const rawPct = apiDelta?.pct ?? (localCurrent > 0 ? ((localScenario - localCurrent) / localCurrent) * 100 : 0);
  const deltaPct = (Number.isFinite(rawPct) ? rawPct : 0).toFixed(1);

  React.useEffect(() => {
    if (distance <= 0) {
      setApiDelta({ delta: 0, pct: 0, current: 0, scenario: 0 });
      setApiError(null);
      return;
    }
    let cancelled = false;
    const timer = setTimeout(async () => {
      try {
        const res = await evaluateScenario({
          baseline_co2e: distance * currentFactor,
          modifications: [
            {
              original_category: 'transport',
              original_type: 'car_petrol',
              target_type: selectedScenario.id,
              quantity: distance,
              unit: 'km',
            },
          ],
        });
        if (!cancelled) {
          setApiDelta({
            delta: res.scenario_emissions_kg - res.current_emissions_kg,
            pct: -res.percentage_reduction,
            current: res.current_emissions_kg,
            scenario: res.scenario_emissions_kg,
          });
          setApiError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setApiDelta(null);
          setApiError(err instanceof ApiError ? err.message : 'Scenario API unreachable — showing local preview.');
        }
      }
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [distance, selectedScenario, baselineFactor]);

  return (
    <div className="whatif-page">
      {/* Page Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">Counterfactual What-If Sandbox</h1>
        <p className="page-subtitle">
          Split-screen comparison with deterministic mathematical guarantees
        </p>
      </div>

      {/* Top Green Banner */}
      <div
        style={{
          backgroundColor: '#ECFDF5',
          border: '1px solid #A7F3D0',
          borderRadius: 'var(--radius-md)',
          padding: '20px 28px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: '20px',
        }}
      >
        <div>
          <div
            style={{
              fontSize: '11px',
              fontWeight: 800,
              color: 'var(--color-emerald)',
              letterSpacing: '0.06em',
              marginBottom: '4px',
            }}
          >
            PROJECTED CARBON ABATEMENT (ΔE)
          </div>
            <div style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
              Deterministic calculation via verified ARAI &amp; {selectedScenario.authority}
              <span style={{ marginLeft: '8px', fontWeight: 700, color: apiDelta ? 'var(--color-emerald)' : 'var(--color-red)' }}>
                {apiDelta ? '● LIVE API' : apiError ? '✕ PREVIEW ONLY — API REJECTED THE REQUEST' : '○ CALCULATING'}
              </span>
            </div>
            {apiError && (
              <div role="alert" style={{ fontSize: '11.5px', color: 'var(--color-red)', marginTop: '6px' }}>
                {apiError} The figures below are a local preview and are not audit-grade.
              </div>
            )}
        </div>

        <div
          className="font-mono"
          style={{
            fontSize: '28px',
            fontWeight: 800,
            color: 'var(--color-emerald)',
            letterSpacing: '-0.02em',
          }}
        >
          {deltaKg} kg CO₂e ({deltaPct}%)
        </div>
      </div>

      {/* Side-by-side split screen */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gap: '20px',
          marginBottom: '20px',
        }}
      >
        {/* Left Card: Current Activity */}
        <div className="card-box">
          <div className="card-header-row" style={{ marginBottom: '16px' }}>
            <span className="pill-badge pill-badge-neutral">CURRENT ACTIVITY</span>
            <span style={{ fontSize: '11.5px', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
              Factor: {currentFactor} kg/km
            </span>
          </div>

          <div style={{ fontSize: '17px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
            Petrol Car Commute
          </div>
          <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '20px' }}>
            {distance.toFixed(1)} km distance (Single Occupant)
          </div>

          <div
            style={{
              backgroundColor: '#F8FAFC',
              borderRadius: 'var(--radius-sm)',
              padding: '20px',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div
              style={{
                fontSize: '10.5px',
                fontWeight: 700,
                color: 'var(--text-tertiary)',
                letterSpacing: '0.06em',
                marginBottom: '8px',
              }}
            >
              CURRENT FOOTPRINT
            </div>
            <div style={{ fontSize: '32px', fontWeight: 800, color: 'var(--text-primary)' }}>
              {currentFootprint}{' '}
              <span style={{ fontSize: '16px', fontWeight: 500, color: 'var(--text-secondary)' }}>
                kg CO₂e
              </span>
            </div>
          </div>
        </div>

        {/* Right Card: Simulated Scenario */}
        <div
          className="card-box"
          style={{
            border: '1.5px solid var(--color-emerald-border)',
            boxShadow: '0 2px 6px rgba(5, 150, 105, 0.06)',
          }}
        >
          <div className="card-header-row" style={{ marginBottom: '16px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <span className="pill-badge pill-badge-green">SIMULATED SCENARIO</span>
              <select
                value={selectedScenario.id}
                onChange={(e) => {
                  const s = scenarioModes.find((m) => m.id === e.target.value);
                  if (s) setSelectedScenario(s);
                }}
                style={{
                  fontSize: '11px',
                  fontWeight: 600,
                  padding: '2px 6px',
                  borderRadius: '4px',
                  border: '1px solid var(--border-color)',
                  backgroundColor: '#FFFFFF',
                  color: 'var(--text-primary)',
                  cursor: 'pointer',
                }}
              >
                {scenarioModes.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
            </div>
            <span style={{ fontSize: '11.5px', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
              Factor: {scenarioFactor} kg/km
            </span>
          </div>

          <div style={{ fontSize: '17px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
            {selectedScenario.name}
          </div>
          <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '20px' }}>
            {distance.toFixed(1)} km distance ({selectedScenario.subtitle})
          </div>

          <div
            style={{
              backgroundColor: '#ECFDF5',
              borderRadius: 'var(--radius-sm)',
              padding: '20px',
              border: '1px solid var(--color-emerald-border)',
            }}
          >
            <div
              style={{
                fontSize: '10.5px',
                fontWeight: 700,
                color: 'var(--color-emerald)',
                letterSpacing: '0.06em',
                marginBottom: '8px',
              }}
            >
              SCENARIO FOOTPRINT
            </div>
            <div style={{ fontSize: '32px', fontWeight: 800, color: 'var(--color-emerald)' }}>
              {scenarioFootprint}{' '}
              <span style={{ fontSize: '16px', fontWeight: 500, color: 'var(--color-emerald)' }}>
                kg CO₂e
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Card: Audit Assumptions & Bounds */}
      <div className="card-box">
        <div
          style={{
            fontSize: '11px',
            fontWeight: 800,
            letterSpacing: '0.06em',
            color: 'var(--text-tertiary)',
            textTransform: 'uppercase',
            marginBottom: '12px',
          }}
        >
          AUDIT ASSUMPTIONS &amp; BOUNDS
        </div>

        <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '12.5px' }}>
          <li style={{ display: 'flex', gap: '8px' }}>
            <span style={{ color: 'var(--text-tertiary)' }}>•</span>
            <div>
              <strong>Distance Invariant:</strong> Constant {distance.toFixed(1)} km route maintained across modes.
            </div>
          </li>
          <li style={{ display: 'flex', gap: '8px' }}>
            <span style={{ color: 'var(--text-tertiary)' }}>•</span>
            <div>
              <strong>Factor Grounding:</strong> ARAI BS-VI Petrol ({baselineFactor} kg/km) substituted by {selectedScenario.authority} ({scenarioFactor} kg/km).
            </div>
          </li>
          <li style={{ display: 'flex', gap: '8px' }}>
            <span style={{ color: 'var(--text-tertiary)' }}>•</span>
            <div>
              <strong>Occupancy Standard:</strong> 1 passenger occupancy basis.
            </div>
          </li>
          <li style={{ display: 'flex', gap: '8px' }}>
            <span style={{ color: 'var(--text-tertiary)' }}>•</span>
            <div>
              <strong>Engine Assurance:</strong> Numerical results generated by deterministic calculation engine, not LLM guess.
            </div>
          </li>
        </ul>
      </div>
    </div>
  );
}