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
  const [search, setSearch] = useState('');
  const [regionFilter, setRegionFilter] = useState('India (All)');
  const [yearFilter, setYearFilter] = useState('2026');

  useEffect(() => {
    let cancelled = false;
    fetchFactorRegistry()
      .then((res) => {
        if (!cancelled && res.factors && res.factors.length > 0) {
          const mapped: FactorRow[] = res.factors.map((f) => ({
            activity: f.category,
            factorId: f.id,
            region: 'India',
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
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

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
          <option value="India (All)">Region: India (All)</option>
          <option value="Global">Region: Global</option>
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
