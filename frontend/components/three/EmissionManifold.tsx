'use client';

import dynamic from 'next/dynamic';
import type { ManifoldSector } from './EmissionManifoldCanvas';

export type { ManifoldSector };

const EmissionManifoldCanvas = dynamic(() => import('./EmissionManifoldCanvas'), {
  ssr: false,
  loading: () => (
    <div className="manifold-wrap" style={{ minHeight: '240px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
      <span style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>Initializing spatial manifold…</span>
    </div>
  ),
});

export function EmissionManifold({
  sectors,
  oodStatus,
}: {
  sectors: ManifoldSector[];
  oodStatus?: string;
}) {
  return <EmissionManifoldCanvas sectors={sectors} oodStatus={oodStatus} />;
}
