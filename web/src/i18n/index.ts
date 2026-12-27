import { derived, writable } from 'svelte/store';

import ar from './ar.json';
import de from './de.json';
import en from './en.json';
import es from './es.json';
import fr from './fr.json';
import hi from './hi.json';
import id from './id.json';
import it from './it.json';
import ja from './ja.json';
import ko from './ko.json';
import nl from './nl.json';
import pl from './pl.json';
import pt from './pt.json';
import ru from './ru.json';
import sv from './sv.json';
import th from './th.json';
import tr from './tr.json';
import vi from './vi.json';
import zhCN from './zh-CN.json';
import zhTW from './zh-TW.json';

export type Locale =
  | 'en'
  | 'de'
  | 'es'
  | 'fr'
  | 'it'
  | 'pt'
  | 'nl'
  | 'pl'
  | 'ru'
  | 'sv'
  | 'tr'
  | 'ar'
  | 'hi'
  | 'vi'
  | 'id'
  | 'th'
  | 'ja'
  | 'ko'
  | 'zh-CN'
  | 'zh-TW';

export interface LocaleInfo {
  code: Locale;
  label: string;
  nativeLabel: string;
  flag: string;
  short: string;
  dir?: 'ltr' | 'rtl';
}

type Dictionary = Record<string, string>;

const dictionaries: Record<Locale, Dictionary> = {
  en,
  de,
  es,
  fr,
  it,
  pt,
  nl,
  pl,
  ru,
  sv,
  tr,
  ar,
  hi,
  vi,
  id,
  th,
  ja,
  ko,
  'zh-CN': zhCN,
  'zh-TW': zhTW,
};
const STORAGE_KEY = 'orwatch.locale';

export const LOCALES: LocaleInfo[] = [
  { code: 'en', label: 'English', nativeLabel: 'English', flag: '🇬🇧', short: 'EN' },
  { code: 'de', label: 'German', nativeLabel: 'Deutsch', flag: '🇩🇪', short: 'DE' },
  { code: 'es', label: 'Spanish', nativeLabel: 'Español', flag: '🇪🇸', short: 'ES' },
  { code: 'fr', label: 'French', nativeLabel: 'Français', flag: '🇫🇷', short: 'FR' },
  { code: 'it', label: 'Italian', nativeLabel: 'Italiano', flag: '🇮🇹', short: 'IT' },
  { code: 'pt', label: 'Portuguese', nativeLabel: 'Português', flag: '🇵🇹', short: 'PT' },
  { code: 'nl', label: 'Dutch', nativeLabel: 'Nederlands', flag: '🇳🇱', short: 'NL' },
  { code: 'pl', label: 'Polish', nativeLabel: 'Polski', flag: '🇵🇱', short: 'PL' },
  { code: 'ru', label: 'Russian', nativeLabel: 'Русский', flag: '🇷🇺', short: 'RU' },
  { code: 'sv', label: 'Swedish', nativeLabel: 'Svenska', flag: '🇸🇪', short: 'SV' },
  { code: 'tr', label: 'Turkish', nativeLabel: 'Türkçe', flag: '🇹🇷', short: 'TR' },
  { code: 'ar', label: 'Arabic', nativeLabel: 'العربية', flag: '🇸🇦', short: 'AR', dir: 'rtl' },
  { code: 'hi', label: 'Hindi', nativeLabel: 'हिन्दी', flag: '🇮🇳', short: 'HI' },
  { code: 'vi', label: 'Vietnamese', nativeLabel: 'Tiếng Việt', flag: '🇻🇳', short: 'VI' },
  { code: 'id', label: 'Indonesian', nativeLabel: 'Bahasa Indonesia', flag: '🇮🇩', short: 'ID' },
  { code: 'th', label: 'Thai', nativeLabel: 'ไทย', flag: '🇹🇭', short: 'TH' },
  { code: 'ja', label: 'Japanese', nativeLabel: '日本語', flag: '🇯🇵', short: 'JA' },
  { code: 'ko', label: 'Korean', nativeLabel: '한국어', flag: '🇰🇷', short: 'KO' },
  {
    code: 'zh-CN',
    label: 'Chinese (Simplified)',
    nativeLabel: '简体中文',
    flag: '🇨🇳',
    short: 'ZH',
  },
  {
    code: 'zh-TW',
    label: 'Chinese (Traditional)',
    nativeLabel: '繁體中文',
    flag: '🇹🇼',
    short: 'ZH',
  },
];

const LOCALE_MAP = new Map(LOCALES.map((item) => [item.code, item]));

export function localeInfo(code: Locale): LocaleInfo {
  return LOCALE_MAP.get(code) ?? LOCALES[0];
}

function matchLocale(tag: string): Locale | null {
  const normalized = tag.trim().toLowerCase();
  if (!normalized) return null;
  if (
    normalized === 'zh' ||
    normalized.startsWith('zh-cn') ||
    normalized.startsWith('zh-sg') ||
    normalized.startsWith('zh-hans')
  ) {
    return 'zh-CN';
  }
  if (
    normalized.startsWith('zh-tw') ||
    normalized.startsWith('zh-hk') ||
    normalized.startsWith('zh-mo') ||
    normalized.startsWith('zh-hant')
  ) {
    return 'zh-TW';
  }
  for (const item of LOCALES) {
    const code = item.code.toLowerCase();
    if (normalized === code || normalized.startsWith(`${code}-`)) return item.code;
  }
  return null;
}

function detectLocale(): Locale {
  if (typeof window === 'undefined') return 'en';
  const stored = window.localStorage.getItem(STORAGE_KEY);
  if (stored && LOCALE_MAP.has(stored as Locale)) return stored as Locale;
  const candidates =
    window.navigator.languages && window.navigator.languages.length > 0
      ? window.navigator.languages
      : [window.navigator.language];
  for (const candidate of candidates) {
    const match = matchLocale(candidate);
    if (match) return match;
  }
  return 'en';
}

export const locale = writable<Locale>(detectLocale());

locale.subscribe((value) => {
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(STORAGE_KEY, value);
    document.documentElement.lang = value;
    document.documentElement.dir = localeInfo(value).dir ?? 'ltr';
  }
});

export function setLocale(value: Locale): void {
  locale.set(value);
}

export function translate(
  lang: Locale,
  key: string,
  params?: Record<string, string | number>,
): string {
  const dictionary = dictionaries[lang] ?? dictionaries.en;
  let text = dictionary[key] ?? dictionaries.en[key] ?? key;
  if (params) {
    for (const [name, value] of Object.entries(params)) {
      text = text.replaceAll(`{${name}}`, String(value));
    }
  }
  return text;
}

export const t = derived(locale, ($locale) => {
  return (key: string, params?: Record<string, string | number>) =>
    translate($locale, key, params);
});
