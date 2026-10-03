import type { Metadata } from 'next';
import React from 'react';
import './globals.css';
import { Sidebar } from '../components/Sidebar';
import { TopBar } from '../components/TopBar';

export const metadata: Metadata = {
  title: 'CARBONLAB v1.3 | Personal Carbon Intelligence',
  description:
    'Research-grade personal carbon intelligence platform combining physical emission factors, conformal uncertainty quantification, and explainable ML attribution.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <div className="carbonlab-app">
          <Sidebar />
          <div className="carbonlab-main-wrap">
            <TopBar />
            <main className="carbonlab-canvas">{children}</main>
          </div>
        </div>
      </body>
    </html>
  );
}