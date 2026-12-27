import { get, writable } from 'svelte/store';

export type Theme = 'system' | 'light' | 'muted' | 'dark';
export type Accent =
  | 'emerald'
  | 'purple'
  | 'teal'
  | 'amber'
  | 'orange'
  | 'blue'
  | 'rose'
  | 'custom';

const THEME_KEY = 'orwatch.theme';
const ACCENT_KEY = 'orwatch.accent';
const CUSTOM_ACCENT_KEY = 'orwatch.customAccent';
const CUSTOM_BG_KEY = 'orwatch.customBackground';
const AUTO_REFRESH_KEY = 'orwatch.autoRefresh';
const CREDITS_REFRESH_KEY = 'orwatch.creditsRefreshMinutes';
const SELECTED_MODEL_KEY = 'orwatch.selectedModel';
const SELECTED_POLICY_KEY = 'orwatch.selectedPolicyId';
const ACCENTS: Accent[] = ['purple', 'emerald', 'blue', 'orange', 'amber', 'rose'];
const DEFAULT_CUSTOM_ACCENT = '#6d28d9';
const HEX_COLOR = /^#[0-9a-f]{6}$/i;
const CUSTOM_BACKGROUND_TOKENS = [
  '--bg',
  '--surface',
  '--surface-subtle',
  '--surface-hover',
  '--border',
  '--border-strong',
  '--text',
  '--text-muted',
  '--accent',
  '--accent-secondary',
  '--accent-tertiary',
  '--accent-contrast',
  '--accent-soft',
  '--accent-secondary-soft',
  '--accent-tertiary-soft',
  '--gold',
  '--gold-soft',
  '--danger',
  '--danger-soft',
  '--warning',
  '--warning-soft',
  '--state-warning',
  '--state-attention',
  '--state-success',
  '--info-soft',
  '--mod-blue',
  '--mod-purple',
  '--mod-orange',
  '--mod-pink',
  '--mod-teal',
  '--mod-slate',
  '--quick-tone-0',
  '--quick-tone-1',
  '--quick-tone-2',
  '--quick-tone-3',
  '--quick-tone-4',
  '--quick-tone-5',
  '--quick-tone-6',
  '--shadow-popover',
];

function readStorage(key: string): string | null {
  if (typeof window === 'undefined') return null;
  return window.localStorage.getItem(key);
}

function normalizeHex(value: string | null): string | null {
  if (!value) return null;
  const trimmed = value.trim().toLowerCase();
  return HEX_COLOR.test(trimmed) ? trimmed : null;
}

function parseHex(hex: string): [number, number, number] {
  return [
    Number.parseInt(hex.slice(1, 3), 16),
    Number.parseInt(hex.slice(3, 5), 16),
    Number.parseInt(hex.slice(5, 7), 16),
  ];
}

function toHex(r: number, g: number, b: number): string {
  const channel = (value: number) =>
    Math.max(0, Math.min(255, Math.round(value)))
      .toString(16)
      .padStart(2, '0');
  return `#${channel(r)}${channel(g)}${channel(b)}`;
}

function mixHex(first: string, second: string, weight: number): string {
  const [ar, ag, ab] = parseHex(first);
  const [br, bg, bb] = parseHex(second);
  return toHex(ar + (br - ar) * weight, ag + (bg - ag) * weight, ab + (bb - ab) * weight);
}

function luminance(hex: string): number {
  const [r, g, b] = parseHex(hex);
  return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
}

function hexToHsl(hex: string): [number, number, number] {
  const [rRaw, gRaw, bRaw] = parseHex(hex);
  const r = rRaw / 255;
  const g = gRaw / 255;
  const b = bRaw / 255;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const l = (max + min) / 2;
  let h = 0;
  let s = 0;
  if (max !== min) {
    const delta = max - min;
    s = l > 0.5 ? delta / (2 - max - min) : delta / (max + min);
    if (max === r) h = (g - b) / delta + (g < b ? 6 : 0);
    else if (max === g) h = (b - r) / delta + 2;
    else h = (r - g) / delta + 4;
    h *= 60;
  }
  return [h, s * 100, l * 100];
}

function hslToHex(hue: number, saturation: number, lightness: number): string {
  const h = ((hue % 360) + 360) % 360;
  const s = Math.max(0, Math.min(100, saturation)) / 100;
  const l = Math.max(0, Math.min(100, lightness)) / 100;
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
  const m = l - c / 2;
  let r = 0;
  let g = 0;
  let b = 0;
  if (h < 60) [r, g, b] = [c, x, 0];
  else if (h < 120) [r, g, b] = [x, c, 0];
  else if (h < 180) [r, g, b] = [0, c, x];
  else if (h < 240) [r, g, b] = [0, x, c];
  else if (h < 300) [r, g, b] = [x, 0, c];
  else [r, g, b] = [c, 0, x];
  return toHex((r + m) * 255, (g + m) * 255, (b + m) * 255);
}

function customAccentTriplet(hex: string): [string, string, string] {
  const [h, s, l] = hexToHsl(hex);
  const saturation = Math.max(36, Math.min(62, s * 0.72));
  const lightness = Math.max(36, Math.min(46, l * 0.9));
  return [hex, hslToHex(h - 75, saturation, lightness), hslToHex(h + 70, saturation, lightness)];
}

function readTheme(): Theme {
  const stored = readStorage(THEME_KEY);
  return stored === 'light' || stored === 'muted' || stored === 'dark' || stored === 'system'
    ? stored
    : 'system';
}

function readAccent(): Accent {
  const stored = readStorage(ACCENT_KEY);
  if (stored === 'custom') return 'custom';
  return stored && (ACCENTS as string[]).includes(stored) ? (stored as Accent) : 'purple';
}

function readCustomAccent(): string {
  return normalizeHex(readStorage(CUSTOM_ACCENT_KEY)) ?? DEFAULT_CUSTOM_ACCENT;
}

function readCustomBackground(): string | null {
  return normalizeHex(readStorage(CUSTOM_BG_KEY));
}

function applyCustomBackground(value: string | null): void {
  if (typeof document === 'undefined') return;
  const style = document.documentElement.style;
  if (!value) {
    for (const token of CUSTOM_BACKGROUND_TOKENS) style.removeProperty(token);
    return;
  }
  const isLight = luminance(value) > 0.55;
  style.setProperty('--bg', value);
  style.setProperty('--surface', mixHex(value, '#ffffff', isLight ? 0.85 : 0.055));
  style.setProperty('--surface-subtle', mixHex(value, '#ffffff', isLight ? 0.55 : 0.1));
  style.setProperty('--surface-hover', mixHex(value, '#ffffff', isLight ? 0.7 : 0.07));
  style.setProperty('--border', isLight ? mixHex(value, '#0f172a', 0.12) : mixHex(value, '#ffffff', 0.14));
  style.setProperty('--border-strong', isLight ? mixHex(value, '#0f172a', 0.22) : mixHex(value, '#ffffff', 0.22));
  style.setProperty('--text', isLight ? mixHex(value, '#0b1220', 0.92) : mixHex(value, '#ffffff', 0.9));
  style.setProperty('--text-muted', isLight ? mixHex(value, '#475569', 0.7) : mixHex(value, '#ffffff', 0.62));
  const accentMix = isLight ? 'var(--accent-1)' : 'color-mix(in srgb, var(--accent-1) 72%, white)';
  const accentSecondaryMix = isLight
    ? 'var(--accent-2)'
    : 'color-mix(in srgb, var(--accent-2) 72%, white)';
  const accentTertiaryMix = isLight
    ? 'var(--accent-3)'
    : 'color-mix(in srgb, var(--accent-3) 72%, white)';
  style.setProperty('--accent', accentMix);
  style.setProperty('--accent-secondary', accentSecondaryMix);
  style.setProperty('--accent-tertiary', accentTertiaryMix);
  style.setProperty('--accent-contrast', isLight ? '#ffffff' : '#07130e');
  style.setProperty('--accent-soft', `color-mix(in srgb, var(--accent) ${isLight ? 10 : 16}%, transparent)`);
  style.setProperty(
    '--accent-secondary-soft',
    `color-mix(in srgb, var(--accent-secondary) ${isLight ? 10 : 16}%, transparent)`,
  );
  style.setProperty(
    '--accent-tertiary-soft',
    `color-mix(in srgb, var(--accent-tertiary) ${isLight ? 10 : 16}%, transparent)`,
  );
  if (isLight) {
    style.setProperty('--gold', '#a56a09');
    style.setProperty('--gold-soft', 'rgba(180, 131, 30, 0.12)');
    style.setProperty('--danger', '#dc2626');
    style.setProperty('--danger-soft', 'rgba(220, 38, 38, 0.08)');
    style.setProperty('--warning', '#dc2626');
    style.setProperty('--warning-soft', 'rgba(220, 38, 38, 0.08)');
    style.setProperty('--state-warning', '#dc2626');
    style.setProperty('--state-attention', '#b45309');
    style.setProperty('--state-success', '#15803d');
    style.setProperty('--info-soft', 'rgba(59, 130, 246, 0.08)');
    style.setProperty('--mod-blue', '#2563eb');
    style.setProperty('--mod-purple', '#7c3aed');
    style.setProperty('--mod-orange', '#b45309');
    style.setProperty('--mod-pink', '#be185d');
    style.setProperty('--mod-teal', '#0f766e');
    style.setProperty('--mod-slate', '#475569');
    style.setProperty('--quick-tone-0', '#047857');
    style.setProperty('--quick-tone-1', '#1d4ed8');
    style.setProperty('--quick-tone-2', '#6d28d9');
    style.setProperty('--quick-tone-3', '#a16207');
    style.setProperty('--quick-tone-4', '#c2410c');
    style.setProperty('--quick-tone-5', '#be123c');
    style.setProperty('--quick-tone-6', '#0f766e');
    style.setProperty('--shadow-popover', '0 8px 24px rgb(15 23 42 / 0.14)');
  } else {
    style.setProperty('--gold', '#e5b85c');
    style.setProperty('--gold-soft', 'rgba(229, 184, 92, 0.12)');
    style.setProperty('--danger', '#f87171');
    style.setProperty('--danger-soft', 'rgba(248, 113, 113, 0.1)');
    style.setProperty('--warning', '#f87171');
    style.setProperty('--warning-soft', 'rgba(248, 113, 113, 0.1)');
    style.setProperty('--state-warning', '#f87171');
    style.setProperty('--state-attention', '#fbbf24');
    style.setProperty('--state-success', '#4ade80');
    style.setProperty('--info-soft', 'rgba(96, 165, 250, 0.1)');
    style.setProperty('--mod-blue', '#60a5fa');
    style.setProperty('--mod-purple', '#a78bfa');
    style.setProperty('--mod-orange', '#fbbf24');
    style.setProperty('--mod-pink', '#f472b6');
    style.setProperty('--mod-teal', '#2dd4bf');
    style.setProperty('--mod-slate', '#94a3b8');
    style.setProperty('--quick-tone-0', '#34d399');
    style.setProperty('--quick-tone-1', '#60a5fa');
    style.setProperty('--quick-tone-2', '#a78bfa');
    style.setProperty('--quick-tone-3', '#fbbf24');
    style.setProperty('--quick-tone-4', '#fb923c');
    style.setProperty('--quick-tone-5', '#fb7185');
    style.setProperty('--quick-tone-6', '#2dd4bf');
    style.setProperty('--shadow-popover', '0 8px 24px rgb(0 0 0 / 0.4)');
  }
}

export const theme = writable<Theme>(readTheme());

theme.subscribe((value) => {
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(THEME_KEY, value);
  }
  if (typeof document !== 'undefined') {
    if (value === 'system') {
      delete document.documentElement.dataset.theme;
    } else {
      document.documentElement.dataset.theme = value;
    }
  }
});

export const accent = writable<Accent>(readAccent());

accent.subscribe((value) => {
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(ACCENT_KEY, value);
  }
  if (typeof document !== 'undefined') {
    document.documentElement.dataset.accent = value;
  }
});

export const customAccent = writable<string>(readCustomAccent());

customAccent.subscribe((value) => {
  const normalized = normalizeHex(value) ?? DEFAULT_CUSTOM_ACCENT;
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(CUSTOM_ACCENT_KEY, normalized);
  }
  if (typeof document !== 'undefined') {
    const [primary, secondary, tertiary] = customAccentTriplet(normalized);
    const style = document.documentElement.style;
    style.setProperty('--custom-accent-1', primary);
    style.setProperty('--custom-accent-2', secondary);
    style.setProperty('--custom-accent-3', tertiary);
  }
});

export function setCustomAccent(value: string): void {
  const normalized = normalizeHex(value);
  if (!normalized) return;
  customAccent.set(normalized);
  accent.set('custom');
}

export const customBackground = writable<string | null>(readCustomBackground());

customBackground.subscribe((value) => {
  if (typeof window !== 'undefined') {
    if (value) {
      window.localStorage.setItem(CUSTOM_BG_KEY, value);
    } else {
      window.localStorage.removeItem(CUSTOM_BG_KEY);
    }
  }
  applyCustomBackground(value);
});

export function setCustomBackground(value: string | null): void {
  customBackground.set(value ? normalizeHex(value) : null);
}

const storedAutoRefresh = readStorage(AUTO_REFRESH_KEY);
export const autoRefresh = writable<boolean>(storedAutoRefresh !== '0');

autoRefresh.subscribe((value) => {
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(AUTO_REFRESH_KEY, value ? '1' : '0');
  }
});

function normalizeCreditsMinutes(value: number): number {
  if (!Number.isFinite(value)) return 1;
  return Math.min(1440, Math.max(1, Math.round(value)));
}

function readCreditsRefreshMinutes(): number {
  const stored = readStorage(CREDITS_REFRESH_KEY);
  return stored === null ? 1 : normalizeCreditsMinutes(Number(stored));
}

export const creditsRefreshMinutes = writable<number>(readCreditsRefreshMinutes());

export function setCreditsRefreshMinutes(value: number): void {
  creditsRefreshMinutes.set(normalizeCreditsMinutes(value));
}

creditsRefreshMinutes.subscribe((value) => {
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(CREDITS_REFRESH_KEY, String(normalizeCreditsMinutes(value)));
  }
});

export const selectedModelId = writable<string | null>(readStorage(SELECTED_MODEL_KEY));

selectedModelId.subscribe((value) => {
  if (typeof window === 'undefined') return;
  if (value) {
    window.localStorage.setItem(SELECTED_MODEL_KEY, value);
  } else {
    window.localStorage.removeItem(SELECTED_MODEL_KEY);
  }
});

export const selectedPolicyId = writable<string | null>(readStorage(SELECTED_POLICY_KEY));

selectedPolicyId.subscribe((value) => {
  if (typeof window === 'undefined') return;
  if (value) {
    window.localStorage.setItem(SELECTED_POLICY_KEY, value);
  } else {
    window.localStorage.removeItem(SELECTED_POLICY_KEY);
  }
});

export const commandPaletteOpen = writable(false);
export const languageModalOpen = writable(false);

export interface Toast {
  id: number;
  kind: 'success' | 'error' | 'info';
  message: string;
}

export const toasts = writable<Toast[]>([]);
let nextToastId = 1;

export function dismissToast(id: number): void {
  toasts.update((items) => items.filter((item) => item.id !== id));
}

export function pushToast(message: string, kind: Toast['kind'] = 'info'): void {
  const id = nextToastId++;
  toasts.update((items) => [...items, { id, kind, message }]);
  if (typeof window !== 'undefined') {
    window.setTimeout(() => dismissToast(id), 4500);
  }
}

export function notifyKeyChanged(): void {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event('orwatch:key-changed'));
  }
}

export function getSelectedModelId(): string | null {
  return get(selectedModelId);
}

export function selectModel(modelId: string): void {
  selectedModelId.set(modelId);
}
