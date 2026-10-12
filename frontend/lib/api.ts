/**
 * CarbonQ API client.
 *
 * One base URL, one request helper, typed responses that mirror the Pydantic
 * contracts. Failures surface as ApiError so every surface can render the
 * same inline error state instead of hanging on a skeleton.
 */

import {
  ActivityAuditLog,
  ActivityItemInput,
  ActivityListResponse,
  ActivityPreviewRequest,
  ActivityPreviewResponse,
  ActivityRecord,
  ActivityUpdateRequest,
  AssistantChatResponse,
  AuditLogItem,
  CalculationContract,
  CalculationReceipt,
  FactorRegistryResponse,
  ForecastEvaluationResponse,
  OperationalContext,
  ReceiptSummaryItem,
  ReplayResult,
  SevenDayForecastResponse,
  SingleActivityCreateRequest,
  SLOMetricsResponse,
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

let authToken: string | null = null;

export function setAuthToken(token: string | null): void {
  authToken = token;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  const authHeaders: Record<string, string> = {};
  if (authToken) {
    authHeaders['Authorization'] = `Bearer ${authToken}`;
  } else if (typeof window !== 'undefined') {
    const stored = window.localStorage.getItem('carbonq_token');
    if (stored) authHeaders['Authorization'] = `Bearer ${stored}`;
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        ...authHeaders,
        ...(init?.headers ?? {}),
      },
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

export function previewActivity(payload: ActivityPreviewRequest): Promise<ActivityPreviewResponse> {
  return postJson<ActivityPreviewResponse>('/api/v1/activities/preview', payload);
}

export function createActivity(payload: SingleActivityCreateRequest): Promise<ActivityRecord> {
  return postJson<ActivityRecord>('/api/v1/activities', payload);
}

export function fetchActivities(params?: {
  user_id?: string;
  start_date?: string;
  end_date?: string;
  category?: string;
  include_deleted?: boolean;
  limit?: number;
  offset?: number;
}): Promise<ActivityListResponse> {
  const q = new URLSearchParams();
  if (params?.user_id) q.set('user_id', params.user_id);
  if (params?.start_date) q.set('start_date', params.start_date);
  if (params?.end_date) q.set('end_date', params.end_date);
  if (params?.category) q.set('category', params.category);
  if (params?.include_deleted !== undefined) q.set('include_deleted', String(params.include_deleted));
  if (params?.limit !== undefined) q.set('limit', String(params.limit));
  if (params?.offset !== undefined) q.set('offset', String(params.offset));
  const queryStr = q.toString() ? `?${q.toString()}` : '';
  return request<ActivityListResponse>(`/api/v1/activities${queryStr}`);
}

export function updateActivity(
  id: string,
  payload: ActivityUpdateRequest,
  userId?: string
): Promise<ActivityRecord> {
  const query = userId ? `?user_id=${encodeURIComponent(userId)}` : '';
  return request<ActivityRecord>(`/api/v1/activities/${id}${query}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function deleteActivity(
  id: string,
  userId?: string
): Promise<{ status: string; message: string; id: string }> {
  const query = userId ? `?user_id=${encodeURIComponent(userId)}` : '';
  return request<{ status: string; message: string; id: string }>(`/api/v1/activities/${id}${query}`, {
    method: 'DELETE',
  });
}

export function fetchActivityAudit(
  id: string,
  userId?: string
): Promise<ActivityAuditLog[]> {
  const query = userId ? `?user_id=${encodeURIComponent(userId)}` : '';
  return request<ActivityAuditLog[]>(`/api/v1/activities/${id}/audit${query}`);
}

export function fetchSevenDayForecast(userId?: string): Promise<SevenDayForecastResponse> {
  const q = userId ? `?user_id=${encodeURIComponent(userId)}` : '';
  return request<SevenDayForecastResponse>(`/api/v1/forecast/7-day${q}`);
}

export function fetchForecastEvaluation(): Promise<ForecastEvaluationResponse> {
  return request<ForecastEvaluationResponse>('/api/v1/forecast/evaluation');
}

export function fetchAuditProvenance(calculationId: string): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>(`/api/v1/audit/provenance/${calculationId}`);
}

export function fetchAuditDossier(batchId: string): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>(`/api/v1/audit/dossier/${batchId}`);
}

export function fetchCalculationReceipts(params?: {
  user_id?: string;
  limit?: number;
  offset?: number;
}): Promise<CalculationReceipt[]> {
  const q = new URLSearchParams();
  if (params?.user_id) q.set('user_id', params.user_id);
  if (params?.limit !== undefined) q.set('limit', String(params.limit));
  if (params?.offset !== undefined) q.set('offset', String(params.offset));
  const queryStr = q.toString() ? `?${q.toString()}` : '';
  return request<CalculationReceipt[]>(`/api/v1/calculations${queryStr}`);
}

export function fetchCalculationReceipt(id: string): Promise<CalculationReceipt> {
  return request<CalculationReceipt>(`/api/v1/calculations/${id}`);
}

export function replayCalculation(id: string): Promise<ReplayResult> {
  return postJson<ReplayResult>(`/api/v1/calculations/${id}/replay`, {});
}

export function fetchOperationsMetrics(): Promise<SLOMetricsResponse> {
  return request<SLOMetricsResponse>('/api/v1/operations/metrics');
}

export function fetchOperationReceipts(limit = 20): Promise<ReceiptSummaryItem[]> {
  return request<ReceiptSummaryItem[]>(`/api/v1/operations/receipts?limit=${limit}`);
}

export function fetchOperationAuditEvents(limit = 25): Promise<AuditLogItem[]> {
  return request<AuditLogItem[]>(`/api/v1/operations/audit-events?limit=${limit}`);
}