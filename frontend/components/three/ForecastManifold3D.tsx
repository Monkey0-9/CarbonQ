'use client';

import dynamic from 'next/dynamic';
import type { Forecast3DPoint } from './ForecastManifold3DCanvas';

export type { Forecast3DPoint };

const ForecastManifold3DCanvas = dynamic(() => import('./ForecastManifold3DCanvas'), {
  ssr: false,
  loading: () => (
    <div className="manifold-wrap" style={{ minHeight: '260px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
      <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Initializing 3D forecast manifold…</span>
    </div>
  ),
});

export function ForecastManifold3D({
  points,
  height,
  compact,
}: {
  points: Forecast3DPoint[];
  height?: string;
  compact?: boolean;
}) {
  return <ForecastManifold3DCanvas points={points} height={height} compact={compact} />;
}
