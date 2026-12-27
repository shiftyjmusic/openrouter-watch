export interface ModelSummary {
  id: string;
  slug: string;
  variant: string;
  name: string;
  author: string;
  permaslug: string;
  context_length: number | null;
  input_modalities: string[];
  output_modalities: string[];
  pricing: {
    prompt: number | null;
    completion: number | null;
    input_cache_read: number | null;
  };
  display_price: number | null;
  display_unit: string;
  display_label: string | null;
  created: number;
  is_free: boolean;
}

export interface ModelSearchResponse {
  items: ModelSummary[];
  total: number;
  query: string;
}

export interface ProviderPricing {
  input: number | null;
  output: number | null;
  cache_read: number | null;
  cache_write: number | null;
  discount: number | null;
  unit: string | null;
  label: string | null;
}

export interface ProviderEffective {
  input: number | null;
  output: number | null;
  cache_hit_rate: number | null;
  total_tokens: number | null;
}

export interface ProviderPerformance {
  throughput: number | null;
  latency: number | null;
  mean_latency: number | null;
  request_count: number | null;
  window_minutes: number | null;
}

export interface ProviderPriceChange {
  field: string;
  at: string;
  from: number;
  to: number;
}

export interface ProviderRow {
  endpoint_id: string | null;
  provider_name: string;
  provider_slug: string;
  endpoint_tag: string;
  quantization: string | null;
  service_tier: string | null;
  zdr: boolean;
  context_length: number | null;
  max_completion_tokens: number | null;
  pricing: ProviderPricing;
  effective: ProviderEffective | null;
  performance: ProviderPerformance;
  uptime: {
    last_5m: number | null;
    last_30m: number | null;
    last_1d: number | null;
  };
  status: number | string | null;
  supports_tools: boolean;
  last_price_change: ProviderPriceChange | null;
}

export interface ProviderRef {
  endpoint_id: string | null;
  endpoint_tag: string;
  provider_name: string;
  provider_slug: string;
  value: number;
}

export interface ValueLeader {
  rank: number;
  endpoint_id: string | null;
  endpoint_tag: string;
  provider_name: string;
  provider_slug: string;
  score: number;
  effective_input: number | null;
  effective_output: number | null;
  throughput: number | null;
  cache_hit_rate: number | null;
  cache_read_price: number | null;
  list_input_price: number | null;
  cache_savings: number | null;
}

export interface ProviderAnalysis {
  model: {
    id: string;
    name: string;
    canonical_slug: string;
    context_length: number | null;
    is_free: boolean;
    pricing: Record<string, number | null>;
    input_modalities: string[];
    output_modalities: string[];
    url: string;
  };
  variant: string;
  permaslug: string;
  fetched_at: string;
  summary: {
    weighted_input_price: number | null;
    weighted_output_price: number | null;
    weighted_cache_hit_rate: number | null;
    endpoint_count: number;
    effective_count: number;
    provider_count: number;
    total_tokens: number | null;
    cheapest_input: ProviderRef | null;
    cheapest_output: ProviderRef | null;
    value_leaders?: ValueLeader[];
  };
  providers: ProviderRow[];
  warnings: { code: string; message: string }[];
}

export interface ApiKey {
  hash: string;
  name?: string | null;
  label?: string | null;
  limit?: number | null;
  limit_reset?: string | null;
  usage?: number | null;
  usage_daily?: number | null;
  limit_remaining?: number | null;
  include_byok_in_limit?: boolean | null;
  disabled?: boolean | null;
  workspace_id?: string | null;
  [key: string]: unknown;
}

export interface Policy {
  id: string;
  name: string;
  policy_type: string;
  allowed_providers: string[];
  allowed_models: string[];
  api_key_hashes: string[];
  member_ids: string[];
  api_key_count: number | null;
  is_workspace_default: boolean;
  is_legacy_mapped: boolean;
  legacy_guardrail_ids: string[];
  updated_at?: string | null;
}

export interface PolicyOverview {
  policies: Policy[];
  keys: ApiKey[];
  workspace_id: string | null;
  warnings: { code: string; message: string }[];
  keys_error: string | null;
}

export interface ApplyPolicyRequest {
  policy_id?: string | null;
  name?: string | null;
  allowed_providers: string[];
  key_hashes: string[];
}

export interface ApplyPolicyResult {
  policy: {
    id: string;
    name: string;
    allowed_providers: string[];
    api_key_hashes: string[];
  };
  created: boolean;
  migrated_from_legacy: boolean;
  assigned_count: number;
  assigned_key_hashes: string[];
}

export interface Credits {
  total_credits: number;
  total_usage: number;
  balance: number;
  grant_credits: number | null;
  grant_usage: number | null;
}

export type StorageKind = 'env' | 'keyring' | 'file' | null;

export interface ManagementKeyStatus {
  configured: boolean;
  masked: string | null;
  storage: StorageKind;
}

export interface SettingsResponse {
  management_key: ManagementKeyStatus;
}

export interface PermissionCheck {
  ok: boolean;
  error: string | null;
  message: string | null;
}

export interface PermissionsResponse {
  management_key: ManagementKeyStatus;
  checks: {
    credits_read: PermissionCheck;
    keys_read: PermissionCheck;
    policies_read: PermissionCheck;
  };
  writes: string;
}

export interface QuickstartItem {
  modelId: string;
  label?: string | null;
}

export interface QuickstartsResponse {
  items: QuickstartItem[];
  customized: boolean;
}

export interface KeyLimitUpdate {
  limit?: number | null;
  limit_reset?: string | null;
  include_byok_in_limit?: boolean;
}

export class ApiError extends Error {
  code: string;
  status: number;
  params?: Record<string, unknown>;

  constructor(
    code: string,
    message: string,
    status = 0,
    params?: Record<string, unknown>,
  ) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
    this.params = params;
  }
}

interface ErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    params?: Record<string, unknown>;
  };
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (method !== 'GET') headers['X-OpenRouter-Watch'] = '1';

  let response: Response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError('network_error', 'The local backend is not reachable.', 0);
  }

  const text = await response.text();
  let payload: unknown = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }

  if (!response.ok) {
    const error = (payload as ErrorEnvelope | null)?.error;
    throw new ApiError(
      error?.code ?? 'http_error',
      error?.message ?? `Request failed with status ${response.status}.`,
      response.status,
      error?.params,
    );
  }

  return payload as T;
}

export function searchModels(query: string, limit = 24): Promise<ModelSearchResponse> {
  const params = new URLSearchParams({ q: query, limit: String(limit) });
  return request<ModelSearchResponse>('GET', `/api/models?${params.toString()}`);
}

export function analyzeModel(modelId: string, refresh = false): Promise<ProviderAnalysis> {
  const params = new URLSearchParams({ model_id: modelId });
  if (refresh) params.set('refresh', 'true');
  return request<ProviderAnalysis>('GET', `/api/providers?${params.toString()}`);
}

export function getCredits(): Promise<Credits> {
  return request<Credits>('GET', '/api/credits');
}

export function getPolicies(): Promise<PolicyOverview> {
  return request<PolicyOverview>('GET', '/api/policies');
}

export function applyPolicy(body: ApplyPolicyRequest): Promise<ApplyPolicyResult> {
  return request<ApplyPolicyResult>('POST', '/api/policies/apply', body);
}

export function deletePolicy(
  policyId: string,
): Promise<{ deleted: boolean; legacy_guardrails_deleted: string[] }> {
  return request('DELETE', `/api/policies/${encodeURIComponent(policyId)}`);
}

export function updateKeyLimit(keyHash: string, body: KeyLimitUpdate): Promise<{ key: ApiKey }> {
  return request('PATCH', `/api/keys/${encodeURIComponent(keyHash)}`, body);
}

export function getSettings(): Promise<SettingsResponse> {
  return request<SettingsResponse>('GET', '/api/settings');
}

export function updateSettings(body: { management_key: string | null }): Promise<SettingsResponse> {
  return request<SettingsResponse>('PUT', '/api/settings', body);
}

export function getPermissions(): Promise<PermissionsResponse> {
  return request<PermissionsResponse>('GET', '/api/permissions');
}

export function getQuickstarts(): Promise<QuickstartsResponse> {
  return request<QuickstartsResponse>('GET', '/api/quickstarts');
}

export function setQuickstarts(items: QuickstartItem[]): Promise<QuickstartsResponse> {
  return request<QuickstartsResponse>('PUT', '/api/quickstarts', { items });
}

export function resetQuickstarts(): Promise<QuickstartsResponse> {
  return request<QuickstartsResponse>('POST', '/api/quickstarts/reset');
}
