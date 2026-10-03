'use client';

import React, { useState } from 'react';
import { CopyIcon } from '../../components/Icons';

interface LedgerItem {
  id: string;
  time: string;
  title: string;
  category: 'Transport' | 'Electricity' | 'Diet' | 'Waste';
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

const ledgerItems: LedgerItem[] = [
  {
    id: '1',
    time: '08:20',
    title: 'Petrol Car Commute',
    category: 'Transport',
    subtitle: '18 km · ARAI BS-VI Type Approval · Tier 3 OBD-II',
    co2e: '2.56 kg CO₂e',
    activityData: '18 km',
    emissionFactor: '0.142 kg CO₂e / km',
    sourceAuthority: 'ARAI BS-VI Type Approval',
    regionYear: 'India / 2026',
    uncertainty: '± 0.17 kg',
    calcTrace: '18 × 0.142 = 2.56 kg CO₂e',
    hash: '4fbb09346b6be8a3016489cc797',
  },
  {
    id: '2',
    time: '10:15',
    title: 'Electricity (Workstation Baseload)',
    category: 'Electricity',
    subtitle: '3.5 kWh · CEA v22.0 Unified Grid · Tier 2 Bill',
    co2e: '2.51 kg CO₂e',
    activityData: '3.5 kWh',
    emissionFactor: '0.716 kg CO₂e / kWh',
    sourceAuthority: 'Central Electricity Authority (CEA) v22.0',
    regionYear: 'India / 2026',
    uncertainty: '± 0.11 kg',
    calcTrace: '3.5 × 0.716 = 2.51 kg CO₂e',
    hash: '77ac08ef9182390a1bc724018',
  },
  {
    id: '3',
    time: '13:30',
    title: 'Lunch (Lacto-Vegetarian Meal)',
    category: 'Diet',
    subtitle: '1 day · NIN IFCT 2017 & Poore-Nemecek · Tier 1 Diary',
    co2e: '0.62 kg CO₂e',
    activityData: '1 meal',
    emissionFactor: '0.620 kg CO₂e / meal',
    sourceAuthority: 'NIN IFCT 2017 & Poore-Nemecek',
    regionYear: 'India / 2026',
    uncertainty: '± 0.05 kg',
    calcTrace: '1 × 0.620 = 0.62 kg CO₂e',
    hash: '9012a4b88019fe213459ac',
  },
  {
    id: '4',
    time: '18:45',
    title: 'Metro Rail Transit Return',
    category: 'Transport',
    subtitle: '15 km · BMRCL Metro Disclosures · Tier 3 Smart Card',
    co2e: '0.57 kg CO₂e',
    activityData: '15 km',
    emissionFactor: '0.038 kg CO₂e / km',
    sourceAuthority: 'Urban Rapid Transit BMRCL Disclosures',
    regionYear: 'India / 2026',
    uncertainty: '± 0.04 kg',
    calcTrace: '15 × 0.038 = 0.57 kg CO₂e',
    hash: '12e89f81a7493b821099ff',
  },
  {
    id: '5',
    time: '21:00',
    title: 'Municipal Solid Waste',
    category: 'Waste',
    subtitle: '0.8 kg · CPCB 2023 Guidelines · Tier 1 Estimate',
    co2e: '0.39 kg CO₂e',
    activityData: '0.8 kg',
    emissionFactor: '0.4875 kg CO₂e / kg',
    sourceAuthority: 'CPCB 2023 Guidelines',
    regionYear: 'India / 2026',
    uncertainty: '± 0.04 kg',
    calcTrace: '0.8 × 0.4875 = 0.39 kg CO₂e',
    hash: '5561a09d3c22019ff8812a',
  },
];

export default function EmissionsPage() {
  const [selectedCategory, setSelectedCategory] = useState<string>('All');
  const [selectedItemId, setSelectedItemId] = useState<string>('1');
  const [copied, setCopied] = useState(false);

  const selectedItem = ledgerItems.find((i) => i.id === selectedItemId) || ledgerItems[0];

  const handleCopyHash = () => {
    if (selectedItem?.hash) {
      navigator.clipboard.writeText(selectedItem.hash);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const filteredItems = selectedCategory === 'All'
    ? ledgerItems
    : ledgerItems.filter((item) => item.category === selectedCategory);

  return (
    <div className="emissions-page">
      {/* Page Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">Emissions Ledger</h1>
        <p className="page-subtitle">
          Chronological activity stream with full factor provenance drawer
        </p>
      </div>

      {/* 3-Column Layout */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '200px 1fr 340px',
          gap: '20px',
          alignItems: 'start',
        }}
      >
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
                  border: 'none',
                  fontSize: '12.5px',
                  fontWeight: selectedCategory === 'All' ? 700 : 500,
                  backgroundColor: selectedCategory === 'All' ? '#0F172A' : 'transparent',
                  color: selectedCategory === 'All' ? '#FFFFFF' : 'var(--text-secondary)',
                  cursor: 'pointer',
                }}
              >
                All Categories
              </button>
              <button
                type="button"
                onClick={() => setSelectedCategory('Transport')}
                style={{
                  textAlign: 'left',
                  padding: '7px 10px',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  fontSize: '12.5px',
                  fontWeight: selectedCategory === 'Transport' ? 700 : 500,
                  backgroundColor: selectedCategory === 'Transport' ? '#0F172A' : 'transparent',
                  color: selectedCategory === 'Transport' ? '#FFFFFF' : 'var(--text-secondary)',
                  cursor: 'pointer',
                }}
              >
                Transport (5)
              </button>
              <button
                type="button"
                onClick={() => setSelectedCategory('Electricity')}
                style={{
                  textAlign: 'left',
                  padding: '7px 10px',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  fontSize: '12.5px',
                  fontWeight: selectedCategory === 'Electricity' ? 700 : 500,
                  backgroundColor: selectedCategory === 'Electricity' ? '#0F172A' : 'transparent',
                  color: selectedCategory === 'Electricity' ? '#FFFFFF' : 'var(--text-secondary)',
                  cursor: 'pointer',
                }}
              >
                Electricity (3)
              </button>
              <button
                type="button"
                onClick={() => setSelectedCategory('Diet')}
                style={{
                  textAlign: 'left',
                  padding: '7px 10px',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  fontSize: '12.5px',
                  fontWeight: selectedCategory === 'Diet' ? 700 : 500,
                  backgroundColor: selectedCategory === 'Diet' ? '#0F172A' : 'transparent',
                  color: selectedCategory === 'Diet' ? '#FFFFFF' : 'var(--text-secondary)',
                  cursor: 'pointer',
                }}
              >
                Diet (3)
              </button>
              <button
                type="button"
                onClick={() => setSelectedCategory('Waste')}
                style={{
                  textAlign: 'left',
                  padding: '7px 10px',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  fontSize: '12.5px',
                  fontWeight: selectedCategory === 'Waste' ? 700 : 500,
                  backgroundColor: selectedCategory === 'Waste' ? '#0F172A' : 'transparent',
                  color: selectedCategory === 'Waste' ? '#FFFFFF' : 'var(--text-secondary)',
                  cursor: 'pointer',
                }}
              >
                Waste (1)
              </button>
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
          {filteredItems.map((item) => {
            const isSelected = item.id === selectedItemId;
            return (
              <div
                key={item.id}
                onClick={() => setSelectedItemId(item.id)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  padding: '16px 20px',
                  backgroundColor: isSelected ? '#EFF6FF' : '#FFFFFF',
                  border: isSelected ? '1.5px solid #3B82F6' : '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-md)',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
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
        <div className="card-box" style={{ position: 'sticky', top: '76px' }}>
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
              backgroundColor: '#F8FAFC',
              border: '1px solid var(--border-subtle)',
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
                border: '1px solid var(--border-color)',
                backgroundColor: copied ? 'var(--color-emerald-light)' : '#FFFFFF',
                color: copied ? 'var(--color-emerald)' : 'var(--text-secondary)',
                borderRadius: '4px',
                padding: '3px 6px',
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

        </div>
      </div>
    </div>
  );
}
