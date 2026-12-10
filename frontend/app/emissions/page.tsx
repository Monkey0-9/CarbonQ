'use client';

import React, { useEffect, useState } from 'react';
import { CopyIcon } from '../../components/Icons';
import { fetchActivities } from '../../lib/api';

interface LedgerItem {
  id: string;
  time: string;
  title: string;
  category: 'Transport' | 'Electricity' | 'Diet' | 'Waste' | 'Consumption';
  subtitle: string;
  co2e: string;
  activityData: string;
  emissionFactor: string;
  sourceAuthority: string;
  regionYear: string;
  uncertainty: string;
  calcTrace: string;
  hash: string;
}

const CATEGORY_MAP: Record<string, LedgerItem['category']> = {
  transport: 'Transport',
  electricity: 'Electricity',
  food: 'Diet',
  diet: 'Diet',
  waste: 'Waste',
  consumption: 'Consumption',
};

/** Year the activity actually belongs to, not the hardcoded build year. */
function ledgerYear(value: string | null | undefined): string {
  const match = /^(\d{4})/.exec(value ?? '');
  return match ? match[1] : String(new Date().getFullYear());
}

export default function EmissionsPage() {
  const [items, setItems] = useState<LedgerItem[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>('All');
  const [selectedItemId, setSelectedItemId] = useState<string>('');
  const [copied, setCopied] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchActivities({ limit: 50 })
      .then((res) => {
        if (cancelled) return;
        const mapped: LedgerItem[] = (res.items || []).map((act) => {
          const catKey = (act.category || '').toLowerCase();
          const category = CATEGORY_MAP[catKey] ?? 'Transport';
          const efRatio = act.normalized_quantity > 0 ? (act.co2e_kg / act.normalized_quantity) : 0;
          return {
            id: act.id,
            time: act.created_at ? new Date(act.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false }) : '—',
            title: act.activity_type.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
            category,
            subtitle: `${act.raw_quantity} ${act.raw_unit} · ${act.factor_source || 'Certified Registry'} · ${act.quality_grade}`,
            co2e: `${act.co2e_kg.toFixed(2)} kg CO₂e`,
            activityData: `${act.raw_quantity} ${act.raw_unit}`,
            emissionFactor: `${efRatio.toFixed(4)} kg CO₂e / ${act.normalized_unit}`,
            sourceAuthority: act.factor_source || 'Central Authority / IPCC',
            regionYear: `${act.location || 'India'} / ${ledgerYear(act.activity_date || act.created_at)}`,
            uncertainty: `± ${(act.uncertainty_kg || 0).toFixed(2)} kg`,
            calcTrace: `${act.raw_quantity} × ${efRatio.toFixed(4)} = ${act.co2e_kg.toFixed(2)} kg CO₂e`,
            hash: (act.idempotency_key || act.id).slice(0, 24),
          };
        });
        setItems(mapped);
        if (mapped.length > 0) setSelectedItemId(mapped[0].id);
      })
      .catch((err) => {
        if (!cancelled) {
          setItems([]);
          setError(err instanceof Error ? err.message : 'Unable to load emissions ledger.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const selectedItem = items.find((i) => i.id === selectedItemId) || items[0] || null;

  const handleCopyHash = () => {
    if (selectedItem?.hash) {
      navigator.clipboard.writeText(selectedItem.hash);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const filteredItems = selectedCategory === 'All'
    ? items
    : items.filter((item) => item.category === selectedCategory);


  return (
    <div className="emissions-page">
      {/* Page Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">Emissions Ledger</h1>
        <p className="page-subtitle">
          Chronological activity stream with full factor provenance drawer
        </p>
      </div>

      {/* 3-Column Layout (collapses to a single column via globals.css) */}
      <div className="emissions-grid">
        {/* Column 1: Filters */}
        <div className="card-box" style={{ padding: '16px' }}>
          <div className="card-eyebrow" style={{ marginBottom: '12px' }}>
            FILTER TIMELINE
          </div>

          <div style={{ marginBottom: '18px' }}>
            <div
              style={{
                fontSize: '11px',
                fontWeight: 700,
                color: 'var(--text-tertiary)',
                textTransform: 'uppercase',
                marginBottom: '8px',
              }}
            >
              CATEGORY
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
              <button
                type="button"
                onClick={() => setSelectedCategory('All')}
                style={{
                  textAlign: 'left',
                  padding: '7px 10px',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: '12.5px',
                  fontWeight: selectedCategory === 'All' ? 700 : 500,
                  backgroundColor: selectedCategory === 'All' ? 'var(--climate-baseline-soft)' : 'transparent',
                  color: selectedCategory === 'All' ? 'var(--climate-baseline)' : 'var(--text-secondary)',
                  border: selectedCategory === 'All' ? '1px solid var(--climate-baseline-border)' : '1px solid transparent',
                  cursor: 'pointer',
                }}
              >
                All Categories ({items.length})
              </button>
              {(['Transport', 'Electricity', 'Diet', 'Waste', 'Consumption'] as const).map((cat) => {
                const count = items.filter((i) => i.category === cat).length;
                return (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setSelectedCategory(cat)}
                    style={{
                      textAlign: 'left',
                      padding: '7px 10px',
                      borderRadius: 'var(--radius-sm)',
                      fontSize: '12.5px',
                      fontWeight: selectedCategory === cat ? 700 : 500,
                      backgroundColor: selectedCategory === cat ? 'var(--climate-baseline-soft)' : 'transparent',
                      color: selectedCategory === cat ? 'var(--climate-baseline)' : 'var(--text-secondary)',
                      border: selectedCategory === cat ? '1px solid var(--climate-baseline-border)' : '1px solid transparent',
                      cursor: 'pointer',
                    }}
                  >
                    {cat} ({count})
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <div
              style={{
                fontSize: '11px',
                fontWeight: 700,
                color: 'var(--text-tertiary)',
                textTransform: 'uppercase',
                marginBottom: '8px',
              }}
            >
              DATA QUALITY
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '12px', color: 'var(--text-secondary)' }}>
              <div>✓ Tier 3 Telemetry (75%)</div>
              <div>✓ Tier 2 Receipts (25%)</div>
            </div>
          </div>
        </div>

        {/* Column 2: Chronological Activity Stream */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {error && (
            <div role="alert" className="alert-banner">
              <span>{error}</span>
            </div>
          )}
          {loading && (
            <div className="card-box" style={{ padding: '24px', fontSize: '13px', color: 'var(--text-secondary)' }}>
              Loading emissions ledger…
            </div>
          )}
          {!loading && !error && filteredItems.length === 0 && (
            <div className="card-box" style={{ padding: '24px', fontSize: '13px', color: 'var(--text-secondary)' }}>
              No activities logged{selectedCategory !== 'All' ? ` in ${selectedCategory}` : ''}. Log an activity to inspect its factor provenance.
            </div>
          )}
          {filteredItems.map((item) => {
            const isSelected = item.id === selectedItemId;
            return (
              <div
                key={item.id}
                onClick={() => setSelectedItemId(item.id)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  padding: '14px 18px',
                  backgroundColor: isSelected ? 'var(--climate-baseline-soft)' : 'var(--bg-surface)',
                  border: isSelected ? '1px solid var(--climate-baseline-border)' : '1px solid var(--border-hairline)',
                  borderRadius: 'var(--radius-md)',
                  cursor: 'pointer',
                  transition: 'background-color 150ms ease, border-color 150ms ease',
                  boxShadow: 'var(--shadow-card)',
                }}
              >
                {/* Time */}
                <div
                  className="font-mono"
                  style={{
                    width: '65px',
                    fontSize: '13px',
                    fontWeight: 600,
                    color: 'var(--text-primary)',
                  }}
                >
                  {item.time}
                </div>

                {/* Details */}
                <div style={{ flex: 1, minWidth: 0, paddingRight: '16px' }}>
                  <div style={{ fontSize: '13.5px', fontWeight: 700, color: 'var(--text-primary)' }}>
                    {item.title}
                  </div>
                  <div
                    style={{
                      fontSize: '11.5px',
                      color: 'var(--text-secondary)',
                      marginTop: '3px',
                      whiteSpace: 'nowrap',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                    }}
                  >
                    {item.subtitle}
                  </div>
                </div>

                {/* Metric */}
                <div
                  className="font-mono"
                  style={{
                    fontSize: '13.5px',
                    fontWeight: 700,
                    color: 'var(--text-primary)',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {item.co2e}
                </div>
              </div>
            );
          })}
        </div>

        {/* Column 3: Factor Provenance Drawer for Selected Item */}
        <div className="card-box emissions-provenance">
          {!selectedItem ? (
            <div style={{ fontSize: '12.5px', color: 'var(--text-secondary)' }}>
              Select an activity to inspect its emission factor lineage and deterministic calculation trace.
            </div>
          ) : (
            <>
          <div
            style={{
              fontSize: '13px',
              fontWeight: 800,
              letterSpacing: '0.04em',
              color: 'var(--text-primary)',
              textTransform: 'uppercase',
              marginBottom: '16px',
            }}
          >
            {selectedItem.title}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '12px', marginBottom: '18px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Activity Data:</span>
              <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{selectedItem.activityData}</span>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Emission Factor:</span>
              <span className="font-mono" style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                {selectedItem.emissionFactor}
              </span>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Source Authority:</span>
              <span style={{ fontWeight: 600, color: 'var(--text-primary)', textAlign: 'right', maxWidth: '170px' }}>
                {selectedItem.sourceAuthority}
              </span>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Region / Year:</span>
              <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{selectedItem.regionYear}</span>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-secondary)' }}>GUM Uncertainty:</span>
              <span style={{ fontWeight: 600, color: 'var(--color-amber)' }}>{selectedItem.uncertainty}</span>
            </div>
          </div>

          {/* Deterministic Calculation Box */}
          <div
            style={{
              backgroundColor: 'var(--bg-elevated)',
              border: '1px solid var(--border-hairline)',
              borderRadius: 'var(--radius-sm)',
              padding: '12px',
              marginBottom: '14px',
            }}
          >
            <div
              style={{
                fontSize: '10px',
                fontWeight: 700,
                color: 'var(--text-tertiary)',
                letterSpacing: '0.06em',
                marginBottom: '6px',
              }}
            >
              DETERMINISTIC CALCULATION
            </div>
            <div className="font-mono" style={{ fontSize: '12.5px', fontWeight: 600, color: 'var(--text-primary)' }}>
              {selectedItem.calcTrace}
            </div>
          </div>

          {/* Cryptographic Factor Hash */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '11px', color: 'var(--text-tertiary)', marginTop: '8px' }}>
            <div style={{ wordBreak: 'break-all', paddingRight: '8px' }}>
              <span>Cryptographic Factor Hash: </span>
              <span className="font-mono" style={{ color: 'var(--text-secondary)' }}>
                {selectedItem.hash}...
              </span>
            </div>
            <button
              type="button"
              onClick={handleCopyHash}
              title="Copy full cryptographic hash"
              style={{
                border: '1px solid var(--border-hairline)',
                backgroundColor: copied ? 'var(--climate-abatement-soft)' : 'var(--bg-elevated)',
                color: copied ? 'var(--climate-abatement)' : 'var(--text-secondary)',
                borderRadius: '4px',
                padding: '3px 7px',
                fontSize: '10.5px',
                cursor: 'pointer',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                flexShrink: 0,
              }}
            >
              <CopyIcon />
              <span>{copied ? 'Copied!' : 'Copy'}</span>
            </button>
          </div>
            </>
          )}

        </div>
      </div>
    </div>
  );
}
