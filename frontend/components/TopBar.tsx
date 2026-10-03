'use client';

import React, { useState } from 'react';
import { usePathname } from 'next/navigation';
import { SearchIcon, CalendarIcon, LocationIcon } from './Icons';
import { CommandPalette } from './CommandPalette';

export function TopBar() {
  const pathname = usePathname();
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [selectedDate, setSelectedDate] = useState('Oct 2, 2026');
  const [dateDropdownOpen, setDateDropdownOpen] = useState(false);

  const [selectedLocation, setSelectedLocation] = useState('Bengaluru, IN');
  const [locationDropdownOpen, setLocationDropdownOpen] = useState(false);

  const [tierInfoOpen, setTierInfoOpen] = useState(false);
  const [modelInfoOpen, setModelInfoOpen] = useState(false);

  const getBreadcrumb = () => {
    if (pathname === '/' || pathname === '/overview') {
      return 'Overview';
    }
    if (pathname.startsWith('/activities')) {
      return 'Track / Activities';
    }
    if (pathname.startsWith('/emissions')) {
      return 'Track / Emissions';
    }
    if (pathname.startsWith('/insights')) {
      return 'Analyze / Insights & Attribution';
    }
    if (pathname.startsWith('/forecast')) {
      return 'Analyze / 7-Day Forecast';
    }
    if (pathname.startsWith('/what-if')) {
      return 'Analyze / Counterfactual What-If';
    }
    if (pathname.startsWith('/assistant')) {
      return 'Intelligence / Audit Assistant';
    }
    if (pathname.startsWith('/factors')) {
      return 'Research / Factor Catalog';
    }
    if (pathname.startsWith('/research')) {
      return 'Research / Validation & Benchmarks';
    }
    return 'CarbonLab';
  };

  return (
    <>
      <header className="carbonlab-topbar">
        <div className="topbar-left">
          <div className="breadcrumb-title">{getBreadcrumb()}</div>

          <button
            type="button"
            className="topbar-search-pill"
            onClick={() => setPaletteOpen(true)}
            title="Search (⌘K)"
          >
            <SearchIcon />
            <span className="search-placeholder">
              Search activities, factors, metrics...
            </span>
            <span className="search-shortcut">⌘K</span>
          </button>
        </div>

        <div className="topbar-right">
          {/* Calendar Dropdown */}
          <div style={{ position: 'relative' }}>
            <div
              className="meta-pill date-pill"
              onClick={() => {
                setDateDropdownOpen(!dateDropdownOpen);
                setLocationDropdownOpen(false);
                setTierInfoOpen(false);
                setModelInfoOpen(false);
              }}
              style={{ cursor: 'pointer' }}
            >
              <CalendarIcon />
              <span>{selectedDate}</span>
              <span className="dropdown-caret">▾</span>
            </div>

            {dateDropdownOpen && (
              <div className="popover-menu" style={{ width: '150px' }}>
                {['Oct 2, 2026', 'Oct 1, 2026', 'Sep 30, 2026', 'Sep 29, 2026', 'Sep 28, 2026'].map((d) => (
                  <button
                    key={d}
                    type="button"
                    className={`popover-item ${selectedDate === d ? 'active' : ''}`}
                    onClick={() => {
                      setSelectedDate(d);
                      setDateDropdownOpen(false);
                    }}
                  >
                    {d}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Location Dropdown */}
          <div style={{ position: 'relative' }}>
            <div
              className="meta-pill"
              onClick={() => {
                setLocationDropdownOpen(!locationDropdownOpen);
                setDateDropdownOpen(false);
                setTierInfoOpen(false);
                setModelInfoOpen(false);
              }}
              style={{ cursor: 'pointer' }}
            >
              <LocationIcon />
              <span>{selectedLocation}</span>
            </div>

            {locationDropdownOpen && (
              <div className="popover-menu" style={{ width: '160px' }}>
                {['Bengaluru, IN', 'New Delhi, IN', 'Mumbai, IN', 'San Francisco, US'].map((loc) => (
                  <button
                    key={loc}
                    type="button"
                    className={`popover-item ${selectedLocation === loc ? 'active' : ''}`}
                    onClick={() => {
                      setSelectedLocation(loc);
                      setLocationDropdownOpen(false);
                    }}
                  >
                    {loc}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Quality Tier Pill with info popover */}
          <div style={{ position: 'relative' }}>
            <div
              className="meta-pill"
              onClick={() => {
                setTierInfoOpen(!tierInfoOpen);
                setDateDropdownOpen(false);
                setLocationDropdownOpen(false);
                setModelInfoOpen(false);
              }}
              style={{ cursor: 'pointer' }}
            >
              <span className="status-dot green"></span>
              <span>PCAF Tier 2</span>
            </div>

            {tierInfoOpen && (
              <div className="popover-menu info-popover" style={{ width: '260px' }}>
                <div style={{ fontWeight: 700, fontSize: '12px', marginBottom: '4px', color: 'var(--text-primary)' }}>
                  PCAF Data Quality Standard
                </div>
                <div style={{ fontSize: '11px', color: 'var(--text-secondary)', lineHeight: 1.4 }}>
                  Current Score: <strong>Tier 2 (Adapted)</strong>. 75% telemetry verified via OBD-II sensors and smart meters; 25% verified receipts.
                </div>
              </div>
            )}
          </div>

          {/* Model Status Pill with info popover */}
          <div style={{ position: 'relative' }}>
            <div
              className="meta-pill"
              onClick={() => {
                setModelInfoOpen(!modelInfoOpen);
                setDateDropdownOpen(false);
                setLocationDropdownOpen(false);
                setTierInfoOpen(false);
              }}
              style={{ cursor: 'pointer' }}
            >
              <span className="status-dot blue"></span>
              <span>Hybrid-XGB v1.3 Online</span>
            </div>

            {modelInfoOpen && (
              <div className="popover-menu info-popover" style={{ width: '270px' }}>
                <div style={{ fontWeight: 700, fontSize: '12px', marginBottom: '4px', color: 'var(--text-primary)' }}>
                  Active Inference Engine
                </div>
                <div style={{ fontSize: '11px', color: 'var(--text-secondary)', lineHeight: 1.4 }}>
                  <strong>Hybrid-XGB v1.3</strong> (Physics-bounded + LightGBM residual + 90% CQR calibration). Latency: 18ms. AST circuit breaker active.
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      <CommandPalette isOpen={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </>
  );
}
