import React from 'react';

interface MetricCardProps {
  label: string;
  value: string | number;
  unit?: string;
  subtext?: string;
  deltaText?: string;
  deltaDirection?: 'positive' | 'negative' | 'neutral';
  tag?: string;
}

export const MetricCard: React.FC<MetricCardProps> = ({
  label,
  value,
  unit,
  subtext,
  deltaText,
  deltaDirection,
  tag,
}) => {
  return (
    <div style={{
      background: '#FFFFFF',
      border: '1px solid #E5E7EB',
      borderRadius: '8px',
      padding: '1.25rem 1.5rem',
      boxShadow: '0 1px 3px rgba(0, 0, 0, 0.05)',
    }}>
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        marginBottom: '0.5rem',
      }}>
        <span style={{
          fontSize: '0.74rem',
          fontWeight: 700,
          textTransform: 'uppercase',
          letterSpacing: '0.05em',
          color: '#5F6368',
        }}>
          {label}
        </span>
        {tag && (
          <span style={{
            fontSize: '0.68rem',
            fontFamily: 'monospace',
            background: '#F1F3F4',
            padding: '0.15rem 0.4rem',
            borderRadius: '4px',
            color: '#5F6368',
          }}>
            {tag}
          </span>
        )}
      </div>

      <div style={{
        display: 'flex',
        alignItems: 'baseline',
        gap: '0.45rem',
        margin: '0.4rem 0',
      }}>
        <span style={{
          fontSize: '2.5rem',
          fontWeight: 800,
          letterSpacing: '-0.03em',
          color: '#111111',
          lineHeight: 1,
          fontFeatureSettings: '"tnum" 1',
        }}>
          {value}
        </span>
        {unit && (
          <span style={{ fontSize: '0.95rem', fontWeight: 600, color: '#5F6368' }}>
            {unit}
          </span>
        )}
      </div>

      {subtext && (
        <div style={{ fontSize: '0.8rem', color: '#5F6368', marginTop: '0.4rem' }}>
          {subtext}
        </div>
      )}

      {deltaText && (
        <div style={{
          fontSize: '0.8rem',
          fontWeight: 600,
          marginTop: '0.75rem',
          paddingTop: '0.5rem',
          borderTop: '1px solid #F0F2F4',
          color: deltaDirection === 'negative' ? '#0F766E' : '#B42318',
        }}>
          {deltaText}
        </div>
      )}
    </div>
  );
};
