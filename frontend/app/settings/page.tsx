'use client';

import React, { useEffect, useState } from 'react';
import {
  ApiError,
  fetchFactorRegistry,
  fetchHealth,
  updateProfile,
  type HealthResponse,
} from '../../lib/api';
import type { FactorRegistryResponse } from '../../types/carbon';
import { useAuth } from '../../lib/auth';
import { REGION_OPTIONS } from '../../lib/filters';

export default function SettingsPage() {
  const { profile, session, refreshProfile } = useAuth();
  const [homeRegion, setHomeRegion] = useState('IN-KA');
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [registry, setRegistry] = useState<FactorRegistryResponse | null>(null);

  useEffect(() => {
    if (profile?.home_region) setHomeRegion(profile.home_region);
  }, [profile?.home_region]);

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchHealth().catch(() => null), fetchFactorRegistry().catch(() => null)]).then(([h, r]) => {
      if (cancelled) return;
      setHealth(h);
      setRegistry(r);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setSaving(true);
    try {
      await updateProfile({ home_region: homeRegion });
      await refreshProfile();
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to persist settings.');
    } finally {
      setSaving(false);
    }
  };

  const isAnonymous = !session || profile?.mode === 'development-legacy';

  return (
    <div style={{ maxWidth: '960px', margin: '0 auto' }}>
      <div className="page-header-block" style={{ marginBottom: '24px' }}>
        <h1 className="page-main-title">Profile &amp; Runtime Configuration</h1>
        <p className="page-subtitle">
          Server-persisted profile fields are editable. Conformal, physics and guardrail parameters are deployment
          constants owned by the backend — shown here for audit transparency, not editable from a browser.
        </p>
      </div>

      {saved && (
        <div
          style={{
            backgroundColor: 'var(--color-emerald-light)',
            border: '1px solid var(--color-emerald-border)',
            color: 'var(--color-emerald)',
            padding: '12px 18px',
            borderRadius: 'var(--radius-sm)',
            marginBottom: '20px',
            fontSize: '13px',
            fontWeight: 600,
          }}
        >
          ✓ Profile saved to the CarbonQ database.
        </div>
      )}

      {error && (
        <div
          role="alert"
          style={{
            backgroundColor: '#FEF2F2',
            border: '1px solid #FECACA',
            color: '#B91C1C',
            padding: '12px 18px',
            borderRadius: 'var(--radius-sm)',
            marginBottom: '20px',
            fontSize: '13px',
          }}
        >
          {error}
        </div>
      )}

      <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '16px' }}>1. AUDITOR PROFILE</div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Email address
              </label>
              <input
                type="email"
                readOnly
                className="form-input"
                style={{ width: '100%', padding: '10px 14px', backgroundColor: '#F8FAFC' }}
                value={profile?.email ?? (isAnonymous ? 'anonymous (development)' : 'unavailable')}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Role
              </label>
              <input
                type="text"
                readOnly
                className="form-input"
                style={{ width: '100%', padding: '10px 14px', backgroundColor: '#F8FAFC' }}
                value={profile?.role ?? session?.role ?? 'USER'}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Home region
              </label>
              <select
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={homeRegion}
                disabled={isAnonymous}
                onChange={(e) => setHomeRegion(e.target.value)}
              >
                {REGION_OPTIONS.map((region) => (
                  <option key={region.code} value={region.code}>
                    {region.label} ({region.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                User ID
              </label>
              <input
                type="text"
                readOnly
                className="form-input font-mono"
                style={{ width: '100%', padding: '10px 14px', backgroundColor: '#F8FAFC', fontSize: '11.5px' }}
                value={profile?.user_id ?? session?.user_id ?? '—'}
              />
            </div>
          </div>

          {isAnonymous && (
            <p style={{ marginTop: '14px', fontSize: '12px', color: 'var(--text-tertiary)' }}>
              Anonymous development identities cannot persist profile changes. Sign in with an account to enable
              server-side preferences.
            </p>
          )}
        </div>

        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '16px' }}>2. RUNTIME CONFIGURATION (READ-ONLY)</div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '14px', fontSize: '12.5px' }}>
            {[
              ['Environment', health?.environment ?? '—'],
              ['Model version', health?.model.version ?? '—'],
              ['Model status', health?.model.status ?? '—'],
              ['Ollama status', health?.ollama.status ?? '—'],
              ['Factor registry version', registry ? `${registry.total_factors} factors` : '—'],
              ['Registry SHA-256', registry ? `${registry.registry_hash.slice(0, 24)}…` : '—'],
              ['Database', health ? `${health.database.status} (${health.database.latency_ms ?? '—'} ms)` : '—'],
              ['Conformal target', 'α = 0.10 (90%)'],
              ['Residual physical clamp', '±35% of baseline'],
              ['AST grounding tolerance', '0.05 USD/unit (server config)'],
            ].map(([label, value]) => (
              <div
                key={label}
                style={{ display: 'flex', justifyContent: 'space-between', gap: '12px', paddingBottom: '8px', borderBottom: '1px solid var(--border-subtle)' }}
              >
                <span style={{ color: 'var(--text-secondary)' }}>{label}</span>
                <span className="font-mono" style={{ fontWeight: 600, color: 'var(--text-primary)', textAlign: 'right' }}>
                  {value}
                </span>
              </div>
            ))}
          </div>

          <p style={{ marginTop: '14px', fontSize: '11.5px', color: 'var(--text-tertiary)', lineHeight: 1.5 }}>
            These values are enforced by the deployed backend. Changing them requires a configuration rollout, not a
            browser write — so this page does not pretend otherwise.
          </p>
        </div>

        <div>
          <button
            type="submit"
            className="btn-solid-dark"
            style={{ padding: '12px 28px', fontSize: '13px', opacity: isAnonymous || saving ? 0.6 : 1 }}
            disabled={isAnonymous || saving}
          >
            {saving ? 'Saving…' : 'Save profile'}
          </button>
        </div>
      </form>
    </div>
  );
}
