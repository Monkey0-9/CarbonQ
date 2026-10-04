/**
 * CarbonQ API client.
 *
 * One base URL, one request helper, typed responses that mirror the Pydantic
 * contracts. Failures surface as ApiError so every surface can render the
 * same inline error state instead of hanging on a skeleton.
 */

import {
  ActivityItemInput,
  AssistantChatResponse,
  CalculationContract,
  FactorRegistryResponse,
  OperationalContext,
  WhatIfModification,
  WhatIfResponse,
} from '../types/carbon';

const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.NEXT_PUBLIC_API ||
  'http://127.0.0.1:8000'
).replace(/\/$/, '');

const REQUEST_TIMEOUT_MS = 12000;

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

type FastAPIErrorBody = { detail?: string | { msg?: string }[] };

function detailToMessage(body: unknown, fallback: string): string {
  const detail = (body as FastAPIErrorBody | null)?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg as string;
  return fallback;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: { Accept: 'application/json', ...(init?.headers ?? {}) },
      cache: 'no-store',
    });
  } catch (cause) {
    const aborted = cause instanceof DOMException && cause.name === 'AbortError';
    throw new ApiError(
      aborted
        ? `The API did not respond within ${REQUEST_TIMEOUT_MS / 1000} seconds.`
        : `Cannot reach the CarbonQ API at ${API_BASE}. Start the backend with "python -m uvicorn carbonq.api.main:app".`,
      0
    );
  } finally {
    clearTimeout(timeout);
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(
      detailToMessage(body, `Request failed with status ${response.status}.`),
      response.status
    );
  }

  return (await response.json()) as T;
}

function postJson<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export function logActivities(payload: {
  user_id: string;
  activity_date: string;
  activities: ActivityItemInput[];
}): Promise<{ status: string; items: unknown[] }> {
  return postJson('/api/v1/activities/batch', payload);
}

export function calculateEmissions(payload: {
  user_id: string;
  calculation_date: string;
  context?: OperationalContext;
  activities?: ActivityItemInput[];
}): Promise<CalculationContract> {
  return postJson<CalculationContract>('/api/v1/emissions/calculate', payload);
}

export function evaluateScenario(payload: {
  calculation_id?: string | null;
  baseline_co2e?: number | null;
  modifications: WhatIfModification[];
}): Promise<WhatIfResponse> {
  return postJson<WhatIfResponse>('/api/v1/scenarios/what-if', payload);
}

export function queryAssistant(payload: {
  calculation_id?: string | null;
  user_message: string;
}): Promise<AssistantChatResponse> {
  return postJson<AssistantChatResponse>('/api/v1/assistant/chat', payload);
}

export function fetchFactorRegistry(): Promise<FactorRegistryResponse> {
  return request<FactorRegistryResponse>('/api/v1/factors');
}

export interface HealthResponse {
  status: string;
  environment: string;
  database: { status: string; latency_ms: number | null };
  model: { status: string; version: string };
  factor_registry: { status: string; factors_loaded: number; hash: string };
  ollama: { status: string };
}

export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>('/health');
}