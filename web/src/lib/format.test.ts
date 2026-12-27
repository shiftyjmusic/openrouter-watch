import { describe, expect, it } from 'vitest';

import {
  formatContext,
  formatLatency,
  formatModalities,
  formatPercentRatio,
  formatPrice,
  formatThroughput,
  formatUsd,
  isNonTextModel,
  shortHash,
} from './format';

describe('formatPrice', () => {
  it('formats token prices with their unit', () => {
    expect(formatPrice(0.035, '/M tokens')).toBe('$0.035/M tokens');
    expect(formatPrice(0.001525, '/M tokens')).toBe('$0.001525/M tokens');
    expect(formatPrice(0, '/M tokens')).toBe('$0/M tokens');
  });

  it('is unit-aware for non-token models', () => {
    expect(formatPrice(80, '/M characters')).toBe('$80.00/M characters');
    expect(formatPrice(0.22, '/hour')).toBe('$0.22/hour');
    expect(formatPrice(0.25272, '/second')).toBe('$0.25272/second');
  });

  it('handles missing values', () => {
    expect(formatPrice(null)).toBe('—');
    expect(formatPrice(undefined, '/M tokens')).toBe('—');
  });
});

describe('number helpers', () => {
  it('formats USD amounts with two decimals', () => {
    expect(formatUsd(15.5295)).toBe('$15.53');
    expect(formatUsd(null)).toBe('—');
  });

  it('formats ratios, throughput and latency', () => {
    expect(formatPercentRatio(0.959)).toBe('95.9%');
    expect(formatThroughput(91.4)).toBe('91 tok/s');
    expect(formatLatency(723)).toBe('723 ms');
    expect(formatLatency(1650)).toBe('1.65 s');
  });

  it('formats context windows compactly', () => {
    expect(formatContext(1_000_000)).toBe('1M');
    expect(formatContext(1_048_576)).toBe('1M');
    expect(formatContext(1_500_000)).toBe('1.5M');
    expect(formatContext(131_072)).toBe('131K');
    expect(formatContext(null)).toBe('—');
  });
});

describe('modalities and hashes', () => {
  it('detects non-text models', () => {
    expect(isNonTextModel(['text'], ['text'])).toBe(false);
    expect(isNonTextModel(['text'], ['speech'])).toBe(true);
    expect(isNonTextModel(['image', 'text'], ['image', 'text'])).toBe(true);
  });

  it('formats modality labels', () => {
    expect(formatModalities(['text', 'image'], ['speech'])).toBe('text+image → speech');
  });

  it('shortens long hashes', () => {
    expect(shortHash('0f33fd975c856ffb1e34192390b6ea34ce')).toBe('0f33fd…34ce');
    expect(shortHash('short')).toBe('short');
  });
});
