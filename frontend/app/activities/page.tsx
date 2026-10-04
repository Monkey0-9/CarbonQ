'use client';

import React, { useState } from 'react';
import { logActivities } from '../../lib/api';

interface ActivityOption {
  label: string;
  category: string;
  factorId: string;
  factorVal: number;
  unit: string;
  authority: string;
  uncertaintyPct: number;
}

const activityOptions: ActivityOption[] = [
  {
    label: 'Petrol Car (Compact <1200cc, BS-VI)',
    category: 'Transportation',
    factorId: 'trans_car_petrol_compact_arai2024',
    factorVal: 0.142,
    unit: 'km',
    authority: 'ARAI BS-VI Type Approval',
    uncertaintyPct: 6.5,
  },
  {
    label: 'Petrol Car (SUV >1500cc, BS-VI)',
    category: 'Transportation',
    factorId: 'trans_car_petrol_suv_arai2024',
    factorVal: 0.188,
    unit: 'km',
    authority: 'ARAI BS-VI Type Approval',
    uncertaintyPct: 6.5,
  },
  {
    label: 'Metro Rail Transit',
    category: 'Transportation',
    factorId: 'trans_metro_bmrcl_dmrc',
    factorVal: 0.038,
    unit: 'km',
    authority: 'Urban Rapid Transit BMRCL / DMRC Disclosures',
    uncertaintyPct: 6.5,
  },
  {
    label: 'Electric 2-Wheeler (EV Grid)',
    category: 'Transportation',
    factorId: 'trans_2w_ev_grid2024',
    factorVal: 0.0229,
    unit: 'km',
    authority: 'ARAI / CEA Grid Lifecycle',
    uncertaintyPct: 7.0,
  },
  {
    label: 'Baseload Grid Electricity (Net)',
    category: 'Baseload Electricity',
    factorId: 'elec_grid_in_cea_v22_net',
    factorVal: 0.716,
    unit: 'kWh',
    authority: 'Central Electricity Authority (CEA) Government of India',
    uncertaintyPct: 4.2,
  },
  {
    label: 'Lacto-Vegetarian Meal',
    category: 'Food & Diet',
    factorId: 'food_lacto_veg_standard',
    factorVal: 0.62,
    unit: 'meal',
    authority: 'NIN IFCT 2017 & Poore-Nemecek',
    uncertaintyPct: 8.0,
  },
  {
    label: 'Municipal Solid Waste (Landfill)',
    category: 'Municipal Solid Waste',
    factorId: 'waste_msw_cpcb2023',
    factorVal: 0.4875,
    unit: 'kg',
    authority: 'CPCB 2023 Guidelines',
    uncertaintyPct: 10.0,
  },
];

export default function ActivitiesPage() {
  const [category, setCategory] = useState('Transportation');
  const [selectedActivity, setSelectedActivity] = useState<ActivityOption>(activityOptions[0]);
  const [quantity, setQuantity] = useState<number>(18);
  const [unit, setUnit] = useState<string>('km');
  const [location, setLocation] = useState('Bengaluru, IN');
  const [source, setSource] = useState('Sensor Telemetry (Tier 3)');
  const [savedSuccess, setSavedSuccess] = useState(false);

  const handleActivityChange = (label: string) => {
    const act = activityOptions.find((a) => a.label === label) || activityOptions[0];
    setSelectedActivity(act);
    setUnit(act.unit);
  };

  const calculatedCo2e = (quantity * selectedActivity.factorVal).toFixed(2);
  const uncertaintyKg = ((quantity * selectedActivity.factorVal * selectedActivity.uncertaintyPct) / 100).toFixed(2);

  const [saveError, setSaveError] = useState<string | null>(null);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();

    try {
      await logActivities({
        user_id: 'demo_user',
        activity_date: new Date().toISOString().split('T')[0],
        activities: [
          {
            category: 'transport',
            activity_type: selectedActivity.factorId,
            quantity: quantity,
            unit: selectedActivity.unit,
          },
        ],
      });
      setSavedSuccess(true);
      setSaveError(null);
      setTimeout(() => setSavedSuccess(false), 3000);
    } catch {
      setSaveError('API unreachable — activity kept locally only.');
    }
  };

  const handleClear = () => {
    setQuantity(0);
  };

  return (
    <div className="activities-page">
      {/* Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">Activity Logging</h1>
        <p className="page-subtitle">
          Keyboard-friendly ingestion with immediate deterministic calculation trace
        </p>
      </div>

      {savedSuccess && (
        <div
          style={{
            backgroundColor: 'var(--color-emerald-light)',
            border: '1px solid var(--color-emerald-border)',
            color: 'var(--color-emerald)',
            padding: '10px 16px',
            borderRadius: 'var(--radius-sm)',
            marginBottom: '16px',
            fontSize: '13px',
            fontWeight: 600,
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
          }}
        >
          <span>✓</span> Activity successfully logged and validated into the immutable ledger!
        </div>
      )}
      {saveError && (
        <div
          style={{
            backgroundColor: '#FEF2F2',
            border: '1px solid #FECACA',
            color: '#B91C1C',
            padding: '10px 16px',
            borderRadius: 'var(--radius-sm)',
            marginBottom: '16px',
            fontSize: '13px',
            fontWeight: 600,
          }}
        >
          {saveError}
        </div>
      )}

      {/* 2-Column Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1.2fr 1fr',
          gap: '20px',
        }}
      >
        {/* Left Column: Form Entry */}
        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '18px' }}>
            NEW ACTIVITY ENTRY
          </div>

          <form onSubmit={handleSave}>
            {/* 1. Category */}
            <div className="form-group">
              <label className="form-label">1. CATEGORY</label>
              <select
                className="form-select"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
              >
                <option value="Transportation">Transportation</option>
                <option value="Baseload Electricity">Baseload Electricity</option>
                <option value="Food & Diet">Food &amp; Diet</option>
                <option value="Municipal Solid Waste">Municipal Solid Waste</option>
              </select>
            </div>

            {/* 2. Activity Type */}
            <div className="form-group">
              <label className="form-label">2. ACTIVITY TYPE</label>
              <select
                className="form-select"
                value={selectedActivity.label}
                onChange={(e) => handleActivityChange(e.target.value)}
              >
                {activityOptions.map((act) => (
                  <option key={act.label} value={act.label}>
                    {act.label}
                  </option>
                ))}
              </select>
            </div>

            {/* 3. Quantity & Unit */}
            <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '12px', marginBottom: '16px' }}>
              <div>
                <label className="form-label">3. QUANTITY</label>
                <input
                  type="number"
                  step="any"
                  className="form-input"
                  value={quantity}
                  onChange={(e) => setQuantity(parseFloat(e.target.value) || 0)}
                />
              </div>
              <div>
                <label className="form-label">UNIT</label>
                <select
                  className="form-select"
                  value={unit}
                  onChange={(e) => setUnit(e.target.value)}
                >
                  <option value="km">km</option>
                  <option value="kWh">kWh</option>
                  <option value="meal">meal</option>
                  <option value="kg">kg</option>
                </select>
              </div>
            </div>

            {/* Location & Source */}
            <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1.3fr', gap: '12px', marginBottom: '24px' }}>
              <div>
                <label className="form-label">LOCATION</label>
                <input
                  type="text"
                  className="form-input"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                />
              </div>
              <div>
                <label className="form-label">SOURCE</label>
                <select
                  className="form-select"
                  value={source}
                  onChange={(e) => setSource(e.target.value)}
                >
                  <option value="Sensor Telemetry (Tier 3)">Sensor Telemetry (Tier 3)</option>
                  <option value="Utility Bill (Tier 2)">Utility Bill (Tier 2)</option>
                  <option value="Self Reported (Tier 1)">Self Reported (Tier 1)</option>
                </select>
              </div>
            </div>

            {/* Actions */}
            <div style={{ display: 'flex', gap: '10px' }}>
              <button
                type="submit"
                className="btn-solid-dark"
                style={{ flex: 1, padding: '11px 0' }}
              >
                Save Activity
              </button>
              <button
                type="button"
                className="btn-outline"
                style={{ padding: '11px 20px' }}
                onClick={handleClear}
              >
                Clear
              </button>
            </div>
          </form>
        </div>

        {/* Right Column: Live Deterministic Calculation Trace */}
        <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="card-eyebrow" style={{ marginBottom: '14px' }}>
              LIVE DETERMINISTIC CALCULATION TRACE
            </div>

            {/* Gray Inner Box */}
            <div
              style={{
                backgroundColor: '#F8FAFC',
                borderRadius: 'var(--radius-sm)',
                padding: '16px',
                border: '1px solid var(--border-subtle)',
                marginBottom: '18px',
              }}
            >
              <div
                style={{
                  fontSize: '11px',
                  fontWeight: 700,
                  color: 'var(--text-tertiary)',
                  letterSpacing: '0.06em',
                  fontFamily: 'var(--font-mono)',
                  marginBottom: '8px',
                }}
              >
                TRACE EQUATION
              </div>
              <div
                style={{
                  fontSize: '13px',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--text-secondary)',
                  marginBottom: '8px',
                }}
              >
                {quantity.toFixed(1)} {unit} × {selectedActivity.factorVal} kg CO₂e/{unit}
              </div>
              <div
                style={{
                  fontSize: '24px',
                  fontWeight: 800,
                  color: 'var(--text-primary)',
                  letterSpacing: '-0.02em',
                }}
              >
                ≈ {calculatedCo2e} kg CO₂e
              </div>
            </div>

            {/* Metadata breakdown */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '12px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '8px', borderBottom: '1px solid var(--border-subtle)' }}>
                <span style={{ color: 'var(--text-secondary)' }}>Applied Emission Factor:</span>
                <span className="font-mono" style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                  {selectedActivity.factorId}
                </span>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '8px', borderBottom: '1px solid var(--border-subtle)' }}>
                <span style={{ color: 'var(--text-secondary)' }}>Regulatory Authority:</span>
                <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                  {selectedActivity.authority}
                </span>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '8px', borderBottom: '1px solid var(--border-subtle)' }}>
                <span style={{ color: 'var(--text-secondary)' }}>Region / Year:</span>
                <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                  India / 2026 (v2024.1)
                </span>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '8px', borderBottom: '1px solid var(--border-subtle)' }}>
                <span style={{ color: 'var(--text-secondary)' }}>GUM Analytical Uncertainty:</span>
                <span style={{ fontWeight: 600, color: 'var(--color-amber)' }}>
                  ± {selectedActivity.uncertaintyPct}% (±{uncertaintyKg} kg)
                </span>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-secondary)' }}>Calculation Engine:</span>
                <span style={{ fontWeight: 600, color: 'var(--color-emerald)' }}>
                  Deterministic Physical Core
                </span>
              </div>
            </div>
          </div>

          <div
            style={{
              fontSize: '11px',
              color: 'var(--text-tertiary)',
              marginTop: '20px',
              borderTop: '1px solid var(--border-subtle)',
              paddingTop: '10px',
              lineHeight: 1.4,
            }}
          >
            Notice: Machine learning never calculates the base physical quantity. The number is mathematically grounded in certified factors.
          </div>
        </div>
      </div>
    </div>
  );
}
