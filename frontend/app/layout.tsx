import type { Metadata } from 'next';
import React from 'react';
import './globals.css';
import { Sidebar } from '../components/Sidebar';
import { TopBar } from '../components/TopBar';
import { AuthGate, AuthProvider } from '../lib/auth';
import { AppFilterProvider } from '../lib/filters';
import { UIProvider } from '../lib/ui';

export const metadata: Metadata = {
  title: 'CarbonQ Core v1.3 | Scope 3 Carbon Accounting',
  description:
    'Research-grade carbon accounting platform combining physical emission factors, conformal uncertainty quantification, and explainable ML attribution.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main-content">
          Skip to main content
        </a>
        <AuthProvider>
          <AppFilterProvider>
            <UIProvider>
              <AuthGate>
                <div className="carbonlab-app">
                  <Sidebar />
                  <div className="carbonlab-main-wrap">
                    <TopBar />
                    <main id="main-content" className="carbonlab-canvas" tabIndex={-1}>
                      {children}
                    </main>
                  </div>
                </div>
              </AuthGate>
            </UIProvider>
          </AppFilterProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
