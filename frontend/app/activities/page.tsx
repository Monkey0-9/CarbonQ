'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  createActivity,
  deleteActivity,
  fetchActivities,
  fetchActivityAudit,
  fetchFactorRegistry,
  previewActivity,
  updateActivity,
} from '../../lib/api';
import {
  ActivityAuditLog,
  ActivityCategory,
  ActivityRecord,
  EmissionFactorMetadata,
  QualityGrade,
} from '../../types/carbon';

interface FactorOption {
  label: string;
  category: ActivityCategory;
  factorId: string;
  co2eFactor: number;
  primaryUnit: string;
  authority: string;
  version: string;
  uncertaintyPct: number;
  scope: string;
}

const CATEGORY_LABELS: Record<ActivityCategory, string> = {
  transport: 'Transportation',
  electricity: 'Baseload Electricity',
  food: 'Food & Diet',
  waste: 'Municipal Solid Waste',
  consumption: 'Goods & Services',
};

const DEFAULT_FACTORS: FactorOption[] = [
  {
    label: 'Petrol Car (Compact <1200cc, BS-VI)',
    category: 'transport',
    factorId: 'trans_car_petrol_compact_arai2024',
    co2eFactor: 0.142,
    primaryUnit: 'km',
    authority: 'ARAI BS-VI Type Approval',
    version: '2024.1',
    uncertaintyPct: 6.5,
    scope: 'Scope 3',
  },
  {
    label: 'Petrol Car (SUV >1500cc, BS-VI)',
    category: 'transport',
    factorId: 'trans_car_petrol_suv_arai2024',
    co2eFactor: 0.188,
    primaryUnit: 'km',
    authority: 'ARAI BS-VI Type Approval',
    version: '2024.1',
    uncertaintyPct: 6.5,
    scope: 'Scope 3',
  },
  {
    label: 'Metro Rail Transit',
    category: 'transport',
    factorId: 'trans_metro_bmrcl_dmrc',
    co2eFactor: 0.038,
    primaryUnit: 'km',
    authority: 'Urban Rapid Transit BMRCL / DMRC Disclosures',
    version: '2023.2',
    uncertaintyPct: 6.5,
    scope: 'Scope 3',
  },
  {
    label: 'Electric 2-Wheeler (EV Grid)',
    category: 'transport',
    factorId: 'trans_2w_ev_grid2024',
    co2eFactor: 0.0229,
    primaryUnit: 'km',
    authority: 'ARAI / CEA Grid Lifecycle',
    version: '2024.1',
    uncertaintyPct: 7.0,
    scope: 'Scope 3',
  },
  {
    label: 'Baseload Grid Electricity (Net)',
    category: 'electricity',
    factorId: 'elec_grid_in_cea_v22_net',
    co2eFactor: 0.716,
    primaryUnit: 'kWh',
    authority: 'Central Electricity Authority (CEA) Government of India',
    version: 'v22.0',
    uncertaintyPct: 4.2,
    scope: 'Scope 2',
  },
  {
    label: 'Lacto-Vegetarian Meal',
    category: 'food',
    factorId: 'food_lacto_veg_standard',
    co2eFactor: 0.62,
    primaryUnit: 'meal',
    authority: 'NIN IFCT 2017 & Poore-Nemecek',
    version: '2023.1',
    uncertaintyPct: 8.0,
    scope: 'Scope 3',
  },
  {
    label: 'Municipal Solid Waste (Landfill)',
    category: 'waste',
    factorId: 'waste_msw_cpcb2023',
    co2eFactor: 0.4875,
    primaryUnit: 'kg',
    authority: 'CPCB 2023 Guidelines',
    version: '2023.1',
    uncertaintyPct: 10.0,
    scope: 'Scope 3',
  },
];

export default function ActivitiesPage() {
  const [factors, setFactors] = useState<FactorOption[]>(DEFAULT_FACTORS);
  const [selectedCategory, setSelectedCategory] = useState<ActivityCategory>('transport');
  const [selectedFactorId, setSelectedFactorId] = useState<string>(DEFAULT_FACTORS[0].factorId);
  const [quantity, setQuantity] = useState<number>(18);
  const [unit, setUnit] = useState<string>('km');
  const [activityDate, setActivityDate] = useState<string>(
    new Date().toISOString().split('T')[0]
  );
  const [location, setLocation] = useState('Bengaluru, IN');
  const [source, setSource] = useState('Sensor Telemetry (Tier 3)');
  const [qualityGrade, setQualityGrade] = useState<QualityGrade>('tier3_sensor_telemetry');

  // Preview state
  const [previewEquation, setPreviewEquation] = useState<string>('');
  const [previewCo2e, setPreviewCo2e] = useState<number>(2.56);
  const [previewUncertaintyKg, setPreviewUncertaintyKg] = useState<number>(0.17);
  const [previewLoading, setPreviewLoading] = useState(false);

  // Persistence & history state
  const [activitiesList, setActivitiesList] = useState<ActivityRecord[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [filterCategory, setFilterCategory] = useState<string>('all');
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Modals state
  const [auditModalItem, setAuditModalItem] = useState<ActivityRecord | null>(null);
  const [auditLogs, setAuditLogs] = useState<ActivityAuditLog[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);

  const [editModalItem, setEditModalItem] = useState<ActivityRecord | null>(null);
  const [editQuantity, setEditQuantity] = useState<number>(0);
  const [editSaving, setEditSaving] = useState(false);

  // Active selected factor
  const currentFactor =
    factors.find((f) => f.factorId === selectedFactorId) ||
    factors.find((f) => f.category === selectedCategory) ||
    factors[0];

  // 1. Fetch registry factors on mount
  useEffect(() => {
    async function loadRegistry() {
      try {
        const res = await fetchFactorRegistry();
        if (res && res.factors && res.factors.length > 0) {
          const mapped: FactorOption[] = res.factors.map((ef: EmissionFactorMetadata) => ({
            label: `${ef.description || ef.subcategory} (${ef.source_authority})`,
            category: ef.category.toLowerCase() as ActivityCategory,
            factorId: ef.id,
            co2eFactor: ef.co2e_factor,
            primaryUnit: ef.primary_unit,
            authority: ef.source_authority,
            version: ef.version,
            uncertaintyPct: ef.uncertainty_pct,
            scope: ef.scope,
          }));
          setFactors(mapped);
          const firstInCat = mapped.find((f) => f.category === 'transport') || mapped[0];
          setSelectedFactorId(firstInCat.factorId);
          setUnit(firstInCat.primaryUnit);
        }
      } catch {
        // Keep DEFAULT_FACTORS
      }
    }
    loadRegistry();
  }, []);

  // 2. Fetch activity ledger
  const loadActivitiesLedger = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const res = await fetchActivities({ limit: 50 });
      if (res && res.items) {
        setActivitiesList(res.items);
      }
    } catch {
      // Offline fallback
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    loadActivitiesLedger();
  }, [loadActivitiesLedger]);

  // 3. Real-time deterministic formula preview from server
  useEffect(() => {
    let active = true;
    const fetchPreview = async () => {
      if (!currentFactor || quantity <= 0) {
        setPreviewCo2e(0);
        setPreviewUncertaintyKg(0);
        setPreviewEquation(`0.0 ${unit} × ${currentFactor?.co2eFactor || 0} = 0.0000 kg CO₂e`);
        return;
      }
      setPreviewLoading(true);
      try {
        const res = await previewActivity({
          category: currentFactor.category,
          activity_type: currentFactor.factorId,
          quantity: quantity,
          unit: unit,
          factor_id: currentFactor.factorId,
          location: location,
        });
        if (active && res) {
          setPreviewCo2e(res.co2e_kg);
          setPreviewUncertaintyKg(res.uncertainty_kg);
          setPreviewEquation(res.trace_equation);
        }
      } catch {
        if (active) {
          // Local fallback deterministic calculation
          const est = quantity * currentFactor.co2eFactor;
          const uKg = (est * currentFactor.uncertaintyPct) / 100;
          setPreviewCo2e(parseFloat(est.toFixed(4)));
          setPreviewUncertaintyKg(parseFloat(uKg.toFixed(4)));
          setPreviewEquation(
            `${quantity.toFixed(1)} ${unit} × ${currentFactor.co2eFactor} kg CO₂e/${unit} (${currentFactor.authority} v${currentFactor.version}) = ${est.toFixed(4)} kg CO₂e (±${currentFactor.uncertaintyPct}%)`
          );
        }
      } finally {
        if (active) setPreviewLoading(false);
      }
    };

    const timer = setTimeout(fetchPreview, 200);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [quantity, unit, currentFactor, location]);

  const handleCategoryChange = (newCat: ActivityCategory) => {
    setSelectedCategory(newCat);
    const firstFactor = factors.find((f) => f.category === newCat);
    if (firstFactor) {
      setSelectedFactorId(firstFactor.factorId);
      setUnit(firstFactor.primaryUnit);
    }
  };

  const handleFactorChange = (fId: string) => {
    setSelectedFactorId(fId);
    const f = factors.find((item) => item.factorId === fId);
    if (f) {
      setSelectedCategory(f.category);
      setUnit(f.primaryUnit);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (quantity <= 0) {
      setSaveError('Quantity must be greater than zero.');
      return;
    }

    setSubmitting(true);
    setSaveError(null);

    const idempotencyKey = `act_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`;

    try {
      const saved = await createActivity({
        activity_date: activityDate,
        category: currentFactor.category,
        activity_type: currentFactor.factorId,
        quantity: quantity,
        unit: unit,
        quality_grade: qualityGrade,
        factor_id: currentFactor.factorId,
        location: location,
        source: source,
        idempotency_key: idempotencyKey,
      });

      setSavedSuccess(true);
      setActivitiesList((prev) => [saved, ...prev.filter((p) => p.id !== saved.id)]);
      setTimeout(() => setSavedSuccess(false), 4000);
    } catch (err: unknown) {
      setSaveError(err instanceof Error ? err.message : 'Failed to persist activity.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleClear = () => {
    setQuantity(0);
    setSaveError(null);
  };

  const handleDelete = async (id: string) => {
    if (!confirm('Are you sure you want to archive this activity record? It will be safely soft-deleted with an audit trail.')) {
      return;
    }
    try {
      await deleteActivity(id);
      setActivitiesList((prev) => prev.filter((a) => a.id !== id));
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Error archiving activity');
    }
  };

  const handleOpenAudit = async (act: ActivityRecord) => {
    setAuditModalItem(act);
    setAuditLoading(true);
    try {
      const logs = await fetchActivityAudit(act.id);
      setAuditLogs(logs);
    } catch {
      setAuditLogs([]);
    } finally {
      setAuditLoading(false);
    }
  };

  const handleOpenEdit = (act: ActivityRecord) => {
    setEditModalItem(act);
    setEditQuantity(act.raw_quantity);
  };

  const handleSaveEdit = async () => {
    if (!editModalItem) return;
    setEditSaving(true);
    try {
      const updated = await updateActivity(editModalItem.id, {
        quantity: editQuantity,
      });
      setActivitiesList((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
      setEditModalItem(null);
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to update activity');
    } finally {
      setEditSaving(false);
    }
  };

  const filteredActivities = activitiesList.filter((a) => {
    if (filterCategory === 'all') return true;
    return a.category === filterCategory;
  });

  return (
    <div className="activities-page">
      {/* Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">Activity Logging &amp; Audit Ledger</h1>
        <p className="page-subtitle">
          Schema-driven ingestion, certified statutory emission factors, and verifiable GUM metrology trace
        </p>
      </div>

      {savedSuccess && (
        <div
          style={{
            backgroundColor: 'var(--color-emerald-light)',
            border: '1px solid var(--color-emerald-border)',
            color: 'var(--color-emerald)',
            padding: '12px 18px',
            borderRadius: 'var(--radius-sm)',
            marginBottom: '18px',
            fontSize: '13px',
            fontWeight: 600,
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
          }}
        >
          <span>✓</span> Activity successfully logged, verified against statutory factors, and appended to the immutable audit ledger!
        </div>
      )}
      {saveError && (
        <div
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
          {saveError}
        </div>
      )}

      {/* Top 2-Column Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1.2fr 1fr',
          gap: '20px',
          marginBottom: '28px',
        }}
      >
        {/* Left Column: Form Entry */}
        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '18px' }}>
            NEW ACTIVITY ENTRY
          </div>

          <form onSubmit={handleSave}>
            {/* 1. Category */}
            <div className="form-group" style={{ marginBottom: '14px' }}>
              <label className="form-label">1. CATEGORY</label>
              <select
                className="form-select"
                value={selectedCategory}
                onChange={(e) => handleCategoryChange(e.target.value as ActivityCategory)}
              >
                {Object.entries(CATEGORY_LABELS).map(([catKey, label]) => (
                  <option key={catKey} value={catKey}>
                    {label}
                  </option>
                ))}
              </select>
            </div>

            {/* 2. Activity Type & Factor */}
            <div className="form-group" style={{ marginBottom: '14px' }}>
              <label className="form-label">2. APPLICABLE STATUTORY EMISSION FACTOR</label>
              <select
                className="form-select"
                value={selectedFactorId}
                onChange={(e) => handleFactorChange(e.target.value)}
              >
                {factors
                  .filter((f) => f.category === selectedCategory)
                  .map((act) => (
                    <option key={act.factorId} value={act.factorId}>
                      {act.label} — {act.co2eFactor} kg CO₂e/{act.primaryUnit}
                    </option>
                  ))}
              </select>
            </div>

            {/* 3. Quantity & Unit */}
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: '2fr 1fr',
                gap: '12px',
                marginBottom: '14px',
              }}
            >
              <div>
                <label className="form-label">3. QUANTITY</label>
                <input
                  type="number"
                  step="any"
                  className="form-input"
                  value={quantity}
                  onChange={(e) => setQuantity(parseFloat(e.target.value) || 0)}
                  min="0.001"
                  required
                />
              </div>
              <div>
                <label className="form-label">REPORTED UNIT</label>
                <input
                  type="text"
                  className="form-input"
                  value={unit}
                  onChange={(e) => setUnit(e.target.value)}
                  placeholder="e.g. km, kWh"
                  required
                />
              </div>
            </div>

            {/* 4. Activity Date */}
            <div className="form-group" style={{ marginBottom: '14px' }}>
              <label className="form-label">4. ACTIVITY DATE</label>
              <input
                type="date"
                className="form-input"
                value={activityDate}
                onChange={(e) => setActivityDate(e.target.value)}
                required
              />
            </div>

            {/* Location & Source */}
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: '1.2fr 1.3fr',
                gap: '12px',
                marginBottom: '24px',
              }}
            >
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
                <label className="form-label">DATA SOURCE QUALITY</label>
                <select
                  className="form-select"
                  value={qualityGrade}
                  onChange={(e) => {
                    const grade = e.target.value as QualityGrade;
                    setQualityGrade(grade);
                    setSource(
                      grade === 'tier3_sensor_telemetry'
                        ? 'Sensor Telemetry (Tier 3)'
                        : grade === 'tier2_receipt_verified'
                        ? 'Utility Bill / Receipt (Tier 2)'
                        : 'Self Reported (Tier 1)'
                    );
                  }}
                >
                  <option value="tier3_sensor_telemetry">Sensor Telemetry (Tier 3)</option>
                  <option value="tier2_receipt_verified">Utility Bill / Receipt (Tier 2)</option>
                  <option value="tier1_self_reported">Self Reported (Tier 1)</option>
                </select>
              </div>
            </div>

            {/* Actions */}
            <div style={{ display: 'flex', gap: '10px' }}>
              <button
                type="submit"
                className="btn-solid-dark"
                style={{ flex: 1, padding: '11px 0' }}
                disabled={submitting}
              >
                {submitting ? 'Persisting to Ledger...' : 'Save Activity to Ledger'}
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
        <div
          className="card-box"
          style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}
        >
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
                  display: 'flex',
                  justifyContent: 'space-between',
                }}
              >
                <span>CANONICAL TRACE EQUATION</span>
                {previewLoading && <span style={{ color: 'var(--color-blue)' }}>Calculating...</span>}
              </div>
              <div
                style={{
                  fontSize: '13px',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--text-secondary)',
                  marginBottom: '10px',
                  lineHeight: 1.4,
                }}
              >
                {previewEquation}
              </div>
              <div
                style={{
                  fontSize: '26px',
                  fontWeight: 800,
                  color: 'var(--text-primary)',
                  letterSpacing: '-0.02em',
                }}
              >
                ≈ {previewCo2e.toFixed(4)} kg CO₂e
              </div>
            </div>

            {/* Metadata breakdown */}
            <div
              style={{
                display: 'flex',
                flexDirection: 'column',
                gap: '10px',
                fontSize: '12px',
              }}
            >
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  paddingBottom: '8px',
                  borderBottom: '1px solid var(--border-subtle)',
                }}
              >
                <span style={{ color: 'var(--text-secondary)' }}>Factor Identifier:</span>
                <span className="font-mono" style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                  {currentFactor.factorId}
                </span>
              </div>

              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  paddingBottom: '8px',
                  borderBottom: '1px solid var(--border-subtle)',
                }}
              >
                <span style={{ color: 'var(--text-secondary)' }}>Statutory Authority:</span>
                <span style={{ fontWeight: 600, color: 'var(--text-primary)', textAlign: 'right' }}>
                  {currentFactor.authority}
                </span>
              </div>

              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  paddingBottom: '8px',
                  borderBottom: '1px solid var(--border-subtle)',
                }}
              >
                <span style={{ color: 'var(--text-secondary)' }}>Scope &amp; Factor Version:</span>
                <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                  {currentFactor.scope} / v{currentFactor.version}
                </span>
              </div>

              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  paddingBottom: '8px',
                  borderBottom: '1px solid var(--border-subtle)',
                }}
              >
                <span style={{ color: 'var(--text-secondary)' }}>GUM Analytical Uncertainty:</span>
                <span style={{ fontWeight: 600, color: 'var(--color-amber)' }}>
                  ±{currentFactor.uncertaintyPct}% (±{previewUncertaintyKg.toFixed(4)} kg)
                </span>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-secondary)' }}>Calculation Standard:</span>
                <span style={{ fontWeight: 600, color: 'var(--color-emerald)' }}>
                  ISO 14064-1 Deterministic GUM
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
            Mathematical Invariant: Baseline physical quantities are governed deterministically by statutory factors. Machine learning models never substitute certified coefficients.
          </div>
        </div>
      </div>

      {/* Activity History & Audit Table */}
      <div className="card-box">
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: '16px',
          }}
        >
          <div>
            <div className="card-eyebrow">IMMUTABLE ACTIVITY LEDGER</div>
            <h2 style={{ fontSize: '16px', fontWeight: 700, marginTop: '2px' }}>
              Historical Ingested Activities
            </h2>
          </div>
          <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
            <label style={{ fontSize: '12px', color: 'var(--text-secondary)', fontWeight: 500 }}>
              Filter Category:
            </label>
            <select
              className="form-select"
              style={{ width: '160px', padding: '6px 10px', fontSize: '12px' }}
              value={filterCategory}
              onChange={(e) => setFilterCategory(e.target.value)}
            >
              <option value="all">All Categories</option>
              {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
            <button
              className="btn-outline"
              style={{ padding: '6px 12px', fontSize: '12px' }}
              onClick={loadActivitiesLedger}
              disabled={historyLoading}
            >
              {historyLoading ? 'Refreshing...' : 'Refresh'}
            </button>
          </div>
        </div>

        {filteredActivities.length === 0 ? (
          <div
            style={{
              padding: '36px 0',
              textAlign: 'center',
              color: 'var(--text-tertiary)',
              fontSize: '13px',
            }}
          >
            {historyLoading
              ? 'Loading recorded activities...'
              : 'No activities recorded for this filter yet. Submit the form above to add verifiable entries.'}
          </div>
        ) : (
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
                    letterSpacing: '0.04em',
                  }}
                >
                  <th style={{ padding: '10px 12px' }}>DATE</th>
                  <th style={{ padding: '10px 12px' }}>CATEGORY</th>
                  <th style={{ padding: '10px 12px' }}>FACTOR / TYPE</th>
                  <th style={{ padding: '10px 12px' }}>QUANTITY</th>
                  <th style={{ padding: '10px 12px' }}>CO₂e (KG)</th>
                  <th style={{ padding: '10px 12px' }}>UNCERTAINTY</th>
                  <th style={{ padding: '10px 12px' }}>LOCATION</th>
                  <th style={{ padding: '10px 12px', textAlign: 'right' }}>ACTIONS</th>
                </tr>
              </thead>
              <tbody>
                {filteredActivities.map((act) => (
                  <tr
                    key={act.id}
                    style={{
                      borderBottom: '1px solid var(--border-subtle)',
                      transition: 'background-color 0.15s',
                    }}
                  >
                    <td style={{ padding: '10px 12px', fontWeight: 600 }}>{act.activity_date}</td>
                    <td style={{ padding: '10px 12px' }}>
                      <span
                        className="pill-badge pill-badge-neutral"
                        style={{ textTransform: 'capitalize' }}
                      >
                        {act.category}
                      </span>
                    </td>
                    <td style={{ padding: '10px 12px' }}>
                      <div style={{ fontWeight: 600 }}>{act.activity_type}</div>
                      <div
                        style={{
                          fontSize: '11px',
                          color: 'var(--text-tertiary)',
                          fontFamily: 'var(--font-mono)',
                        }}
                      >
                        {act.factor_id}
                      </div>
                    </td>
                    <td style={{ padding: '10px 12px' }}>
                      {act.raw_quantity} {act.raw_unit}
                    </td>
                    <td style={{ padding: '10px 12px', fontWeight: 700, color: 'var(--text-primary)' }}>
                      {act.co2e_kg.toFixed(3)}
                    </td>
                    <td style={{ padding: '10px 12px', color: 'var(--color-amber)', fontWeight: 600 }}>
                      ±{act.uncertainty_pct}% (±{act.uncertainty_kg.toFixed(3)} kg)
                    </td>
                    <td style={{ padding: '10px 12px', color: 'var(--text-secondary)' }}>
                      {act.location || 'Bengaluru, IN'}
                    </td>
                    <td style={{ padding: '10px 12px', textAlign: 'right' }}>
                      <div style={{ display: 'inline-flex', gap: '6px' }}>
                        <button
                          className="btn-outline"
                          style={{ padding: '4px 8px', fontSize: '11px' }}
                          onClick={() => handleOpenAudit(act)}
                          title="Inspect Immutable Audit History"
                        >
                          Audit
                        </button>
                        <button
                          className="btn-outline"
                          style={{ padding: '4px 8px', fontSize: '11px' }}
                          onClick={() => handleOpenEdit(act)}
                          title="Edit & Recalculate"
                        >
                          Edit
                        </button>
                        <button
                          className="btn-outline"
                          style={{
                            padding: '4px 8px',
                            fontSize: '11px',
                            color: '#DC2626',
                            borderColor: '#FECACA',
                          }}
                          onClick={() => handleDelete(act.id)}
                          title="Soft Delete (Archive)"
                        >
                          Archive
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Audit Trail Modal */}
      {auditModalItem && (
        <div
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            backgroundColor: 'rgba(15, 23, 42, 0.45)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 100,
          }}
          onClick={() => setAuditModalItem(null)}
        >
          <div
            className="card-box"
            style={{
              width: '600px',
              maxWidth: '92vw',
              maxHeight: '85vh',
              overflowY: 'auto',
              backgroundColor: '#fff',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                marginBottom: '16px',
                borderBottom: '1px solid var(--border-color)',
                paddingBottom: '12px',
              }}
            >
              <div>
                <div className="card-eyebrow">AUDIT LEDGER INSPECTION</div>
                <h3 style={{ fontSize: '16px', fontWeight: 800 }}>
                  Activity Trace #{auditModalItem.id.slice(0, 8)}
                </h3>
              </div>
              <button
                className="btn-outline"
                style={{ padding: '4px 10px', fontSize: '12px' }}
                onClick={() => setAuditModalItem(null)}
              >
                Close
              </button>
            </div>

            <div style={{ marginBottom: '16px', fontSize: '12px', color: 'var(--text-secondary)' }}>
              <div><strong>Factor:</strong> {auditModalItem.factor_id} (Engine: {auditModalItem.calculation_engine_version})</div>
              <div><strong>Recorded Emission:</strong> {auditModalItem.co2e_kg} kg CO₂e ±{auditModalItem.uncertainty_pct}%</div>
            </div>

            {auditLoading ? (
              <div style={{ padding: '24px 0', textAlign: 'center', fontSize: '13px' }}>
                Fetching audit log entries...
              </div>
            ) : auditLogs.length === 0 ? (
              <div style={{ padding: '20px 0', textAlign: 'center', color: 'var(--text-tertiary)' }}>
                No separate audit records returned.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {auditLogs.map((log) => (
                  <div
                    key={log.id}
                    style={{
                      padding: '12px',
                      backgroundColor: '#F8FAFC',
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--border-subtle)',
                      fontSize: '12px',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '6px' }}>
                      <span
                        className="pill-badge"
                        style={{
                          backgroundColor:
                            log.action === 'CREATED'
                              ? 'var(--color-emerald-light)'
                              : log.action === 'UPDATED'
                              ? 'var(--color-blue-light)'
                              : '#FEF2F2',
                          color:
                            log.action === 'CREATED'
                              ? 'var(--color-emerald)'
                              : log.action === 'UPDATED'
                              ? 'var(--color-blue)'
                              : '#DC2626',
                          border: `1px solid ${
                            log.action === 'CREATED'
                              ? 'var(--color-emerald-border)'
                              : log.action === 'UPDATED'
                              ? 'var(--color-blue-border)'
                              : '#FECACA'
                          }`,
                        }}
                      >
                        {log.action}
                      </span>
                      <span style={{ color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)' }}>
                        {new Date(log.created_at).toLocaleString()}
                      </span>
                    </div>
                    {log.old_values && (
                      <div style={{ color: 'var(--text-secondary)', marginBottom: '4px' }}>
                        <span style={{ color: 'var(--text-tertiary)' }}>Prior values: </span>
                        <code>{JSON.stringify(log.old_values)}</code>
                      </div>
                    )}
                    {log.new_values && (
                      <div style={{ color: 'var(--text-secondary)' }}>
                        <span style={{ color: 'var(--text-tertiary)' }}>New values: </span>
                        <code>{JSON.stringify(log.new_values)}</code>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Edit Activity Modal */}
      {editModalItem && (
        <div
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            backgroundColor: 'rgba(15, 23, 42, 0.45)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 100,
          }}
          onClick={() => setEditModalItem(null)}
        >
          <div
            className="card-box"
            style={{
              width: '440px',
              maxWidth: '92vw',
              backgroundColor: '#fff',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                marginBottom: '16px',
                borderBottom: '1px solid var(--border-color)',
                paddingBottom: '12px',
              }}
            >
              <h3 style={{ fontSize: '16px', fontWeight: 800 }}>Edit Activity Entry</h3>
              <button
                className="btn-outline"
                style={{ padding: '4px 10px', fontSize: '12px' }}
                onClick={() => setEditModalItem(null)}
              >
                Cancel
              </button>
            </div>

            <div style={{ marginBottom: '14px', fontSize: '12.5px' }}>
              <div><strong>Factor:</strong> {editModalItem.factor_id}</div>
              <div><strong>Current Quantity:</strong> {editModalItem.raw_quantity} {editModalItem.raw_unit}</div>
            </div>

            <div className="form-group" style={{ marginBottom: '20px' }}>
              <label className="form-label">NEW QUANTITY ({editModalItem.raw_unit})</label>
              <input
                type="number"
                step="any"
                className="form-input"
                value={editQuantity}
                onChange={(e) => setEditQuantity(parseFloat(e.target.value) || 0)}
                min="0.001"
                required
              />
            </div>

            <div style={{ display: 'flex', gap: '10px' }}>
              <button
                className="btn-solid-dark"
                style={{ flex: 1, padding: '10px 0' }}
                onClick={handleSaveEdit}
                disabled={editSaving}
              >
                {editSaving ? 'Recalculating & Saving...' : 'Save & Recalculate'}
              </button>
              <button
                className="btn-outline"
                style={{ padding: '10px 16px' }}
                onClick={() => setEditModalItem(null)}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
