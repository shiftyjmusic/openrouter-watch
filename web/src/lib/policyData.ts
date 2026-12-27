import { get, writable } from 'svelte/store';

import { getPolicies, type ApiKey, type PolicyOverview } from './api';
import { DATA_REFRESH_INTERVAL_MS } from './refresh';

export const policyOverview = writable<PolicyOverview | null>(null);
export const policyLastLoadedAt = writable<number | null>(null);
export const policyLoading = writable(false);
export const policyError = writable<unknown>(null);

let inFlight: Promise<void> | null = null;
let requestToken = 0;

export function isPolicyDataStale(now = Date.now()): boolean {
  const lastLoaded = get(policyLastLoadedAt);
  return lastLoaded === null || now - lastLoaded >= DATA_REFRESH_INTERVAL_MS;
}

export function loadPolicyOverview(options: { force?: boolean } = {}): Promise<void> {
  const force = options.force ?? false;
  if (!force && get(policyOverview) && !isPolicyDataStale()) {
    return Promise.resolve();
  }
  if (inFlight && !force) {
    return inFlight;
  }
  const token = ++requestToken;
  policyLoading.set(true);
  policyError.set(null);
  const task = (async () => {
    try {
      const result = await getPolicies();
      if (token !== requestToken) return;
      policyOverview.set(result);
      policyLastLoadedAt.set(Date.now());
      policyError.set(null);
    } catch (err) {
      if (token !== requestToken) return;
      policyError.set(err);
    } finally {
      if (token === requestToken) {
        policyLoading.set(false);
        inFlight = null;
      }
    }
  })();
  inFlight = task;
  return task;
}

export function updateCachedApiKey(updated: ApiKey): void {
  policyOverview.update((current) => {
    if (!current) return current;
    return {
      ...current,
      keys: current.keys.map((key) => (key.hash === updated.hash ? { ...key, ...updated } : key)),
    };
  });
}

export function removeCachedPolicy(policyId: string): void {
  policyOverview.update((current) => {
    if (!current) return current;
    return {
      ...current,
      policies: current.policies.filter((policy) => policy.id !== policyId),
    };
  });
}

export function invalidatePolicyCache(): void {
  requestToken++;
  inFlight = null;
  policyOverview.set(null);
  policyLastLoadedAt.set(null);
  policyLoading.set(false);
  policyError.set(null);
}

if (typeof window !== 'undefined') {
  window.addEventListener('orwatch:key-changed', invalidatePolicyCache);
}
