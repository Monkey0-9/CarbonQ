'use client';

import React from 'react';

export default function AppError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="state-panel" role="alert">
      <div className="state-icon" aria-hidden="true">
        !
      </div>
      <h1 className="state-title">This view failed to render</h1>
      <p className="state-copy">
        {error.message || 'An unexpected client error occurred while rendering the dashboard.'}
      </p>
      {error.digest && (
        <p className="state-meta font-mono">Reference: {error.digest}</p>
      )}
      <div className="state-actions">
        <button type="button" className="btn-solid-dark" onClick={reset}>
          Try again
        </button>
        <a className="btn-outline" href="/">
          Back to overview
        </a>
      </div>
      <p className="state-meta">
        No partial figures are shown on failure. If the backend is unreachable, start it with{' '}
        <code>python -m uvicorn carbonq.api.main:app</code>.
      </p>
    </div>
  );
}
