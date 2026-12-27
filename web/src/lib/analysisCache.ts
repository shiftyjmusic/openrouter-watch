import type { ProviderAnalysis } from './api';

const cache = new Map<string, ProviderAnalysis>();

export function getCachedAnalysis(modelId: string): ProviderAnalysis | undefined {
  return cache.get(modelId);
}

export function setCachedAnalysis(modelId: string, analysis: ProviderAnalysis): void {
  cache.set(modelId, analysis);
}
