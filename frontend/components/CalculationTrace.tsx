import React from 'react';

interface CalculationTraceProps {
  quantity: number;
  unit: string;
  factor: number;
  factorUnit: string;
  co2e: number;
  factorId: string;
  authority: string;
  region: string;
  year: number;
  uncertaintyPct: number;
}

export const CalculationTrace: React.FC<CalculationTraceProps> = ({
  quantity,
  unit,
  factor,
  factorUnit,
  co2e,
  factorId,
  authority,
  region,
  year,
  uncertaintyPct,
}) => {
  return (
    <div style={{
      background: '#FFFFFF',
      border: '1px solid #E5E7EB',
      borderRadius: '8px',
      padding: '1.25rem',
      fontFamily: 'system-ui, sans-serif',
    }}>
      <div style={{
        fontSize: '0.72rem',
        fontWeight: 700,
        textTransform: 'uppercase',
        letterSpacing: '0.06em',
        color: '#5F6368',
        marginBottom: '0.75rem',
      }}>
        Deterministic Calculation Trace
      </div>

      <div style={{
        background: '#F1F3F4',
        border: '1px solid #E5E7EB',
        borderRadius: '6px',
        padding: '1rem',
        fontFamily: 'monospace',
        fontSize: '0.85rem',
      }}>
        <div style={{ color: '#5F6368', fontSize: '0.7rem' }}>EQUATION</div>
        <div>
          {quantity} {unit} × {factor} kg CO₂e/{factorUnit}
        </div>
        <div style={{
          fontSize: '1.25rem',
          fontWeight: 800,
          color: '#111111',
          marginTop: '0.35rem',
        }}>
          ≈ {co2e.toFixed(2)} kg CO₂e
        </div>
      </div>

      <div style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '0.35rem',
        fontSize: '0.78rem',
        color: '#5F6368',
        marginTop: '1rem',
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
          <span>Factor ID:</span>
          <code style={{ color: '#111111', fontWeight: 600 }}>{factorId}</code>
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
          <span>Regulatory Authority:</span>
          <span style={{ color: '#111111' }}>{authority}</span>
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
          <span>Region / Year:</span>
          <span style={{ color: '#111111' }}>{region} / {year}</span>
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
          <span>GUM Uncertainty:</span>
          <span style={{ color: '#B7791F', fontWeight: 600 }}>± {uncertaintyPct}%</span>
        </div>
      </div>
    </div>
  );
};
