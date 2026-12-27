function trimZeros(value: string): string {
  if (!value.includes('.')) return value;
  return value.replace(/0+$/, '').replace(/\.$/, '');
}

export function formatPrice(value: number | null | undefined, unit?: string | null): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  const abs = Math.abs(value);
  let numeric: string;
  if (abs >= 1) {
    numeric = value.toFixed(2);
  } else if (abs === 0) {
    numeric = '0';
  } else {
    const digits = abs < 0.0001 ? 8 : abs < 0.001 ? 7 : abs < 0.01 ? 6 : abs < 0.1 ? 6 : 5;
    numeric = trimZeros(value.toFixed(digits));
  }
  const formatted = `$${numeric}`;
  if (!unit) return formatted;
  return unit.startsWith('/') ? `${formatted}${unit}` : `${formatted} ${unit}`;
}

export function formatUsd(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return `$${value.toFixed(digits)}`;
}

export function formatPercentRatio(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  return `${(value * 100).toFixed(1)}%`;
}

export function formatUptime(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  return `${value.toFixed(1)}%`;
}

export function formatThroughput(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  return `${Math.round(value)} tok/s`;
}

export function formatLatency(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  if (value >= 1000) return `${(value / 1000).toFixed(2)} s`;
  return `${Math.round(value)} ms`;
}

export function formatContext(value: number | null | undefined): string {
  if (!value) return '—';
  if (value >= 1_000_000) {
    const millions = value / 1_000_000;
    const formatted = Number.isInteger(millions)
      ? String(millions)
      : millions.toFixed(1).replace(/\.0$/, '');
    return `${formatted}M`;
  }
  if (value >= 1_000) return `${Math.round(value / 1_000)}K`;
  return String(value);
}

export function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  return new Intl.NumberFormat().format(Math.round(value));
}

export function isNonTextModel(input: string[], output: string[]): boolean {
  const textOnly =
    input.length > 0 &&
    input.every((m) => m === 'text') &&
    output.length > 0 &&
    output.every((m) => m === 'text');
  return !textOnly;
}

export function formatModalities(input: string[], output: string[]): string {
  const inputLabel = input.length ? input.join('+') : '?';
  const outputLabel = output.length ? output.join('+') : '?';
  return `${inputLabel} → ${outputLabel}`;
}

export function formatTime(value: string | number | Date | null | undefined): string {
  if (!value) return '—';
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleTimeString(undefined, {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function formatDateTime(value: string | number | Date | null | undefined): string {
  if (!value) return '—';
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function shortHash(hash: string): string {
  if (hash.length <= 12) return hash;
  return `${hash.slice(0, 6)}…${hash.slice(-4)}`;
}
