'use client';

import React, { useEffect } from 'react';

interface DrawerProps {
  open: boolean;
  onClose: () => void;
  eyebrow?: string;
  title: string;
  children: React.ReactNode;
}

export function Drawer({ open, onClose, eyebrow, title, children }: DrawerProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside
        className="drawer-panel"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(e) => e.stopPropagation()}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-start',
            gap: '12px',
            paddingBottom: '14px',
            marginBottom: '16px',
            borderBottom: '1px solid var(--border-hairline)',
          }}
        >
          <div>
            {eyebrow && <div className="card-eyebrow" style={{ marginBottom: '4px' }}>{eyebrow}</div>}
            <h3 style={{ fontSize: '16px', fontWeight: 700, color: 'var(--text-primary)' }}>{title}</h3>
          </div>
          <button
            type="button"
            className="btn-outline"
            style={{ padding: '4px 10px', fontSize: '11.5px' }}
            onClick={onClose}
          >
            Close
          </button>
        </div>
        {children}
      </aside>
    </div>
  );
}
