'use client';

import React from 'react';
import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';
import { useUI } from '../lib/ui';

export function AppShell({ children }: { children: React.ReactNode }) {
  const { sidebarCollapsed } = useUI();

  return (
    <div className="carbonlab-app">
      <Sidebar />
      <div className={`carbonlab-main-wrap ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
        <TopBar />
        <main id="main-content" className="carbonlab-canvas" tabIndex={-1}>
          {children}
        </main>
      </div>
    </div>
  );
}
