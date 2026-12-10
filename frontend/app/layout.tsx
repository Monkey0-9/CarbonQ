import type { Metadata } from 'next';
import React from 'react';
import './globals.css';
import { AppShell } from '../components/AppShell';
import { AuthGate, AuthProvider } from '../lib/auth';
import { AppFilterProvider } from '../lib/filters';
import { UIProvider } from '../lib/ui';

export const metadata: Metadata = {
  title: 'CarbonLab | CarbonQ Core v1.3',
  description:
    'Quantitative climate accounting & physics-bounded ML platform with conformal uncertainty quantification and cryptographic Merkle assurance.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="dark">
      <body>
        <a className="skip-link" href="#main-content">
          Skip to main content
        </a>
        <AuthProvider>
          <AppFilterProvider>
            <UIProvider>
              <AuthGate>
                <AppShell>{children}</AppShell>
              </AuthGate>
            </UIProvider>
          </AppFilterProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
