'use client';

import React, { useEffect, useState } from 'react';
import { fetchFactorRegistry } from '../../lib/api';

interface FactorRow {
  activity: string;
  factorId: string;
  region: string;
  year: number;
  unit: string;
  factorVal: string;
  uncertainty: string;
  authority: string;
  version: string;
}

const factorsData: FactorRow[] = [
  {
    activity: 'transport',
    factorId: 'trans_car_petrol_compact_arai2024',
    region: 'India',
    year: 2026,
    unit: 'km',
    factorVal: '0.142',
    uncertainty: '±6.5%',
    authority: 'ARAI BS-VI Type Approval (<1200cc, reference 6.2 L/100km)',
    version: 'v2024.1',
  },
  {
    activity: 'transport',
    factorId: 'trans_car_petrol_suv_arai2024',
    region: 'India',
    year: 2026,
    unit: 'km',
    factorVal: '0.188',
    uncertainty: '±6.5%',
    authority: 'ARAI BS-VI Type Approval (>1500cc SUV, reference 8.1 L/100km)',
    version: 'v2024.1',
  },
  {
    activity: 'transport',
    factorId: 'trans_car_diesel_arai2024',
    region: 'India',
    year: 2026,
    unit: 'km',
    factorVal: '0.164',
    uncertainty: '±6.5%',
    authority: 'ARAI BS-VI Real Driving Emissions (DPF+SCR)',
    version: 'v2024.1',
  },
  {
    activity: 'transport',
    factorId: 'trans_2w_ice_arai2024',
    region: 'India',
    year: 2026,
    unit: 'km',
    factorVal: '0.045',
    uncertainty: '±6.5%',
    authority: 'ARAI BS-VI 100-150cc Scooter/Motorcycle Testing',
    version: 'v2024.1',
  },
  {
    activity: 'transport',
    factorId: 'trans_2w_ev_grid2024',
    region: 'India',
    year: 2026,
    unit: 'km',
    factorVal: '0.0229',
    uncertainty: '±7%',
    authority: 'ARAI / CEA Grid Lifecycle (0.032 kWh/km * 0.716 kg CO2/kWh)',
    version: 'v2024.1',
  },
  {
    activity: 'transport',
    factorId: 'trans_metro_bmrcl_dmrc',
    region: 'India',
    year: 2026,
    unit: 'passenger_km',
    factorVal: '0.038',
    uncertainty: '±6.5%',
    authority: 'Urban Rapid Transit BMRCL / DMRC Sustainability Disclosures',
    version: 'v2024.1',
  },
  {
    activity: 'transport',
    factorId: 'trans_bus_urban_diesel',
    region: 'India',
    year: 2026,
    unit: 'passenger_km',
    factorVal: '0.028',
    uncertainty: '±8%',
    authority: 'Urban Diesel Public Transit Bus (Avg Occupancy 40 passengers)',
    version: 'v2024.1',
  },
  {
    activity: 'transport',
    factorId: 'trans_active_mobility',
    region: 'India',
    year: 2026,
    unit: 'km',
    factorVal: '0',
    uncertainty: '±0%',
    authority: 'GHG Protocol Corporate Standard (Zero direct tailpipe emissions)',
    version: 'v2024.1',
  },
  {
    activity: 'electricity',
    factorId: 'elec_grid_in_cea_v22_net',
    region: 'India',
    year: 2026,
    unit: 'kWh',
    factorVal: '0.716',
    uncertainty: '±4.2%',
    authority: 'Central Electricity Authority (CEA) Government of India',
    version: 'v22.0',
  },
  {
    activity: 'electricity',
    factorId: 'elec_grid_in_cea_v22_cm',
    region: 'India',
    year: 2026,
    unit: 'kWh',
    factorVal: '0.742',
    uncertainty: '±4.5%',
    authority: 'Central Electricity Authority (CEA) Government of India',
    version: 'v22.0',
  },
  {
    activity: 'electricity',
    factorId: 'elec_td_loss_multiplier_in',
    region: 'India',
    year: 2026,
    unit: 'ratio',
    factorVal: '1.182',
    uncertainty: '±2%',
    authority: 'CEA / State Discom National Transmission Average (+18.2% loss)',
    version: 'v22.0',
  },
];

export default function FactorsPage() {
  const [factors, setFactors] = useState<FactorRow[]>(factorsData);
  const [registryHash, setRegistryHash] = useState<string | null>(null);
  const [totalFactors, setTotalFactors] = useState<number>(factorsData.length);
  const [liveGrid, setLiveGrid] = useState<{
    factor_kg_per_kwh: number;
    provenance: string;
    region: string;
    source: string;
  } | null>(null);
  const [globalGridMap, setGlobalGridMap] = useState<Record<string, number>>({
    'IN-NAT': 0.716,
    CN: 0.582,
    US: 0.369,
    GB: 0.207,
    EU: 0.242,
    JP: 0.462,
    AU: 0.549,
    BR: 0.104,
    GLOBAL: 0.481,
  });
  const [search, setSearch] = useState('');
  const [regionFilter, setRegionFilter] = useState('IN-NAT');
  const [yearFilter, setYearFilter] = useState('2026');

  useEffect(() => {
    let cancelled = false;
    fetchFactorRegistry(regionFilter)
      .then((res) => {
        if (cancelled) return;
        if (res.factors && res.factors.length > 0) {
          const mapped: FactorRow[] = res.factors.map((f) => ({
            activity: f.category,
            factorId: f.id,
            region: regionFilter,
            year: 2026,
            unit: f.primary_unit,
            factorVal: String(f.co2e_factor),
            uncertainty: `±${f.uncertainty_pct}%`,
            authority: f.source_authority,
            version: f.version || 'v2024.1',
          }));
          setFactors(mapped);
          setRegistryHash(res.registry_hash);
          setTotalFactors(res.total_factors);
        }
        if (res.live_marginal_grid_factor) {
          setLiveGrid(res.live_marginal_grid_factor);
        }
        if (res.global_regional_grid_factors_kg_per_kwh) {
          setGlobalGridMap(res.global_regional_grid_factors_kg_per_kwh);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [regionFilter]);

  const filtered = factors.filter((f) => {
    const q = search.toLowerCase();
    const matchesSearch =
      !q ||
      f.factorId.toLowerCase().includes(q) ||
      f.activity.toLowerCase().includes(q) ||
      f.authority.toLowerCase().includes(q);
    return matchesSearch;
  });

  return (
    <div className="factors-page">
      {/* Title */}
      <div className="page-header-block">
        <h1 className="page-main-title">Certified Emission Factor Registry</h1>
        <p className="page-subtitle">
          Immutable data-governance catalog with regulatory authority citations
        </p>
        {registryHash && (
          <p style={{ fontSize: '12px', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', marginTop: '4px' }}>
            REGISTRY SHA-256: {registryHash.slice(0, 16)}… · {totalFactors} CERTIFIED FACTORS LOADED · ISO 14064-1 &amp; GHG PROTOCOL
          </p>
        )}
      </div>

      {/* Global Regional Grid Intensity Strip */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(120px, 1fr))',
          gap: '10px',
          marginBottom: '18px',
        }}
      >
        {Object.entries(globalGridMap).map(([reg, val]) => (
          <button
            key={reg}
            type="button"
            onClick={() => setRegionFilter(reg)}
            style={{
              textAlign: 'left',
              padding: '10px 12px',
              borderRadius: '8px',
              border:
                regionFilter === reg
                  ? '1px solid var(--color-emerald)'
                  : '1px solid var(--border-subtle)',
              background:
                regionFilter === reg ? 'rgba(16, 185, 129, 0.08)' : 'var(--bg-surface)',
              cursor: 'pointer',
            }}
          >
            <div style={{ fontSize: '11px', color: 'var(--text-secondary)', fontWeight: 600 }}>
              {reg}
            </div>
            <div className="font-mono" style={{ fontSize: '15px', fontWeight: 700 }}>
              {val.toFixed(3)} <span style={{ fontSize: '11px', fontWeight: 400 }}>kg/kWh</span>
            </div>
          </button>
        ))}
      </div>

      {liveGrid && (
        <div
          style={{
            marginBottom: '16px',
            padding: '10px 14px',
            borderRadius: '8px',
            border: '1px solid var(--border-subtle)',
            background: 'var(--bg-surface)',
            fontSize: '13px',
            display: 'flex',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '8px',
          }}
        >
          <span>
            Active Grid Factor (<strong>{liveGrid.region}</strong>):{' '}
            <strong className="font-mono">{liveGrid.factor_kg_per_kwh} kg CO₂e/kWh</strong>
          </span>
          <span style={{ color: 'var(--text-secondary)' }}>
            Provenance: <strong>{liveGrid.provenance.toUpperCase()}</strong> · {liveGrid.source}
          </span>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1fr 180px 140px',
          gap: '12px',
          marginBottom: '20px',
        }}
      >
        <input
          type="text"
          className="form-input"
          placeholder="Search factor ID, activity, authority..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />

        <select
          className="form-select"
          value={regionFilter}
          onChange={(e) => setRegionFilter(e.target.value)}
        >
          <option value="IN-NAT">Region: India (IN-NAT)</option>
          <option value="CN">Region: China (CN)</option>
          <option value="US">Region: United States (US)</option>
          <option value="GB">Region: United Kingdom (GB)</option>
          <option value="EU">Region: Europe (EU)</option>
          <option value="JP">Region: Japan (JP)</option>
          <option value="AU">Region: Australia (AU)</option>
          <option value="BR">Region: Brazil (BR)</option>
          <option value="GLOBAL">Region: Global Average</option>
        </select>

        <select
          className="form-select"
          value={yearFilter}
          onChange={(e) => setYearFilter(e.target.value)}
        >
          <option value="2026">Year: 2026</option>
          <option value="2025">Year: 2025</option>
        </select>
      </div>

      {/* Factors Table */}
      <div className="carbon-table-wrap">
        <table className="carbon-table">
          <thead>
            <tr>
              <th>ACTIVITY</th>
              <th>FACTOR ID</th>
              <th>REGION</th>
              <th>YEAR</th>
              <th>UNIT</th>
              <th>FACTOR (KG CO₂E)</th>
              <th>GUM UNCERTAINTY</th>
              <th>SOURCE AUTHORITY</th>
              <th>VERSION</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((row, idx) => (
              <tr key={idx}>
                <td style={{ fontWeight: 600 }}>{row.activity}</td>
                <td className="font-mono" style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
                  {row.factorId}
                </td>
                <td>{row.region}</td>
                <td>{row.year}</td>
                <td>{row.unit}</td>
                <td>
                  <strong className="font-mono" style={{ fontSize: '13px' }}>
                    {row.factorVal}
                  </strong>
                </td>
                <td style={{ color: 'var(--color-amber)', fontWeight: 600 }}>
                  {row.uncertainty}
                </td>
                <td style={{ color: 'var(--text-secondary)', maxWidth: '300px' }}>
                  {row.authority}
                </td>
                <td>
                  <span className="pill-badge pill-badge-neutral">{row.version}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
