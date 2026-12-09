'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { ApiError } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { REGION_OPTIONS } from '../../lib/filters';

export default function LoginPage() {
  const router = useRouter();
  const { login, register, session } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [homeRegion, setHomeRegion] = useState('IN-KA');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (session) router.replace('/');
  }, [session, router]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === 'login') {
        await login(email.trim(), password);
      } else {
        await register(email.trim(), password, homeRegion);
      }
      router.replace('/');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to reach the authentication service.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ maxWidth: '420px', margin: '48px auto' }}>
      <div className="page-header-block">
        <h1 className="page-main-title">{mode === 'login' ? 'Sign in to CarbonQ' : 'Create an auditor account'}</h1>
        <p className="page-subtitle">
          Every request is scoped to your signed identity. JWTs expire after 15 minutes; re-authenticate when prompted.
        </p>
      </div>

      <div className="card-box">
        <div style={{ display: 'flex', gap: '6px', marginBottom: '18px' }}>
          <button
            type="button"
            className={mode === 'login' ? 'btn-solid-dark' : 'btn-outline'}
            style={{ padding: '7px 14px', fontSize: '12px' }}
            onClick={() => setMode('login')}
          >
            Sign in
          </button>
          <button
            type="button"
            className={mode === 'register' ? 'btn-solid-dark' : 'btn-outline'}
            style={{ padding: '7px 14px', fontSize: '12px' }}
            onClick={() => setMode('register')}
          >
            Register
          </button>
        </div>

        <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <div>
            <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
              Email address
            </label>
            <input
              type="email"
              required
              autoComplete="email"
              className="form-input"
              style={{ width: '100%', padding: '10px 14px' }}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="auditor@company.com"
            />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
              Password
            </label>
            <input
              type="password"
              required
              minLength={mode === 'register' ? 8 : 1}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              className="form-input"
              style={{ width: '100%', padding: '10px 14px' }}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode === 'register' ? 'At least 8 characters' : 'Your password'}
            />
          </div>

          {mode === 'register' && (
            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Home region
              </label>
              <select
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={homeRegion}
                onChange={(e) => setHomeRegion(e.target.value)}
              >
                {REGION_OPTIONS.map((region) => (
                  <option key={region.code} value={region.code}>
                    {region.label} ({region.code})
                  </option>
                ))}
              </select>
            </div>
          )}

          {error && (
            <div
              role="alert"
              style={{
                backgroundColor: '#FEF2F2',
                border: '1px solid #FECACA',
                color: '#B91C1C',
                borderRadius: 'var(--radius-sm)',
                padding: '10px 12px',
                fontSize: '12px',
              }}
            >
              {error}
            </div>
          )}

          <button type="submit" className="btn-solid-dark" disabled={busy} style={{ padding: '11px 18px', opacity: busy ? 0.7 : 1 }}>
            {busy ? 'Authenticating…' : mode === 'login' ? 'Sign in securely' : 'Create account'}
          </button>
        </form>

        <p style={{ marginTop: '16px', fontSize: '11.5px', color: 'var(--text-tertiary)', lineHeight: 1.5 }}>
          Development deployments also accept anonymous requests. Staging and production require a valid bearer token.
        </p>
      </div>
    </div>
  );
}
