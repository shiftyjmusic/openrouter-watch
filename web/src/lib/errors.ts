import { get } from 'svelte/store';

import { t } from '../i18n';
import { ApiError } from './api';

export function errorMessageKey(error: unknown): string {
  if (error instanceof ApiError) {
    const key = `errors.${error.code}`;
    const translated = get(t)(key);
    if (translated !== key) return key;
    return 'errors.generic';
  }
  return 'errors.generic';
}

export function errorMessage(error: unknown): string {
  const tr = get(t);
  if (error instanceof ApiError) {
    const key = `errors.${error.code}`;
    const translated = tr(key);
    if (translated !== key) return translated;
    return error.message || tr('errors.generic');
  }
  if (error instanceof Error && error.message) return error.message;
  return tr('errors.generic');
}

export function errorCode(error: unknown): string {
  return error instanceof ApiError ? error.code : 'generic';
}
