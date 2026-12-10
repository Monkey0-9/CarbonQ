'use client';

import React from 'react';

interface KpiCardProps {
  eyebrow: string;
  badge?: string;
  badgeTone?: 'neutral' | 'green' | 'blue' | 'amber' | 'red';
  value: string;
  unit?: string;
  subtitle?: React.ReactNode;
  footer?: React.ReactNode;
  sparkline?: number[];
  sparklineColor?: string;
}

export function KpiCard({
  eyebrow,
  badge,
  badgeTone = 'neutral',
  value,
  unit,
  subtitle,
  footer,
  sparkline,
  sparklineColor = 'var(--climate-baseline)',
}: KpiCardProps) {
  const pts = React.useMemo(() => {
    if (!sparkline || sparkline.length < 2) return null;
    const min = Math.min(...sparkline);
    const max = Math.max(...sparkline);
    const span = max - min || 1;
    const w = 72;
    const h = 24;
    return sparkline
      .map((v, i) => {
        const x = (i / (sparkline.length - 1)) * w;
        const y = h - 3 - ((v - min) / span) * (h - 6);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');
  }, [sparkline]);

  return (
    <div className="card-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
      <div>
        <div className="card-header-row" style={{ marginBottom: '10px' }}>
          <span className="card-eyebrow">{eyebrow}</span>
          {badge && <span className={`pill-badge pill-badge-${badgeTone}`}>{badge}</span>}
        </div>

        <div style={{ display: 'flex', alignItems: 'flex-end', justifyContent: 'space-between', gap: '8px' }}>
          <div style={{ display: 'flex', alignItems: 'baseline' }}>
            <span className="big-metric-num">{value}</span>
            {unit && <span className="big-metric-unit">{unit}</span>}
          </div>

          {pts && (
            <svg width="72" height="24" viewBox="0 0 72 24" aria-hidden="true" style={{ flexShrink: 0 }}>
              <polyline
                points={pts}
                fill="none"
                stroke={sparklineColor}
                strokeWidth="1.75"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          )}
        </div>

        {subtitle && (
          <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '6px' }}>{subtitle}</div>
        )}
      </div>

      {footer && (
        <div
          style={{
            borderTop: '1px solid var(--border-subtle)',
            paddingTop: '9px',
            marginTop: '12px',
            fontSize: '11.5px',
            color: 'var(--text-secondary)',
          }}
        >
          {footer}
        </div>
      )}
    </div>
  );
}
