import { get, writable } from 'svelte/store';

import { t } from '../i18n';
import {
  getQuickstarts,
  resetQuickstarts,
  setQuickstarts,
  type QuickstartItem,
  type QuickstartsResponse,
} from './api';
import { errorMessageKey } from './errors';
import { pushToast } from './stores';

export const quickstarts = writable<QuickstartsResponse | null>(null);
export const quickstartsErrorKey = writable('');

export async function refreshQuickstarts(): Promise<QuickstartsResponse | null> {
  try {
    const response = await getQuickstarts();
    quickstarts.set(response);
    quickstartsErrorKey.set('');
    return response;
  } catch (err) {
    quickstartsErrorKey.set(errorMessageKey(err));
    return get(quickstarts);
  }
}

export async function saveQuickstarts(items: QuickstartItem[]): Promise<QuickstartsResponse> {
  const response = await setQuickstarts(items);
  quickstarts.set(response);
  quickstartsErrorKey.set('');
  return response;
}

export async function resetQuickstartsList(): Promise<QuickstartsResponse> {
  const response = await resetQuickstarts();
  quickstarts.set(response);
  quickstartsErrorKey.set('');
  return response;
}

export function isQuickstart(modelId: string): boolean {
  return (get(quickstarts)?.items ?? []).some((item) => item.modelId === modelId);
}

export async function toggleQuickstart(
  modelId: string,
  displayName: string,
): Promise<'added' | 'removed' | 'error'> {
  try {
    let current = get(quickstarts);
    if (!current) {
      current = await refreshQuickstarts();
    }
    if (!current) {
      throw new Error('Quickstarts could not be loaded.');
    }
    const exists = current.items.some((item) => item.modelId === modelId);
    const items: QuickstartItem[] = exists
      ? current.items.filter((item) => item.modelId !== modelId)
      : [...current.items, { modelId, label: displayName || modelId }];
    await saveQuickstarts(items);
    pushToast(
      get(t)(exists ? 'quickstarts.removedToast' : 'quickstarts.addedToast'),
      'success',
    );
    return exists ? 'removed' : 'added';
  } catch (err) {
    pushToast(get(t)(errorMessageKey(err)), 'error');
    return 'error';
  }
}
