import React from 'react';
import Link from 'next/link';

export default function NotFound() {
  return (
    <div className="state-panel" role="status">
      <div className="state-icon" aria-hidden="true">
        404
      </div>
      <h1 className="state-title">Page not found</h1>
      <p className="state-copy">
        The route you requested is not part of the CarbonQ workspace. Nothing was calculated or
        changed.
      </p>
      <div className="state-actions">
        <Link className="btn-solid-dark" href="/">
          Back to overview
        </Link>
      </div>
    </div>
  );
}
