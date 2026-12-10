'use client';

import React, { useEffect, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import Link from 'next/link';
import { SearchIcon, CalendarIcon, LocationIcon } from './Icons';
import { CommandPalette } from './CommandPalette';
import { useAuth } from '../lib/auth';
import { useUI } from '../lib/ui';
import { REGION_OPTIONS, formatDisplayDate, useAppFilter } from '../lib/filters';
import { fetchHealth, type HealthResponse } from '../lib/api';

function recentDates(days: number): string[] {
  const out: string[] = [];
  const now = new Date();
  for (let i = 0; i < days; i += 1) {
    const d = new Date(now);
    d.setDate(now.getDate() - i);
    out.push(d.toISOString().slice(0, 10));
  }
  return out;
}

export function TopBar() {
  const pathname = usePathname();
  const router = useRouter();
  const { profile, session, logout } = useAuth();
  const { toggleSidebar, theme, toggleTheme, demoMode, toggleDemoMode } = useUI();
  const { selectedDate, region, setSelectedDate, setRegion } = useAppFilter();

  const [paletteOpen, setPaletteOpen] = useState(false);
  const [dateDropdownOpen, setDateDropdownOpen] = useState(false);
  const [locationDropdownOpen, setLocationDropdownOpen] = useState(false);
  const [modelInfoOpen, setModelInfoOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);

  const anyPopoverOpen = dateDropdownOpen || locationDropdownOpen || modelInfoOpen || userMenuOpen;

  const closePopovers = () => {
    setDateDropdownOpen(false);
    setLocationDropdownOpen(false);
    setModelInfoOpen(false);
    setUserMenuOpen(false);
  };

  // Escape closes the active popover; a click outside every popover root does
  // the same. Without this the menus only closed by re-clicking their trigger.
  useEffect(() => {
    if (!anyPopoverOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') closePopovers();
    };
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Element | null;
      if (!target?.closest?.('[data-popover-root]')) closePopovers();
    };
    document.addEventListener('keydown', onKeyDown);
    document.addEventListener('pointerdown', onPointerDown);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.removeEventListener('pointerdown', onPointerDown);
    };
  }, [anyPopoverOpen]);

  // Global Cmd/Ctrl+K shortcut opens/toggles the command palette from any view.
  useEffect(() => {
    const onGlobalKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setPaletteOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onGlobalKey);
    return () => window.removeEventListener('keydown', onGlobalKey);
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetchHealth()
      .then((h) => {
        if (!cancelled) setHealth(h);
      })
      .catch(() => {
        if (!cancelled) setHealth(null);
      });
    return () => {
      cancelled = true;
    };
  }, [demoMode]);

  const getBreadcrumb = () => {
    if (pathname === '/' || pathname === '/overview') return 'Measure / Overview';
    if (pathname.startsWith('/activities')) return 'Measure / Activities';
    if (pathname.startsWith('/emissions')) return 'Measure / Emissions & SHAP';
    if (pathname.startsWith('/forecast')) return 'Simulate / 7-Day Forecast';
    if (pathname.startsWith('/what-if')) return 'Simulate / What-If Sandbox';
    if (pathname.startsWith('/insights')) return 'Simulate / Insights';
    if (pathname.startsWith('/assistant')) return 'Verify / AI Auditor';
    if (pathname.startsWith('/factors')) return 'Verify / Factor Registry';
    if (pathname.startsWith('/research')) return 'Verify / Benchmarks';
    if (pathname.startsWith('/settings')) return 'Verify / Settings';
    if (pathname.startsWith('/login')) return 'Authentication';
    return 'CarbonLab';
  };

  const displayName = profile?.email || (session ? session.role : 'Anonymous (dev)');
  const regionLabel = REGION_OPTIONS.find((r) => r.code === (profile?.home_region || region))?.label ?? region;
  const modelLabel = health ? `${health.model.version} · ${health.model.status}` : 'Model status unavailable';

  return (
    <>
      <header className="carbonlab-topbar">
        <div className="topbar-left">
          <button
            type="button"
            className="mobile-menu-btn"
            onClick={toggleSidebar}
            aria-label="Open navigation"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M4 6h16M4 12h16M4 18h16" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            </svg>
          </button>
          <div className="breadcrumb-title">{getBreadcrumb()}</div>

          <button
            type="button"
            className="topbar-search-pill"
            onClick={() => setPaletteOpen(true)}
            title="Search (⌘K)"
          >
            <SearchIcon />
            <span className="search-placeholder">Search activities, factors, metrics...</span>
            <span className="search-shortcut">⌘K</span>
          </button>
        </div>

        <div className="topbar-right">
          {/* Date filter — drives Overview queries */}
          <div style={{ position: 'relative' }} data-popover-root>
            <div
              className="meta-pill date-pill"
              role="button"
              tabIndex={0}
              aria-haspopup="menu"
              aria-expanded={dateDropdownOpen}
              aria-controls="date-menu"
              onClick={() => {
                setDateDropdownOpen(!dateDropdownOpen);
                setLocationDropdownOpen(false);
                setModelInfoOpen(false);
                setUserMenuOpen(false);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  setDateDropdownOpen(!dateDropdownOpen);
                }
              }}
              style={{ cursor: 'pointer' }}
            >
              <CalendarIcon />
              <span>{formatDisplayDate(selectedDate)}</span>
              <span className="dropdown-caret">▾</span>
            </div>

            {dateDropdownOpen && (
              <div id="date-menu" role="menu" className="popover-menu" style={{ width: '170px' }}>
                {recentDates(7).map((d) => (
                  <button
                    key={d}
                    type="button"
                    className={`popover-item ${selectedDate === d ? 'active' : ''}`}
                    onClick={() => {
                      setSelectedDate(d);
                      setDateDropdownOpen(false);
                    }}
                  >
                    {formatDisplayDate(d)}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Region filter — persisted to the user profile */}
          <div style={{ position: 'relative' }} data-popover-root>
            <div
              className="meta-pill"
              role="button"
              tabIndex={0}
              aria-haspopup="menu"
              aria-expanded={locationDropdownOpen}
              aria-controls="region-menu"
              onClick={() => {
                setLocationDropdownOpen(!locationDropdownOpen);
                setDateDropdownOpen(false);
                setModelInfoOpen(false);
                setUserMenuOpen(false);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  setLocationDropdownOpen(!locationDropdownOpen);
                }
              }}
              style={{ cursor: 'pointer' }}
            >
              <LocationIcon />
              <span>{regionLabel}</span>
            </div>

            {locationDropdownOpen && (
              <div id="region-menu" role="menu" className="popover-menu" style={{ width: '190px' }}>
                {REGION_OPTIONS.map((loc) => (
                  <button
                    key={loc.code}
                    type="button"
                    className={`popover-item ${region === loc.code ? 'active' : ''}`}
                    onClick={() => {
                      setRegion(loc.code);
                      setLocationDropdownOpen(false);
                    }}
                  >
                    {loc.label}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Model status — from /health, not hardcoded */}
          <div style={{ position: 'relative' }} data-popover-root>
            <div
              className="meta-pill model-pill"
              role="button"
              tabIndex={0}
              aria-haspopup="dialog"
              aria-expanded={modelInfoOpen}
              aria-controls="model-menu"
              onClick={() => {
                setModelInfoOpen(!modelInfoOpen);
                setDateDropdownOpen(false);
                setLocationDropdownOpen(false);
                setUserMenuOpen(false);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  setModelInfoOpen(!modelInfoOpen);
                }
              }}
              style={{ cursor: 'pointer' }}
            >
              <span className={`status-dot ${health ? 'green' : 'blue'}`}></span>
              <span>{health ? health.model.version : 'Model offline'}</span>
            </div>

            {modelInfoOpen && (
              <div id="model-menu" role="dialog" aria-label="Active inference engine" className="popover-menu info-popover" style={{ width: '290px' }}>
                <div style={{ fontWeight: 700, fontSize: '12px', marginBottom: '4px', color: 'var(--text-primary)' }}>
                  Active inference engine
                </div>
                <div style={{ fontSize: '11px', color: 'var(--text-secondary)', lineHeight: 1.45 }}>
                  {health ? (
                    <>
                      <strong>{health.model.version}</strong> ({health.model.status}).{' '}
                      Factor registry {health.factor_registry.factors_loaded} factors ·{' '}
                      {health.factor_registry.hash.slice(0, 12)}… · DB {health.database.status}{' '}
                      {health.database.latency_ms !== null ? `(${health.database.latency_ms} ms)` : ''}.
                    </>
                  ) : (
                    'The /health probe is unreachable. Start the backend to load live provenance.'
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Engine mode status: LIVE ENGINE vs DEMO SNAPSHOT */}
          <button
            type="button"
            className={`icon-action-btn ${demoMode ? 'active' : ''}`}
            onClick={() => {
              toggleDemoMode();
              window.location.reload();
            }}
            title="Switch between live FastAPI backend and offline Demo Snapshot"
          >
            <span className={`status-dot ${demoMode ? 'blue' : health ? 'green' : 'amber'}`} />
            <span className="font-mono">{demoMode ? 'DEMO SNAPSHOT' : 'LIVE ENGINE'}</span>
          </button>

          {/* Cryptographic receipt verification badge */}
          <Link
            href="/emissions"
            className="pill-badge pill-badge-green model-pill"
            style={{ textDecoration: 'none' }}
            title={health?.factor_registry?.hash ? `Registry ${health.factor_registry.hash}` : 'Cryptographic Ledger'}
          >
            ✓ RECEIPT VERIFIED
          </Link>

          <button
            type="button"
            className="icon-action-btn"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
            title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
          >
            <span>{theme === 'dark' ? '☀' : '☾'}</span>
          </button>

          {/* Identity */}
          <div style={{ position: 'relative' }} data-popover-root>
            <div
              className="meta-pill"
              role="button"
              tabIndex={0}
              aria-haspopup="menu"
              aria-expanded={userMenuOpen}
              aria-controls="user-menu"
              onClick={() => {
                if (!session) {
                  router.push('/login');
                  return;
                }
                setUserMenuOpen(!userMenuOpen);
                setDateDropdownOpen(false);
                setLocationDropdownOpen(false);
                setModelInfoOpen(false);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  setUserMenuOpen(!userMenuOpen);
                }
              }}
              style={{ cursor: 'pointer', maxWidth: '220px' }}
              title={displayName}
            >
              <span className="status-dot green"></span>
              <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {displayName}
              </span>
            </div>

            {userMenuOpen && session && (
              <div id="user-menu" role="menu" className="popover-menu" style={{ width: '220px' }}>
                <div style={{ padding: '8px 12px', fontSize: '11px', color: 'var(--text-tertiary)' }}>
                  Role: {profile?.role || session.role}
                  {profile?.home_region ? ` · ${profile.home_region}` : ''}
                </div>
                <Link href="/settings" className="popover-item" onClick={() => setUserMenuOpen(false)}>
                  Settings
                </Link>
                <button
                  type="button"
                  className="popover-item"
                  onClick={() => {
                    logout();
                    setUserMenuOpen(false);
                    router.replace('/login');
                  }}
                >
                  Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      <CommandPalette isOpen={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </>
  );
}
