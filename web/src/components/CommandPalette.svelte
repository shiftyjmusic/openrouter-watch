<script lang="ts">

  import { t } from '../i18n';
  import { searchModels, type ModelSummary } from '../lib/api';
  import { errorMessageKey } from '../lib/errors';
  import { formatPrice } from '../lib/format';
  import { quickstarts, toggleQuickstart } from '../lib/quickstarts';
  import { commandPaletteOpen, selectModel } from '../lib/stores';
  import Icon from './Icon.svelte';
  import ModalityBadge from './ModalityBadge.svelte';
  import Modal from './Modal.svelte';

  let query = $state('');
  let results = $state<ModelSummary[]>([]);
  let total = $state(0);
  let loading = $state(false);
  let errorKey = $state('');
  let activeIndex = $state(0);
  let inputEl = $state<HTMLInputElement | null>(null);
  let togglingId = $state<string | null>(null);
  let requestToken = 0;
  let debounceTimer: number | undefined;

  let quickstartIds = $derived(
    new Set(($quickstarts?.items ?? []).map((item) => item.modelId)),
  );

  async function handleQuickToggle(item: ModelSummary): Promise<void> {
    togglingId = item.id;
    await toggleQuickstart(item.id, item.name);
    togglingId = null;
  }

  $effect(() => {
    if (!$commandPaletteOpen) return;
    query = '';
    activeIndex = 0;
    void runSearch('');
  });

  async function runSearch(value: string): Promise<void> {
    const token = ++requestToken;
    loading = true;
    errorKey = '';
    try {
      const response = await searchModels(value, 30);
      if (token !== requestToken) return;
      results = response.items;
      total = response.total;
      activeIndex = 0;
    } catch (err) {
      if (token !== requestToken) return;
      results = [];
      total = 0;
      errorKey = errorMessageKey(err);
    } finally {
      if (token === requestToken) loading = false;
    }
  }

  function onInput(event: Event): void {
    const target = event.currentTarget as HTMLInputElement;
    query = target.value;
    if (debounceTimer) window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(() => void runSearch(query), 180);
  }

  function choose(item: ModelSummary): void {
    selectModel(item.id);
    commandPaletteOpen.set(false);
    if (window.location.hash !== '#/analyze') {
      window.location.hash = '#/analyze';
    }
  }

  function onKeydown(event: KeyboardEvent): void {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      if (results.length) activeIndex = (activeIndex + 1) % results.length;
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      if (results.length) activeIndex = (activeIndex - 1 + results.length) % results.length;
    } else if (event.key === 'Enter') {
      const selected = results[activeIndex];
      if (selected) {
        event.preventDefault();
        choose(selected);
      }
    }
  }

  function close(): void {
    commandPaletteOpen.set(false);
  }
</script>

<Modal open={$commandPaletteOpen} title={$t('search.title')} onclose={close} size="xl">
  <div class="palette">
    <div class="palette-input-wrap">
      <Icon name="search" size={17} />
      <input
        bind:this={inputEl}
        data-autofocus
        class="palette-input"
        type="text"
        value={query}
        placeholder={$t('search.placeholder')}
        aria-label={$t('search.placeholder')}
        autocomplete="off"
        spellcheck="false"
        oninput={onInput}
        onkeydown={onKeydown}
      />
      <kbd class="kbd">Esc</kbd>
    </div>

    <div class="palette-results" role="list" aria-label={$t('search.title')}>
      {#if loading && results.length === 0}
        <div class="palette-state">{$t('common.loading')}</div>
      {:else if errorKey}
        <div class="palette-state error">{$t(errorKey)}</div>
      {:else if results.length === 0}
        <div class="palette-state">{$t('search.noResults')}</div>
      {:else}
        <div class="palette-meta">
          {#if query.trim()}
            {$t('search.resultsSummary', { shown: results.length, total })}
          {:else}
            {$t('search.recent')}
          {/if}
        </div>
        {#each results as item, index (item.id)}
          <div
            class={{ 'palette-item': true, active: index === activeIndex }}
            role="listitem"
          >
            <button
              type="button"
              class="palette-select"
              onmouseenter={() => (activeIndex = index)}
              onclick={() => choose(item)}
            >
              <span class="palette-item-main">
                <span class="palette-item-name">{item.name}</span>
                <span class="palette-item-id mono">{item.id}</span>
              </span>
              <span class="palette-item-side">
                <ModalityBadge
                  input={item.input_modalities}
                  output={item.output_modalities}
                />
                {#if item.display_price !== null}
                  <span class="palette-price">
                    {formatPrice(item.display_price, item.display_unit)}
                  </span>
                {/if}
              </span>
            </button>
            <button
              type="button"
              class={{ 'quick-toggle-btn': true, active: quickstartIds.has(item.id) }}
              disabled={togglingId === item.id}
              aria-label={quickstartIds.has(item.id)
                ? $t('quickstarts.removeAria', { model: item.name })
                : $t('quickstarts.addAria', { model: item.name })}
              onclick={() => void handleQuickToggle(item)}
            >
              <Icon name={quickstartIds.has(item.id) ? 'x' : 'plus'} size={12} />
              {quickstartIds.has(item.id)
                ? $t('quickstarts.removeButton')
                : $t('quickstarts.addButton')}
            </button>
          </div>
        {/each}
      {/if}
    </div>
  </div>
</Modal>
