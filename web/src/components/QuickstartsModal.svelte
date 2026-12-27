<script lang="ts">
  import { get } from 'svelte/store';

  import { t } from '../i18n';
  import { searchModels, type ModelSummary, type QuickstartItem } from '../lib/api';
  import { errorMessageKey } from '../lib/errors';
  import {
    quickstarts as quickstartsStore,
    refreshQuickstarts,
    resetQuickstartsList,
    saveQuickstarts,
  } from '../lib/quickstarts';
  import { pushToast } from '../lib/stores';
  import HelpTip from './HelpTip.svelte';
  import Icon from './Icon.svelte';
  import ModalityBadge from './ModalityBadge.svelte';
  import Modal from './Modal.svelte';

  let { open, onclose }: { open: boolean; onclose: () => void } = $props();

  let items = $state<QuickstartItem[]>([]);
  let saving = $state(false);
  let resetting = $state(false);
  let errorKey = $state('');
  let addQuery = $state('');
  let addResults = $state<ModelSummary[]>([]);
  let addLoading = $state(false);
  let addErrorKey = $state('');
  let addToken = 0;
  let addTimer: number | undefined;

  $effect(() => {
    if (!open) return;
    items = (get(quickstartsStore)?.items ?? []).map((item) => ({ ...item }));
    errorKey = '';
    addQuery = '';
    addResults = [];
    addErrorKey = '';
    if (!get(quickstartsStore)) {
      void refreshQuickstarts().then((response) => {
        items = (response?.items ?? []).map((item) => ({ ...item }));
      });
    }
  });

  async function runAddSearch(value: string): Promise<void> {
    const trimmed = value.trim();
    if (!trimmed) {
      addResults = [];
      addErrorKey = '';
      addLoading = false;
      return;
    }
    const token = ++addToken;
    addLoading = true;
    addErrorKey = '';
    try {
      const response = await searchModels(trimmed, 8);
      if (token !== addToken) return;
      addResults = response.items;
    } catch (err) {
      if (token !== addToken) return;
      addResults = [];
      addErrorKey = errorMessageKey(err);
    } finally {
      if (token === addToken) addLoading = false;
    }
  }

  function onAddInput(event: Event): void {
    addQuery = (event.currentTarget as HTMLInputElement).value;
    if (addTimer) window.clearTimeout(addTimer);
    addTimer = window.setTimeout(() => void runAddSearch(addQuery), 180);
  }

  function addModel(item: ModelSummary): void {
    if (items.some((existing) => existing.modelId === item.id)) {
      pushToast(get(t)('quickstarts.alreadyAdded'), 'info');
      return;
    }
    items = [...items, { modelId: item.id, label: item.name }];
    addQuery = '';
    addResults = [];
  }

  function addCustomId(): void {
    const id = addQuery.trim();
    if (!id) return;
    if (items.some((existing) => existing.modelId === id)) {
      pushToast(get(t)('quickstarts.alreadyAdded'), 'info');
      return;
    }
    items = [...items, { modelId: id, label: id }];
    addQuery = '';
    addResults = [];
  }

  function removeItem(index: number): void {
    items = items.filter((_, i) => i !== index);
  }

  function moveItem(index: number, direction: -1 | 1): void {
    const next = index + direction;
    if (next < 0 || next >= items.length) return;
    const copy = [...items];
    const [entry] = copy.splice(index, 1);
    copy.splice(next, 0, entry);
    items = copy;
  }

  function updateLabel(index: number, value: string): void {
    items = items.map((item, i) =>
      i === index ? { ...item, label: value } : item,
    );
  }

  async function save(): Promise<void> {
    saving = true;
    errorKey = '';
    try {
      await saveQuickstarts(items);
      pushToast(get(t)('quickstarts.saved'), 'success');
      onclose();
    } catch (err) {
      errorKey = errorMessageKey(err);
    } finally {
      saving = false;
    }
  }

  async function reset(): Promise<void> {
    resetting = true;
    errorKey = '';
    try {
      await resetQuickstartsList();
      pushToast(get(t)('quickstarts.resetToast'), 'success');
      onclose();
    } catch (err) {
      errorKey = errorMessageKey(err);
    } finally {
      resetting = false;
    }
  }
</script>

<Modal open={open} title={$t('quickstarts.title')} onclose={onclose} size="lg">
  <div class="stack">
    <p class="muted small">
      {$t('quickstarts.description')}
      <HelpTip text={$t('quickstarts.help')} />
    </p>

    {#if errorKey}
      <div class="alert alert-error" role="alert">{$t(errorKey)}</div>
    {/if}

    <section class="stack-sm">
      <div class="section-row">
        <h3 class="section-label">{$t('quickstarts.current')}</h3>
        <span class="muted small">{$t('quickstarts.count', { count: items.length })}</span>
      </div>
      {#if items.length === 0}
        <div class="empty-inline">{$t('quickstarts.empty')}</div>
      {:else}
        <ul class="quickstart-edit-list">
          {#each items as item, index (item.modelId)}
            <li class="quickstart-edit-row">
              <span class="quickstart-index">{index + 1}</span>
              <div class="quickstart-edit-main">
                <span class="mono quickstart-edit-id">{item.modelId}</span>
                <input
                  class="input input-sm"
                  type="text"
                  value={item.label ?? ''}
                  placeholder={$t('quickstarts.labelPlaceholder')}
                  aria-label={$t('quickstarts.labelAria', { model: item.modelId })}
                  oninput={(event) => updateLabel(index, event.currentTarget.value)}
                />
              </div>
              <div class="quickstart-edit-actions">
                <button
                  type="button"
                  class="icon-btn"
                  aria-label={$t('quickstarts.moveUp')}
                  disabled={index === 0}
                  onclick={() => moveItem(index, -1)}
                >
                  <Icon name="chevron-up" size={15} />
                </button>
                <button
                  type="button"
                  class="icon-btn"
                  aria-label={$t('quickstarts.moveDown')}
                  disabled={index === items.length - 1}
                  onclick={() => moveItem(index, 1)}
                >
                  <Icon name="chevron-down" size={15} />
                </button>
                <button
                  type="button"
                  class="icon-btn danger"
                  aria-label={$t('quickstarts.remove', { model: item.modelId })}
                  onclick={() => removeItem(index)}
                >
                  <Icon name="trash" size={15} />
                </button>
              </div>
            </li>
          {/each}
        </ul>
      {/if}
    </section>

    <section class="stack-sm">
      <h3 class="section-label">{$t('quickstarts.addTitle')}</h3>
      <div class="palette-input-wrap">
        <Icon name="search" size={16} />
        <input
          class="palette-input"
          type="text"
          value={addQuery}
          placeholder={$t('quickstarts.addPlaceholder')}
          aria-label={$t('quickstarts.addPlaceholder')}
          autocomplete="off"
          spellcheck="false"
          oninput={onAddInput}
        />
      </div>
      {#if addLoading}
        <div class="muted small">{$t('common.loading')}</div>
      {:else if addErrorKey}
        <div class="alert alert-error">{$t(addErrorKey)}</div>
      {:else if addQuery.trim() && addResults.length === 0}
        <button type="button" class="btn btn-secondary btn-sm" onclick={addCustomId}>
          <Icon name="plus" size={14} />
          {$t('quickstarts.addCustom', { id: addQuery.trim() })}
        </button>
      {:else if addResults.length > 0}
        <ul class="quickstart-result-list">
          {#each addResults as result (result.id)}
            <li>
              <button
                type="button"
                class="quickstart-result"
                onclick={() => addModel(result)}
                disabled={items.some((item) => item.modelId === result.id)}
              >
                <span class="quickstart-result-main">
                  <span class="quickstart-result-name">{result.name}</span>
                  <span class="mono muted small">{result.id}</span>
                  <ModalityBadge
                    input={result.input_modalities}
                    output={result.output_modalities}
                  />
                </span>
                <Icon name={items.some((item) => item.modelId === result.id) ? 'check' : 'plus'} size={15} />
              </button>
            </li>
          {/each}
        </ul>
      {/if}
    </section>
  </div>

  {#snippet footer()}
    <button
      type="button"
      class="btn btn-ghost"
      disabled={saving || resetting}
      onclick={() => void reset()}
    >
      {$t('quickstarts.reset')}
    </button>
    <span class="spacer"></span>
    <button type="button" class="btn btn-secondary" onclick={onclose}>
      {$t('common.cancel')}
    </button>
    <button
      type="button"
      class="btn btn-primary"
      disabled={saving || resetting}
      onclick={() => void save()}
    >
      {saving ? $t('common.saving') : $t('common.save')}
    </button>
  {/snippet}
</Modal>
