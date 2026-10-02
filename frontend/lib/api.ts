/**
 * CarbonLab API Client Library
 * Direct typed interface to FastAPI backend services.
 */

import { CalculationContract, ActivityItem, EmissionFactorMetadata } from '../types/carbon';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

export async function calculateEmissions(payload: {
  user_id: string;
  calculation_date: string;
  context: {
    ambient_temp_c?: number;
    congestion_index?: number;
    co_occupants?: number;
  };
  activities: ActivityItem[];
}): Promise<CalculationContract> {
  const res = await fetch(`${API_BASE}/api/v1/emissions/calculate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || `Emissions calculation failed with status ${res.status}`);
  }

  return res.json();
}

export async function fetchFactorsRegistry(): Promise<{
  count: number;
  registry_hash: string;
  factors: EmissionFactorMetadata[];
}> {
  const res = await fetch(`${API_BASE}/api/v1/factors`, {
    method: 'GET',
    headers: { 'Accept': 'application/json' },
  });

  if (!res.ok) {
    throw new Error(`Failed to fetch emission factors: ${res.statusText}`);
  }

  return res.json();
}

export async function queryAssistant(payload: {
  calculation_id?: string;
  contract?: CalculationContract;
  user_message: string;
}): Promise<{
  response_text: string;
  guardrail_status: string;
  verified_numbers_count: number;
  latency_seconds: number;
}> {
  const res = await fetch(`${API_BASE}/api/v1/assistant/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    throw new Error(`Assistant query failed with status ${res.status}`);
  }

  return res.json();
}
