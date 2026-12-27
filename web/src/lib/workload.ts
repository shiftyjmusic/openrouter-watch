import type { ProviderRow } from './api';

export type WorkloadProfileId = 'agentic' | 'inputHeavy' | 'outputHeavy' | 'custom';

export interface WorkloadAssumptions {
  inputShare: number;
  outputShare: number;
  cacheHitRate: number;
}

export interface WorkloadProfile extends WorkloadAssumptions {
  id: WorkloadProfileId;
}

export interface WorkloadEstimate {
  inputCost: number;
  outputCost: number;
  totalCost: number;
  cacheHitRate: number;
  cacheSavings: number;
  cacheSupported: boolean;
}

export interface WorkloadPoint {
  row: ProviderRow;
  estimate: WorkloadEstimate;
  throughput: number;
}

export const WORKLOAD_PROFILES: WorkloadProfile[] = [
  { id: 'agentic', inputShare: 0.8, outputShare: 0.2, cacheHitRate: 0.7 },
  { id: 'inputHeavy', inputShare: 0.9, outputShare: 0.1, cacheHitRate: 0.2 },
  { id: 'outputHeavy', inputShare: 0.2, outputShare: 0.8, cacheHitRate: 0.1 },
];

export function clampRatio(value: number, fallback = 0): number {
  if (!Number.isFinite(value)) return fallback;
  return Math.min(1, Math.max(0, value));
}

export function workloadProfile(
  id: WorkloadProfileId,
  custom: WorkloadAssumptions,
): WorkloadProfile {
  if (id === 'custom') {
    return { id, ...custom };
  }
  return WORKLOAD_PROFILES.find((profile) => profile.id === id) ?? WORKLOAD_PROFILES[0];
}

export function estimateWorkloadCost(
  row: ProviderRow,
  assumptions: WorkloadAssumptions,
): WorkloadEstimate | null {
  const { input, output, cache_read: cacheRead, unit } = row.pricing;
  if (input === null || input === undefined || output === null || output === undefined) {
    return null;
  }
  if (unit && !unit.toLowerCase().includes('token')) {
    return null;
  }
  const cacheSupported = cacheRead !== null && cacheRead !== undefined;
  const cacheHitRate = cacheSupported ? clampRatio(assumptions.cacheHitRate) : 0;
  const inputCost =
    cacheHitRate * (cacheRead ?? 0) + (1 - cacheHitRate) * input;
  const totalCost =
    clampRatio(assumptions.inputShare, 0.5) * inputCost +
    clampRatio(assumptions.outputShare, 0.5) * output;
  const cacheSavings =
    cacheSupported && input > 0
      ? clampRatio(cacheHitRate * (1 - (cacheRead ?? 0) / input))
      : 0;
  return {
    inputCost,
    outputCost: output,
    totalCost,
    cacheHitRate,
    cacheSavings,
    cacheSupported,
  };
}

export function buildWorkloadPoints(
  rows: ProviderRow[],
  assumptions: WorkloadAssumptions,
): WorkloadPoint[] {
  const points: WorkloadPoint[] = [];
  for (const row of rows) {
    const throughput = row.performance.throughput;
    if (throughput === null || throughput <= 0) continue;
    const estimate = estimateWorkloadCost(row, assumptions);
    if (!estimate) continue;
    points.push({ row, estimate, throughput });
  }
  return points;
}

export function providerTone(providerSlug: string): number {
  let hash = 0;
  for (let index = 0; index < providerSlug.length; index += 1) {
    hash = (hash * 31 + providerSlug.charCodeAt(index)) >>> 0;
  }
  return hash % 7;
}
