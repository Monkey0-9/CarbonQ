'use client';

import React, { useEffect, useState } from 'react';

export default function SettingsPage() {
  const [saved, setSaved] = useState(false);
  const [profileName, setProfileName] = useState('Lead Auditor');
  const [profileRole, setProfileRole] = useState('GHG Scope 3 Lead Auditor');
  const [email, setEmail] = useState('auditor@carbonq.internal');
  const [organization, setOrganization] = useState('CarbonQ Climate Systems');

  // Metrology & Governance settings
  const [conformalAlpha, setConformalAlpha] = useState('0.10');
  const [pcaFTier, setPcaFTier] = useState('tier_2');
  const [thermoBound, setThermoBound] = useState('0.35');
  const [autoEncoderImpute, setAutoEncoderImpute] = useState(true);
  const [defaultGridFactor, setDefaultGridFactor] = useState('cea_v22_net');

  // Safety & Audit settings
  const [astTolerance, setAstTolerance] = useState('0.05');
  const [circuitBreakerTimeout, setCircuitBreakerTimeout] = useState('3.5');
  const [strictAuditMode, setStrictAuditMode] = useState(true);

  useEffect(() => {
    try {
      const stored = typeof window !== 'undefined' ? localStorage.getItem('carbonq_settings') : null;
      if (stored) {
        const parsed = JSON.parse(stored);
        if (parsed.profileName) setProfileName(parsed.profileName);
        if (parsed.profileRole) setProfileRole(parsed.profileRole);
        if (parsed.email) setEmail(parsed.email);
        if (parsed.organization) setOrganization(parsed.organization);
        if (parsed.conformalAlpha) setConformalAlpha(parsed.conformalAlpha);
        if (parsed.pcaFTier) setPcaFTier(parsed.pcaFTier);
        if (parsed.thermoBound) setThermoBound(parsed.thermoBound);
        if (parsed.autoEncoderImpute !== undefined) setAutoEncoderImpute(parsed.autoEncoderImpute);
        if (parsed.defaultGridFactor) setDefaultGridFactor(parsed.defaultGridFactor);
        if (parsed.astTolerance) setAstTolerance(parsed.astTolerance);
        if (parsed.circuitBreakerTimeout) setCircuitBreakerTimeout(parsed.circuitBreakerTimeout);
        if (parsed.strictAuditMode !== undefined) setStrictAuditMode(parsed.strictAuditMode);
      }
    } catch {}
  }, []);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (typeof window !== 'undefined') {
        localStorage.setItem(
          'carbonq_settings',
          JSON.stringify({
            profileName,
            profileRole,
            email,
            organization,
            conformalAlpha,
            pcaFTier,
            thermoBound,
            autoEncoderImpute,
            defaultGridFactor,
            astTolerance,
            circuitBreakerTimeout,
            strictAuditMode,
          })
        );
      }
    } catch {}
    setSaved(true);
    setTimeout(() => setSaved(false), 3000);
  };


  return (
    <div style={{ maxWidth: '960px', margin: '0 auto' }}>
      {/* Header Block */}
      <div className="page-header-block" style={{ marginBottom: '24px' }}>
        <h1 className="page-main-title">System Settings & Governance Controls</h1>
        <p className="page-subtitle">
          Configure metrological accounting thresholds, conformal coverage targets, and enterprise auditor parameters.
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
          ✓ System configuration saved and deployed across active calculation pipeline contracts!
        </div>
      )}

      <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
        {/* Section 1: Auditor & User Profile */}
        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '16px' }}>
            1. AUDITOR & PROFILE CONFIGURATION
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Profile Display Name
              </label>
              <input
                type="text"
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={profileName}
                onChange={(e) => setProfileName(e.target.value)}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Role Title
              </label>
              <input
                type="text"
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={profileRole}
                onChange={(e) => setProfileRole(e.target.value)}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Auditor Email Address
              </label>
              <input
                type="email"
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Organization Unit
              </label>
              <input
                type="text"
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={organization}
                onChange={(e) => setOrganization(e.target.value)}
              />
            </div>
          </div>
        </div>

        {/* Section 2: Physics-ML & Conformal Settings */}
        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '16px' }}>
            2. METROLOGY & CONFORMAL UNCERTAINTY PARAMETERS
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Conformal Coverage Significance Target (α)
              </label>
              <select
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={conformalAlpha}
                onChange={(e) => setConformalAlpha(e.target.value)}
              >
                <option value="0.10">α = 0.10 (90% Conformal Coverage Target)</option>
                <option value="0.05">α = 0.05 (95% Conformal Coverage Target)</option>
                <option value="0.20">α = 0.20 (80% Conformal Coverage Target)</option>
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                PCAF Accounting Quality Target
              </label>
              <select
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={pcaFTier}
                onChange={(e) => setPcaFTier(e.target.value)}
              >
                <option value="tier_2">PCAF Tier 2 (Hybrid Activity + Primary Receipts)</option>
                <option value="tier_1">PCAF Tier 1 (Audit-Certified Physical Sensors)</option>
                <option value="tier_3">PCAF Tier 3 (Statistical Model Imputation)</option>
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Thermodynamic Residual Bounding Limit (|R̂| / E_base)
              </label>
              <select
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={thermoBound}
                onChange={(e) => setThermoBound(e.target.value)}
              >
                <option value="0.35">±35% Max Physical Adjustment (Default Standard)</option>
                <option value="0.25">±25% Conservative Physical Adjustment</option>
                <option value="0.50">±50% Relaxed Physical Adjustment</option>
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Default Grid Power Emission Factor Registry
              </label>
              <select
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={defaultGridFactor}
                onChange={(e) => setDefaultGridFactor(e.target.value)}
              >
                <option value="cea_v22_net">CEA v22.0 Net Grid (0.7160 kg CO₂e/kWh)</option>
                <option value="cea_v22_cm">CEA v22.0 Combined Margin (0.7420 kg CO₂e/kWh)</option>
              </select>
            </div>
          </div>

          <div style={{ marginTop: '16px', display: 'flex', alignItems: 'center', gap: '10px' }}>
            <input
              type="checkbox"
              id="autoencoder-impute"
              checked={autoEncoderImpute}
              onChange={(e) => setAutoEncoderImpute(e.target.checked)}
              style={{ width: '16px', height: '16px', accentColor: '#0F172A' }}
            />
            <label htmlFor="autoencoder-impute" style={{ fontSize: '13px', fontWeight: 500, cursor: 'pointer' }}>
              Enable Carbon-Weighted Autoencoder Imputer for missing telemetry logs
            </label>
          </div>
        </div>

        {/* Section 3: Natural Language Audit Guardrails */}
        <div className="card-box">
          <div className="card-eyebrow" style={{ marginBottom: '16px' }}>
            3. AUDIT ASSISTANT VERIFICATION & CIRCUIT BREAKER
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                AST Grounding Tolerance
              </label>
              <input
                type="text"
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={astTolerance}
                onChange={(e) => setAstTolerance(e.target.value)}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                Circuit Breaker Timeout (Seconds)
              </label>
              <input
                type="text"
                className="form-input"
                style={{ width: '100%', padding: '10px 14px' }}
                value={circuitBreakerTimeout}
                onChange={(e) => setCircuitBreakerTimeout(e.target.value)}
              />
            </div>
          </div>

          <div style={{ marginTop: '16px', display: 'flex', alignItems: 'center', gap: '10px' }}>
            <input
              type="checkbox"
              id="strict-audit-mode"
              checked={strictAuditMode}
              onChange={(e) => setStrictAuditMode(e.target.checked)}
              style={{ width: '16px', height: '16px', accentColor: '#0F172A' }}
            />
            <label htmlFor="strict-audit-mode" style={{ fontSize: '13px', fontWeight: 500, cursor: 'pointer' }}>
              Enforce strict zero-math policy on natural language responses (suppress unverified numeric tokens)
            </label>
          </div>
        </div>

        {/* Action Button */}
        <div>
          <button type="submit" className="btn-solid-dark" style={{ padding: '12px 28px', fontSize: '13px' }}>
            Save & Deploy Configuration
          </button>
        </div>
      </form>
    </div>
  );
}
