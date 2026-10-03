'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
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
  header?: string;
  items: NavItem[];
}

const navSections: NavSection[] = [
  {
    items: [
      { name: 'Overview', href: '/', icon: OverviewIcon },
    ],
  },
  {
    header: 'TRACK',
    items: [
      { name: 'Activities', href: '/activities', icon: ActivitiesIcon },
      { name: 'Emissions', href: '/emissions', icon: EmissionsIcon },
    ],
  },
  {
    header: 'ANALYZE',
    items: [
      { name: 'Insights', href: '/insights', icon: InsightsIcon },
      { name: 'Forecast', href: '/forecast', icon: ForecastIcon },
      { name: 'What-If', href: '/what-if', icon: WhatIfIcon },
    ],
  },
  {
    header: 'INTELLIGENCE',
    items: [
      { name: 'Audit Assistant', href: '/assistant', icon: AssistantIcon },
    ],
  },
  {
    header: 'RESEARCH',
    items: [
      { name: 'Factors', href: '/factors', icon: FactorsIcon },
      { name: 'Research', href: '/research', icon: ResearchIcon },
    ],
  },
];

export function Sidebar() {
  const pathname = usePathname();

  const isCurrentActive = (href: string) => {
    if (href === '/') return pathname === '/' || pathname === '/overview';
    return pathname.startsWith(href);
  };

  return (
    <aside className="carbonlab-sidebar">
      {/* Brand box */}
      <div className="sidebar-brand">
        <div className="brand-logo-wrap">
          <LogoIcon />
          <span className="brand-title">CARBONQ</span>
        </div>
        <span className="version-tag">Core v1.3</span>
      </div>

      {/* Navigation Sections */}
      <nav className="sidebar-nav">
        {navSections.map((section, idx) => (
          <div key={idx} className="nav-section">
            {section.header && (
              <div className="nav-section-header">{section.header}</div>
            )}
            <div className="nav-items-list">
              {section.items.map((item) => {
                const active = isCurrentActive(item.href);
                const IconComponent = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`nav-link-btn ${active ? 'active' : ''}`}
                  >
                    <span className="nav-icon-wrap">
                      <IconComponent />
                    </span>
                    <span className="nav-label">{item.name}</span>
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* User profile footer */}
      <div className="sidebar-footer">
        <div className="user-profile-row">
          <div className="user-avatar">PP</div>
          <div className="user-info">
            <span className="user-name">Praveen P.</span>
            <span className="user-role">Enterprise Auditor</span>
          </div>
          <button type="button" className="user-settings-btn" title="Settings">
            <SettingsIcon />
          </button>
        </div>
      </div>
    </aside>
  );
}
