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

import {
  DEMO_ACTIVITIES,
  DEMO_FACTORS,
  DEMO_FORECAST,
  DEMO_FORECAST_EVAL,
  DEMO_PROVENANCE,
  DEMO_RECEIPTS,
  demoAssistantReply,
  demoWhatIf,
} from './demo-snapshot';

export const DEMO_STORAGE_KEY = 'carbonq_demo_mode';

export function isDemoModeEnabled(): boolean {
  if (typeof window === 'undefined') return false;
  return window.localStorage.getItem(DEMO_STORAGE_KEY) === 'true';
}

export function setDemoModeStorage(enabled: boolean): void {
  if (typeof window === 'undefined') return;
  if (enabled) window.localStorage.setItem(DEMO_STORAGE_KEY, 'true');
  else window.localStorage.removeItem(DEMO_STORAGE_KEY);
}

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

export const TOKEN_STORAGE_KEY = 'carbonq_token';
export const USER_STORAGE_KEY = 'carbonq_user';

export function setAuthToken(token: string | null): void {
  authToken = token;
  if (typeof window !== 'undefined') {
    if (token) window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    else window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export function loadStoredAuth(): { token: string | null; user: AuthTokenResponse | null } {
  if (typeof window === 'undefined') return { token: null, user: null };
  const token = window.localStorage.getItem(TOKEN_STORAGE_KEY);
  const rawUser = window.localStorage.getItem(USER_STORAGE_KEY);
  let user: AuthTokenResponse | null = null;
  if (rawUser) {
    try {
      user = JSON.parse(rawUser) as AuthTokenResponse;
    } catch {
      user = null;
    }
  }
  if (token) authToken = token;
  return { token, user };
}

export function persistSession(session: AuthTokenResponse): void {
  setAuthToken(session.access_token);
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(session));
  }
}

export function clearSession(): void {
  setAuthToken(null);
  if (typeof window !== 'undefined') window.localStorage.removeItem(USER_STORAGE_KEY);
}

const RETRYABLE_STATUS = new Set([429, 500, 502, 503, 504]);
const MAX_GET_ATTEMPTS = 3;

function authHeader(): Record<string, string> {
  const token =
    authToken ??
    (typeof window !== 'undefined' ? window.localStorage.getItem(TOKEN_STORAGE_KEY) : null);
  return token ? { Authorization: `Bearer ${token}` } : {};
}

let refreshPromise: Promise<AuthTokenResponse | null> | null = null;

/** Read the long-lived refresh credential persisted alongside the session. */
function storedRefreshToken(): string | null {
  if (typeof window === 'undefined') return null;
  const raw = window.localStorage.getItem(USER_STORAGE_KEY);
  if (!raw) return null;
  try {
    return (JSON.parse(raw) as AuthTokenResponse).refresh_token ?? null;
  } catch {
    return null;
  }
}

/**
 * Exchanges the long-lived refresh token for a fresh access token.
 *
 * The access token lives 15 minutes while a tab can sleep for hours, and the
 * backend rejects an expired bearer at /auth/refresh. Sending the refresh
 * token (issued at login/register) lets a woken tab recover instead of being
 * logged out mid-action. Concurrent callers share one in-flight request: a
 * burst of 401s must not stampede /auth/refresh.
 */
export function refreshAccessToken(): Promise<AuthTokenResponse | null> {
  if (refreshPromise) return refreshPromise;
  const refreshToken = storedRefreshToken();
  if (!refreshToken) return Promise.resolve(null);

  const attempt = (async (): Promise<AuthTokenResponse | null> => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
        method: 'POST',
        headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
        cache: 'no-store',
      });
      if (!response.ok) return null;
      const session = (await response.json()) as AuthTokenResponse;
      persistSession(session);
      return session;
    } catch {
      return null;
    }
  })();

  refreshPromise = attempt;
  void attempt.finally(() => {
    if (refreshPromise === attempt) refreshPromise = null;
  });
  return attempt;
}

// A dashboard page fans out into several panels that often ask for the same
// resource. Sharing the in-flight promise avoids duplicate traffic and keeps
// those panels consistent with one another.
const inFlightGets = new Map<string, Promise<unknown>>();

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function performRequest<T>(
  path: string,
  init: RequestInit | undefined,
  isGet: boolean
): Promise<T> {
  let attempt = 0;
  let refreshed = false;

  while (attempt < MAX_GET_ATTEMPTS) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
    let response: Response;
    try {
      response = await fetch(`${API_BASE}${path}`, {
        ...init,
        signal: controller.signal,
        headers: {
          Accept: 'application/json',
          ...authHeader(),
          ...(init?.headers ?? {}),
        },
        cache: 'no-store',
      });
    } catch (cause) {
      clearTimeout(timeout);
      // Only idempotent reads are retried; a mutation must never be replayed
      // because the client cannot know whether the first attempt committed.
      if (isGet && attempt < MAX_GET_ATTEMPTS - 1) {
        attempt += 1;
        await sleep(250 * 2 ** (attempt - 1));
        continue;
      }
      const aborted = cause instanceof DOMException && cause.name === 'AbortError';
      throw new ApiError(
        aborted
          ? `The API did not respond within ${REQUEST_TIMEOUT_MS / 1000} seconds.`
          : `Cannot reach the CarbonQ API at ${API_BASE}. Start the backend with "python -m uvicorn carbonq.api.main:app".`,
        0
      );
    }
    clearTimeout(timeout);

    // A mid-session token expiry must not reach the UI as a 401: refresh once
    // and replay the exact same request with the new bearer token.
    if (response.status === 401 && !refreshed && !path.startsWith('/api/v1/auth/')) {
      refreshed = true;
      const session = await refreshAccessToken();
      if (session) continue;
    }

    if (!response.ok) {
      if (isGet && RETRYABLE_STATUS.has(response.status) && attempt < MAX_GET_ATTEMPTS - 1) {
        attempt += 1;
        await sleep(250 * 2 ** (attempt - 1));
        continue;
      }
      const body = await response.json().catch(() => null);
      throw new ApiError(
        detailToMessage(body, `Request failed with status ${response.status}.`),
        response.status
      );
    }

    return (await response.json()) as T;
  }

  // The loop either returns or throws; this satisfies exhaustive typing.
  throw new ApiError('Request failed after retries.', 0);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (isDemoModeEnabled()) {
    if (path.startsWith('/api/v1/activities/preview')) {
      const body = init?.body ? JSON.parse(String(init.body)) : {};
      const qty = Number(body.quantity ?? 10);
      return {
        category: body.category ?? 'transport',
        activity_type: body.activity_type ?? 'car_petrol_compact',
        raw_quantity: qty,
        raw_unit: body.unit ?? 'km',
        normalized_quantity: qty,
        normalized_unit: body.unit ?? 'km',
        factor_id: 'trans_car_petrol_compact_arai2024',
        factor_value: 0.142,
        authority: 'ARAI BS-VI Type Approval',
        region: 'IN-NAT',
        version: '2024.1',
        uncertainty_pct: 6.5,
        co2e_kg: Number((qty * 0.142).toFixed(4)),
        uncertainty_kg: Number((qty * 0.142 * 0.065).toFixed(4)),
        trace_equation: `${qty} × 0.14200 = ${(qty * 0.142).toFixed(4)} kg CO2e (Demo Snapshot)`,
        calculation_engine_version: '1.3.0',
      } as T;
    }
    if (path.startsWith('/api/v1/activities')) return DEMO_ACTIVITIES as T;
    if (path.startsWith('/api/v1/calculations')) return DEMO_RECEIPTS as T;
    if (path.startsWith('/api/v1/audit/provenance/')) return DEMO_PROVENANCE as T;
    if (path.startsWith('/api/v1/forecast/7-day')) return DEMO_FORECAST as T;
    if (path.startsWith('/api/v1/forecast/evaluation')) return DEMO_FORECAST_EVAL as T;
    if (path.startsWith('/api/v1/factors')) return DEMO_FACTORS as T;
    if (path.startsWith('/api/v1/scenarios/what-if')) {
      const body = init?.body ? JSON.parse(String(init.body)) : {};
      const mod = body.modifications?.[0];
      const factorMap: Record<string, number> = {
        metro: 0.038,
        ev2w: 0.0229,
        bus: 0.028,
        active: 0.0,
      };
      return demoWhatIf(
        Number(body.baseline_co2e ?? 2.556),
        0.142,
        factorMap[mod?.target_type ?? 'metro'] ?? 0.038,
        Number(mod?.quantity ?? 18)
      ) as T;
    }
    if (path.startsWith('/api/v1/assistant/chat')) return demoAssistantReply() as T;
    if (path.startsWith('/health')) {
      return {
        status: 'demo_snapshot',
        environment: 'offline-demo',
        database: { status: 'demo', latency_ms: 0.1 },
        model: { status: 'loaded', version: 'hybrid-lgbm-residual:v1.3.0' },
        factor_registry: { status: 'healthy', factors_loaded: 4, hash: DEMO_FACTORS.registry_hash },
        ollama: { status: 'disabled' },
      } as T;
    }
  }

  const isGet = (init?.method ?? 'GET').toUpperCase() === 'GET';

  if (isGet) {
    const existing = inFlightGets.get(path);
    if (existing) return existing as Promise<T>;
  }

  const promise = performRequest<T>(path, init, isGet);
  if (isGet) {
    inFlightGets.set(path, promise);
    const release = () => inFlightGets.delete(path);
    promise.then(release, release);
  }
  return promise;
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

export function fetchFactorRegistry(region = 'IN-NAT'): Promise<FactorRegistryResponse> {
  return request<FactorRegistryResponse>(`/api/v1/factors?region=${encodeURIComponent(region)}`);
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

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user_id: string;
  role: string;
  /** Long-lived credential used by refreshAccessToken; absent on legacy sessions. */
  refresh_token?: string | null;
}

export interface CurrentUser {
  user_id: string;
  email?: string;
  role: string;
  home_region?: string;
  mode?: string;
}

export function login(payload: { email: string; password: string }): Promise<AuthTokenResponse> {
  return postJson<AuthTokenResponse>('/api/v1/auth/login', payload);
}

export function register(payload: {
  email: string;
  password: string;
  home_region?: string;
}): Promise<AuthTokenResponse> {
  return postJson<AuthTokenResponse>('/api/v1/auth/register', payload);
}

export function fetchMe(): Promise<CurrentUser> {
  return request<CurrentUser>('/api/v1/auth/me');
}

export function updateProfile(payload: { home_region: string }): Promise<CurrentUser> {
  return request<CurrentUser>('/api/v1/auth/me', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export interface ResearchArtifactsResponse {
  available_artifacts: string[];
  missing_artifacts: string[];
  models: Array<Record<string, unknown>> | null;
  ablation: Array<Record<string, unknown>> | null;
  uncertainty: Array<Record<string, unknown>> | null;
  ood_benchmark: Record<string, unknown> | null;
  benchmark_summary: Record<string, unknown> | null;
  external_validation: Record<string, unknown> | null;
}

export function fetchResearchArtifacts(): Promise<ResearchArtifactsResponse> {
  return request<ResearchArtifactsResponse>('/api/v1/research/artifacts');
}