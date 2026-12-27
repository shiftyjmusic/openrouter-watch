export function quantizationClass(value: string): string {
  const normalized = value.toLowerCase();
  if (normalized.includes('fp4') || normalized.includes('int4')) return 'badge-quant-fp4';
  if (normalized.includes('fp8') || normalized.includes('int8') || normalized.includes('bf8')) {
    return 'badge-quant-fp8';
  }
  if (normalized.includes('bf16') || normalized.includes('fp16')) {
    return 'badge-quant-fp16';
  }
  if (normalized === 'unknown') return 'badge-quant-unknown';
  return 'badge-quant-other';
}

export function tierClass(tier: string): string {
  const normalized = tier.toLowerCase();
  if (normalized === 'flex') return 'badge-tier-flex';
  if (normalized === 'priority') return 'badge-tier-priority';
  if (normalized.includes('ultra')) return 'badge-tier-ultrafast';
  return 'badge-tier-other';
}

export function isUnknownPrecision(value: string): boolean {
  return value.toLowerCase() === 'unknown';
}
