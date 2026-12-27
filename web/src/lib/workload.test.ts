import { describe, expect, it } from 'vitest';

import type { ProviderRow } from './api';
import {
  buildWorkloadPoints,
  estimateWorkloadCost,
  providerTone,
  type WorkloadAssumptions,
} from './workload';

function row(overrides: Partial<ProviderRow> = {}): ProviderRow {
  return {
    endpoint_id: 'ep-1',
    provider_name: 'StepFun',
    provider_slug: 'stepfun',
    endpoint_tag: 'stepfun/fp8',
    quantization: 'fp8',
    service_tier: null,
    zdr: false,
    context_length: null,
    max_completion_tokens: null,
    pricing: {
      input: 0.075,
      output: 0.3,
      cache_read: 0.0015,
      cache_write: null,
      discount: null,
      unit: '/M tokens',
      label: null,
    },
    effective: {
      input: 0.00398,
      output: 0.3,
      cache_hit_rate: 0.966,
      total_tokens: 1000,
    },
    performance: {
      throughput: 180,
      latency: 600,
      mean_latency: 700,
      request_count: 100,
      window_minutes: 30,
    },
    uptime: { last_5m: 100, last_30m: 100, last_1d: 100 },
    status: 0,
    supports_tools: true,
    last_price_change: null,
    ...overrides,
  };
}

describe('workload cost estimator', () => {
  const agentic: WorkloadAssumptions = {
    inputShare: 0.8,
    outputShare: 0.2,
    cacheHitRate: 0.7,
  };

  it('blends cache read price, normal input and output by workload shares', () => {
    const estimate = estimateWorkloadCost(row(), agentic);
    expect(estimate).not.toBeNull();
    const inputCost = 0.7 * 0.0015 + 0.3 * 0.075;
    expect(estimate?.inputCost).toBeCloseTo(inputCost, 10);
    expect(estimate?.totalCost).toBeCloseTo(0.8 * inputCost + 0.2 * 0.3, 10);
    expect(estimate?.cacheSavings).toBeCloseTo(0.7 * (1 - 0.0015 / 0.075), 10);
  });

  it('falls back to normal input price when cache is unsupported', () => {
    const estimate = estimateWorkloadCost(
      row({
        pricing: {
          input: 0.075,
          output: 0.3,
          cache_read: null,
          cache_write: null,
          discount: null,
          unit: '/M tokens',
          label: null,
        },
      }),
      agentic,
    );
    expect(estimate?.cacheSupported).toBe(false);
    expect(estimate?.cacheHitRate).toBe(0);
    expect(estimate?.inputCost).toBeCloseTo(0.075, 10);
    expect(estimate?.totalCost).toBeCloseTo(0.8 * 0.075 + 0.2 * 0.3, 10);
  });

  it('treats a zero cache-read price as supported free caching', () => {
    const estimate = estimateWorkloadCost(
      row({
        pricing: {
          input: 0.0375,
          output: 0.3,
          cache_read: 0,
          cache_write: null,
          discount: null,
          unit: '/M tokens',
          label: null,
        },
      }),
      agentic,
    );
    expect(estimate?.cacheSupported).toBe(true);
    expect(estimate?.inputCost).toBeCloseTo(0.3 * 0.0375, 10);
    expect(estimate?.cacheSavings).toBeCloseTo(0.7, 10);
  });

  it('builds chart points only for token endpoints with throughput', () => {
    const nonToken = row({
      endpoint_id: 'ep-audio',
      pricing: {
        input: 80,
        output: null,
        cache_read: null,
        cache_write: null,
        discount: null,
        unit: '/M characters',
        label: 'Characters',
      },
    });
    const noThroughput = row({
      endpoint_id: 'ep-slow',
      performance: {
        throughput: null,
        latency: 300,
        mean_latency: null,
        request_count: null,
        window_minutes: null,
      },
    });
    const points = buildWorkloadPoints([row(), nonToken, noThroughput], agentic);
    expect(points.map((point) => point.row.endpoint_id)).toEqual(['ep-1']);
  });

  it('maps provider slugs to a stable tone index', () => {
    expect(providerTone('stepfun')).toBe(providerTone('stepfun'));
    expect(providerTone('stepfun')).toBeGreaterThanOrEqual(0);
    expect(providerTone('stepfun')).toBeLessThan(7);
  });
});
