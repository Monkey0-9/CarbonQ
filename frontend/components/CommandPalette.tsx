'use client';

import React, { useState, useEffect, useRef } from 'react';
import {
  OverviewIcon,
  ActivitiesIcon,
  EmissionsIcon,
  InsightsIcon,
  ForecastIcon,
  WhatIfIcon,
  AssistantIcon,
  FactorsIcon,
  ResearchIcon,
  SearchIcon,
} from './Icons';

import { useRouter } from 'next/navigation';
import { useUI } from '../lib/ui';

interface CommandItem {
  id: string;
  title: string;
  category: string;
  href?: string;
  action?: () => void;
  icon: React.ComponentType<{ className?: string }>;
}

const commands: CommandItem[] = [
  { id: '1', title: "Today's Footprint Overview", category: 'Navigation', href: '/', icon: OverviewIcon },
  { id: '2', title: 'Activity Logging & Deterministic Trace', category: 'Track', href: '/activities', icon: ActivitiesIcon },
  { id: '3', title: 'Emissions Ledger & Factor Provenance', category: 'Track', href: '/emissions', icon: EmissionsIcon },
  { id: '4', title: 'Emission Explanations & Model Attributions', category: 'Analyze', href: '/insights', icon: InsightsIcon },
  { id: '5', title: '7-Day Forward Carbon Projection (CQR)', category: 'Analyze', href: '/forecast', icon: ForecastIcon },
  { id: '6', title: 'Counterfactual What-If Sandbox', category: 'Analyze', href: '/what-if', icon: WhatIfIcon },
  { id: '7', title: 'Carbon Intelligence Assistant (Grounded Chat)', category: 'Intelligence', href: '/assistant', icon: AssistantIcon },
  { id: '8', title: 'Certified Emission Factor Registry', category: 'Research', href: '/factors', icon: FactorsIcon },
  { id: '9', title: 'Model Performance & Empirical Validation', category: 'Research', href: '/research', icon: ResearchIcon },
  { id: '10', title: 'trans_car_petrol_compact_arai2024 (0.142 kg/km)', category: 'Factor Lookup', href: '/factors', icon: FactorsIcon },
  { id: '11', title: 'elec_grid_in_cea_v22_net (0.716 kg/kWh)', category: 'Factor Lookup', href: '/factors', icon: FactorsIcon },
  { id: '12', title: 'trans_metro_bmrcl_dmrc (0.038 kg/pass_km)', category: 'Factor Lookup', href: '/factors', icon: FactorsIcon },
];

export function CommandPalette({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const router = useRouter();
  const { theme, toggleTheme, demoMode, toggleDemoMode } = useUI();
  const itemRefs = useRef<Array<HTMLDivElement | null>>([]);

  const allCommands: CommandItem[] = [
    ...commands,
    {
      id: '13',
      title: `Switch to ${theme === 'dark' ? 'Light' : 'Dark'} Theme`,
      category: 'Workspace',
      action: () => toggleTheme(),
      icon: InsightsIcon,
    },
    {
      id: '14',
      title: demoMode ? 'Disable Offline Demo Snapshot' : 'Enable Offline Demo Snapshot',
      category: 'Workspace',
      action: () => {
        toggleDemoMode();
        window.location.reload();
      },
      icon: OverviewIcon,
    },
  ];

  const filtered = allCommands.filter(
    (c) =>
      c.title.toLowerCase().includes(query.toLowerCase()) ||
      c.category.toLowerCase().includes(query.toLowerCase())
  );

  useEffect(() => {
    setSelectedIndex(0);
  }, [query]);

  // Arrow-key navigation must keep the active row visible inside the scrollable list.
  useEffect(() => {
    if (!isOpen) return;
    itemRefs.current[selectedIndex]?.scrollIntoView({ block: 'nearest' });
  }, [isOpen, selectedIndex]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (isOpen) {
          onClose();
        }
      }
      if (!isOpen) return;

      if (e.key === 'Escape') {
        onClose();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setSelectedIndex((prev) => (prev + 1) % (filtered.length || 1));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setSelectedIndex((prev) => (prev - 1 + filtered.length) % (filtered.length || 1));
      } else if (e.key === 'Enter') {
        e.preventDefault();
        const chosen = filtered[selectedIndex];
        if (chosen) {
          if (chosen.action) chosen.action();
          else if (chosen.href) router.push(chosen.href);
          onClose();
        }
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose, filtered, selectedIndex, router]);

  if (!isOpen) return null;

  const handleSelect = (item: CommandItem) => {
    if (item.action) item.action();
    else if (item.href) router.push(item.href);
    onClose();
  };

  return (
    <div className="command-palette-backdrop" onClick={onClose}>
      <div
        className="command-palette-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Command palette"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="command-palette-search-row">
          <SearchIcon />
          <input
            autoFocus
            type="text"
            className="command-palette-input"
            placeholder="Search activities, factors, metrics..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="button" className="command-palette-close" onClick={onClose}>
            ESC
          </button>
        </div>
        <div className="command-palette-list">
          {filtered.length === 0 ? (
            <div className="command-palette-empty">No matching results found</div>
          ) : (
            filtered.map((item, idx) => {
              const IconComp = item.icon;
              const isSelected = idx === selectedIndex;
              return (
                <div
                  key={item.id}
                  ref={(el) => {
                    itemRefs.current[idx] = el;
                  }}
                  className={`command-palette-item ${isSelected ? 'selected' : ''}`}
                  onClick={() => handleSelect(item)}
                  onMouseEnter={() => setSelectedIndex(idx)}
                >
                  <div className="item-icon-wrap">
                    <IconComp />
                  </div>
                  <div className="item-text-wrap">
                    <span className="item-title">{item.title}</span>
                    <span className="item-category">{item.category}</span>
                  </div>
                  <span className="item-jump">Jump to ↵</span>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
