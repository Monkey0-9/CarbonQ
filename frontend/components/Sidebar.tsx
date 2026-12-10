'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useAuth } from '../lib/auth';
import { useUI } from '../lib/ui';
import {
  LogoIcon,
  OverviewIcon,
  ActivitiesIcon,
  EmissionsIcon,
  InsightsIcon,
  ForecastIcon,
  WhatIfIcon,
  AssistantIcon,
  FactorsIcon,
  ResearchIcon,
  SettingsIcon,
} from './Icons';

interface NavItem {
  name: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
}

interface NavSection {
  header: string;
  items: NavItem[];
}

const navSections: NavSection[] = [
  {
    header: 'MEASURE',
    items: [
      { name: 'Overview', href: '/', icon: OverviewIcon },
      { name: 'Activities', href: '/activities', icon: ActivitiesIcon },
      { name: 'Emissions & SHAP', href: '/emissions', icon: EmissionsIcon },
    ],
  },
  {
    header: 'SIMULATE & PREDICT',
    items: [
      { name: '7-Day Forecast', href: '/forecast', icon: ForecastIcon },
      { name: 'What-If Sandbox', href: '/what-if', icon: WhatIfIcon },
      { name: 'Insights', href: '/insights', icon: InsightsIcon },
    ],
  },
  {
    header: 'VERIFY & GOVERN',
    items: [
      { name: 'AI Auditor', href: '/assistant', icon: AssistantIcon },
      { name: 'Factor Registry', href: '/factors', icon: FactorsIcon },
      { name: 'Benchmarks', href: '/research', icon: ResearchIcon },
      { name: 'Settings', href: '/settings', icon: SettingsIcon },
    ],
  },
];

function initialsFor(email: string | undefined): string {
  if (!email) return 'CQ';
  const local = email.split('@')[0] ?? '';
  const parts = local.split(/[._-]+/).filter(Boolean);
  const letters = parts.length > 1 ? parts[0][0] + parts[1][0] : local.slice(0, 2);
  return letters.toUpperCase() || 'CQ';
}

export function Sidebar() {
  const pathname = usePathname();
  const { profile, session } = useAuth();
  const { sidebarOpen, setSidebarOpen, sidebarCollapsed, toggleSidebarCollapsed } = useUI();

  const isCurrentActive = (href: string) => {
    if (href === '/') return pathname === '/' || pathname === '/overview';
    return pathname.startsWith(href);
  };

  const email = profile?.email || session?.user_id;
  const displayName = email || 'Anonymous operator';
  const roleLabel = profile?.role
    ? `${profile.role.charAt(0).toUpperCase()}${profile.role.slice(1)}`
    : session
      ? session.role
      : 'Development mode';

  return (
    <>
      <div
        className={`sidebar-scrim ${sidebarOpen ? 'visible' : ''}`}
        onClick={() => setSidebarOpen(false)}
        aria-hidden="true"
      />
      <aside
        className={`carbonlab-sidebar ${sidebarOpen ? 'open' : ''} ${sidebarCollapsed ? 'collapsed' : ''}`}
        aria-label="Primary"
      >
        <div className="sidebar-brand">
          <div className="brand-logo-wrap">
            <LogoIcon />
            {!sidebarCollapsed && <span className="brand-title">CARBONLAB</span>}
          </div>
          {!sidebarCollapsed && <span className="version-tag">v1.3</span>}
          <button
            type="button"
            className="sidebar-collapse-btn"
            onClick={toggleSidebarCollapsed}
            aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {sidebarCollapsed ? '»' : '«'}
          </button>
          <button
            type="button"
            className="sidebar-close-btn"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            ×
          </button>
        </div>

        <nav className="sidebar-nav" aria-label="Sections">
          {navSections.map((section) => (
            <div key={section.header} className="nav-section">
              {!sidebarCollapsed && <div className="nav-section-header">{section.header}</div>}
              <div className="nav-items-list">
                {section.items.map((item) => {
                  const active = isCurrentActive(item.href);
                  const IconComponent = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`nav-link-btn ${active ? 'active' : ''}`}
                      aria-current={active ? 'page' : undefined}
                      title={sidebarCollapsed ? item.name : undefined}
                      onClick={() => setSidebarOpen(false)}
                    >
                      <span className="nav-icon-wrap">
                        <IconComponent />
                      </span>
                      {!sidebarCollapsed && <span className="nav-label">{item.name}</span>}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="user-profile-row">
            <div className="user-avatar" aria-hidden="true">
              {initialsFor(email)}
            </div>
            {!sidebarCollapsed && (
              <>
                <div className="user-info">
                  <span className="user-name" title={displayName}>
                    {displayName}
                  </span>
                  <span className="user-role">{roleLabel}</span>
                </div>
                <Link href="/settings" className="user-settings-btn" aria-label="Settings">
                  <SettingsIcon />
                </Link>
              </>
            )}
          </div>
        </div>
      </aside>
    </>
  );
}
