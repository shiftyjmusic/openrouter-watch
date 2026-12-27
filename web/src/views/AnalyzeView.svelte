<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { get } from 'svelte/store';

  import ApplyGuardrailModal from '../components/ApplyGuardrailModal.svelte';
  import HelpTip from '../components/HelpTip.svelte';
  import Icon from '../components/Icon.svelte';
  import ModalityBadge from '../components/ModalityBadge.svelte';
  import PolicyModal from '../components/PolicyModal.svelte';
  import QuickstartsModal from '../components/QuickstartsModal.svelte';
  import WorkloadChart from '../components/WorkloadChart.svelte';
  import { t } from '../i18n';
  import {
    analyzeModel,
    type ApplyPolicyResult,
    type ProviderAnalysis,
    type ProviderRef,
    type ProviderRow,
    type ValueLeader,
  } from '../lib/api';
  import { errorMessage, errorMessageKey } from '../lib/errors';
  import {
    formatContext,
    formatDateTime,
    formatLatency,
    formatPercentRatio,
    formatPrice,
    formatThroughput,
    formatTime,
    formatUptime,
  } from '../lib/format';
  import { getCachedAnalysis, setCachedAnalysis } from '../lib/analysisCache';
  import {
    loadPolicyOverview,
    policyError,
    policyLoading,
    policyOverview,
    removeCachedPolicy,
  } from '../lib/policyData';
  import { isUnknownPrecision, quantizationClass, tierClass } from '../lib/providerTags';
  import { DATA_REFRESH_INTERVAL_MS } from '../lib/refresh';
  import {
    quickstarts,
    quickstartsErrorKey,
    refreshQuickstarts,
    toggleQuickstart,
  } from '../lib/quickstarts';
  import {
    autoRefresh,
    commandPaletteOpen,
    pushToast,
    selectModel,
    selectedModelId,
    selectedPolicyId,
  } from '../lib/stores';

  type SortKey =
    | 'provider'
    | 'effective_input'
    | 'effective_output'
    | 'cache_hit'
    | 'list_input'
    | 'list_output'
    | 'throughput'
    | 'latency'
    | 'uptime'
    | 'change';

  interface PerformanceLeader {
    row: ProviderRow;
    value: number;
  }

  function initialAnalysis(): ProviderAnalysis | null {
    const modelId = get(selectedModelId);
    return modelId ? (getCachedAnalysis(modelId) ?? null) : null;
  }

  let analysis = $state<ProviderAnalysis | null>(initialAnalysis());
  let loading = $state(Boolean(get(selectedModelId)) && !getCachedAnalysis(get(selectedModelId) ?? ''));
  let refreshing = $state(false);
  let switchingModel = $state(false);
  let loadError = $state<unknown>(null);
  let lastUpdated = $state<number | null>(null);
  let analysisRequest = 0;
  let refreshHighlight = $state(false);
  let refreshHighlightTimer: number | undefined;
  let highlightedRowKey = $state<string | null>(null);
  let rowHighlightTimer: number | undefined;

  let quickstartsModalOpen = $state(false);
  let addingQuickstart = $state(false);

  let selectedProviders = $state<string[]>([]);
  let applyGuardrailModalOpen = $state(false);
  let policyModalOpen = $state(false);
  let policyModalMode = $state<'existing' | 'new' | null>(null);
  let policyModalPolicyId = $state<string | null>(null);
  let policyModalProviders = $state<string[]>([]);
  let policyModalSync = $state(false);
  let onlyPolicyProviders = $state(false);
  let sortKey = $state<SortKey>('effective_input');
  let sortDir = $state<'asc' | 'desc'>('asc');

  let autoTimer: number | undefined;

  let activePolicy = $derived(
    $policyOverview?.policies.find((policy) => policy.id === $selectedPolicyId) ?? null,
  );
  let allowedByPolicy = $derived(new Set(activePolicy?.allowed_providers ?? []));
  let loadErrorKey = $derived(loadError ? errorMessageKey(loadError) : '');
  let policyErrorKey = $derived($policyError ? errorMessageKey($policyError) : '');
  let analysisUnit = $derived.by(() => {
    const unit = analysis?.providers.find((row) => row.pricing.unit)?.pricing.unit;
    return unit ?? '/M tokens';
  });
  let availableProviders = $derived.by(() => {
    const providers = analysis?.providers.map((row) => row.provider_slug) ?? [];
    return [...new Set(providers.filter(Boolean))].sort();
  });
  let showAddQuickstart = $derived.by(() => {
    if (!analysis || !$quickstarts || switchingModel) return false;
    const ids = new Set($quickstarts.items.map((item) => item.modelId));
    return !ids.has(analysis.model.id) && !($selectedModelId && ids.has($selectedModelId));
  });
  let providerEndpointCounts = $derived.by(() => {
    const counts = new Map<string, number>();
    for (const row of analysis?.providers ?? []) {
      counts.set(row.provider_slug, (counts.get(row.provider_slug) ?? 0) + 1);
    }
    return counts;
  });
  let valueLeaders = $derived(analysis?.summary.value_leaders ?? []);

  function providerEndpointCount(slug: string): number {
    return providerEndpointCounts.get(slug) ?? 1;
  }

  function bestProvider(
    providers: ProviderRow[],
    valueOf: (row: ProviderRow) => number | null,
    isBetter: (candidate: number, current: number) => boolean,
  ): PerformanceLeader | null {
    let best: PerformanceLeader | null = null;
    for (const row of providers) {
      const value = valueOf(row);
      if (value === null || Number.isNaN(value)) continue;
      if (!best || isBetter(value, best.value)) best = { row, value };
    }
    return best;
  }

  let performanceLeaders = $derived.by(() => {
    const providers = analysis?.providers ?? [];
    return {
      throughput: bestProvider(
        providers,
        (row) => row.performance.throughput,
        (candidate, current) => candidate > current,
      ),
      latency: bestProvider(
        providers,
        (row) => row.performance.latency,
        (candidate, current) => candidate < current,
      ),
      uptime: bestProvider(
        providers,
        (row) => row.uptime.last_30m,
        (candidate, current) => candidate > current,
      ),
    };
  });

  let sortedRows = $derived.by(() => {
    if (!analysis) return [];
    let rows = analysis.providers.slice();
    if (onlyPolicyProviders && activePolicy) {
      rows = rows.filter((row) => activePolicy.allowed_providers.includes(row.provider_slug));
    }
    const dir = sortDir === 'asc' ? 1 : -1;
    const rowValue = (row: ProviderRow): number | string | null => {
      switch (sortKey) {
        case 'provider':
          return row.provider_name.toLowerCase();
        case 'effective_input':
          return row.effective?.input ?? null;
        case 'effective_output':
          return row.effective?.output ?? null;
        case 'cache_hit':
          return row.effective?.cache_hit_rate ?? null;
        case 'list_input':
          return row.pricing.input;
        case 'list_output':
          return row.pricing.output;
        case 'throughput':
          return row.performance.throughput;
        case 'latency':
          return row.performance.latency;
        case 'uptime':
          return row.uptime.last_30m;
        case 'change':
          return row.last_price_change ? Date.parse(row.last_price_change.at) : null;
        default:
          return null;
      }
    };
    return rows.sort((a, b) => {
      const av = rowValue(a);
      const bv = rowValue(b);
      if (av === null && bv === null) return 0;
      if (av === null) return 1;
      if (bv === null) return -1;
      if (typeof av === 'string' || typeof bv === 'string') {
        return String(av).localeCompare(String(bv)) * dir;
      }
      return (av - bv) * dir;
    });
  });

  function clearAnalysis(): void {
    analysis = null;
    loading = false;
    refreshing = false;
    switchingModel = false;
    loadError = null;
    lastUpdated = null;
    selectedProviders = [];
    applyGuardrailModalOpen = false;
    policyModalOpen = false;
  }

  async function loadAnalysis(
    modelId: string,
    force: boolean,
    notify = false,
  ): Promise<void> {
    if (!modelId) {
      clearAnalysis();
      return;
    }
    const token = ++analysisRequest;
    const isDifferentModel = (analysis?.model.id ?? null) !== modelId;
    const cached = !force ? getCachedAnalysis(modelId) : undefined;
    if (isDifferentModel) {
      selectedProviders = [];
      applyGuardrailModalOpen = false;
      policyModalOpen = false;
      loadError = null;
      lastUpdated = null;
      refreshing = false;
      if (cached) {
        analysis = cached;
        lastUpdated = Date.now();
        loading = false;
        switchingModel = false;
      } else if (analysis) {
        // Keep the previous model visible while the next one loads instead of flashing a skeleton.
        loading = true;
        switchingModel = true;
      } else {
        loading = true;
        switchingModel = false;
      }
    } else if (force) {
      refreshing = true;
    } else if (!analysis) {
      if (cached) {
        analysis = cached;
        lastUpdated = Date.now();
        loading = false;
      } else {
        loading = true;
      }
    }
    try {
      const result = await analyzeModel(modelId, force);
      if (token !== analysisRequest) return;
      analysis = result;
      setCachedAnalysis(modelId, result);
      loadError = null;
      lastUpdated = Date.now();
      switchingModel = false;
      const validSlugs = new Set(result.providers.map((row) => row.provider_slug));
      selectedProviders = selectedProviders.filter((slug) => validSlugs.has(slug));
      if (notify) {
        pushToast(get(t)('analyze.refreshedToast'), 'success');
        refreshHighlight = true;
        if (refreshHighlightTimer) window.clearTimeout(refreshHighlightTimer);
        refreshHighlightTimer = window.setTimeout(() => {
          refreshHighlight = false;
        }, 1000);
      }
    } catch (err) {
      if (token !== analysisRequest) return;
      if (analysis && analysis.model.id === modelId) {
        pushToast(errorMessage(err), 'error');
      } else {
        analysis = null;
        loadError = err;
      }
    } finally {
      if (token === analysisRequest) {
        loading = false;
        refreshing = false;
        switchingModel = false;
      }
    }
  }

  $effect(() => {
    const overview = $policyOverview;
    if (!overview) return;
    const current = $selectedPolicyId;
    const ids = new Set(overview.policies.map((policy) => policy.id));
    if (current && !ids.has(current)) {
      selectedPolicyId.set(overview.policies[0]?.id ?? null);
    } else if (!current && overview.policies.length > 0) {
      selectedPolicyId.set(overview.policies[0].id);
    }
  });

  onMount(() => {
    const unsubscribeModel = selectedModelId.subscribe((modelId) => {
      if (modelId) {
        void loadAnalysis(modelId, false);
      } else {
        clearAnalysis();
      }
    });
    const unsubscribeAuto = autoRefresh.subscribe((enabled) => {
      if (autoTimer) {
        window.clearInterval(autoTimer);
        autoTimer = undefined;
      }
      if (enabled) {
        autoTimer = window.setInterval(
          () => {
            const modelId = get(selectedModelId);
            if (modelId) void loadAnalysis(modelId, true);
          },
          DATA_REFRESH_INTERVAL_MS,
        );
      }
    });
    void refreshQuickstarts();
    void loadPolicyOverview();
    const onKeyChanged = (): void => {
      void loadPolicyOverview({ force: true });
    };
    window.addEventListener('orwatch:key-changed', onKeyChanged);
    return () => {
      unsubscribeModel();
      unsubscribeAuto();
      if (autoTimer) window.clearInterval(autoTimer);
      if (refreshHighlightTimer) window.clearTimeout(refreshHighlightTimer);
      if (rowHighlightTimer) window.clearTimeout(rowHighlightTimer);
      window.removeEventListener('orwatch:key-changed', onKeyChanged);
    };
  });

  function manualRefresh(): void {
    const modelId = get(selectedModelId);
    if (modelId) void loadAnalysis(modelId, true, true);
  }

  function chooseQuickstart(modelId: string): void {
    if (get(selectedModelId) === modelId) {
      void loadAnalysis(modelId, true);
    } else {
      selectModel(modelId);
    }
  }

  function removeQuickstart(modelId: string, label: string): void {
    void toggleQuickstart(modelId, label);
  }

  async function addCurrentQuickstart(): Promise<void> {
    if (!analysis || addingQuickstart) return;
    addingQuickstart = true;
    try {
      await toggleQuickstart(analysis.model.id, analysis.model.name);
    } finally {
      addingQuickstart = false;
    }
  }

  function toggleProvider(slug: string): void {
    selectedProviders = selectedProviders.includes(slug)
      ? selectedProviders.filter((item) => item !== slug)
      : [...selectedProviders, slug];
  }

  function clearSelection(): void {
    selectedProviders = [];
  }

  function isSelected(row: ProviderRow): boolean {
    return selectedProviders.includes(row.provider_slug);
  }

  function isAllowed(row: ProviderRow): boolean {
    return allowedByPolicy.has(row.provider_slug);
  }

  function matchesProviderRef(
    row: ProviderRow,
    ref: ProviderRef | null | undefined,
    effectiveValue: number | null | undefined,
  ): boolean {
    if (!ref) return false;
    if (ref.endpoint_id && row.endpoint_id) return ref.endpoint_id === row.endpoint_id;
    return (
      ref.provider_name === row.provider_name &&
      ref.endpoint_tag === row.endpoint_tag &&
      ref.value === effectiveValue
    );
  }

  function isCheapestInputRow(row: ProviderRow): boolean {
    return matchesProviderRef(row, analysis?.summary.cheapest_input, row.effective?.input);
  }

  function isCheapestOutputRow(row: ProviderRow): boolean {
    return matchesProviderRef(row, analysis?.summary.cheapest_output, row.effective?.output);
  }

  function valueLeaderFor(row: ProviderRow): ValueLeader | null {
    return (
      valueLeaders.find((leader) => {
        if (leader.endpoint_id && row.endpoint_id) return leader.endpoint_id === row.endpoint_id;
        return (
          leader.provider_slug === row.provider_slug &&
          leader.endpoint_tag === row.endpoint_tag &&
          leader.provider_name === row.provider_name
        );
      }) ?? null
    );
  }

  function valueRank(row: ProviderRow): number | null {
    return valueLeaderFor(row)?.rank ?? null;
  }

  function rowKey(row: ProviderRow): string {
    return `${row.endpoint_tag}|${row.provider_name}|${row.endpoint_id ?? ''}`;
  }

  function findRowForRef(ref: ProviderRef | null | undefined): ProviderRow | null {
    if (!ref || !analysis) return null;
    if (ref.endpoint_id) {
      const byId = analysis.providers.find((row) => row.endpoint_id === ref.endpoint_id);
      if (byId) return byId;
    }
    return (
      analysis.providers.find(
        (row) =>
          row.endpoint_tag === ref.endpoint_tag && row.provider_name === ref.provider_name,
      ) ?? null
    );
  }

  function findRowForValueLeader(leader: ValueLeader): ProviderRow | null {
    if (!analysis) return null;
    if (leader.endpoint_id) {
      const byId = analysis.providers.find((row) => row.endpoint_id === leader.endpoint_id);
      if (byId) return byId;
    }
    return (
      analysis.providers.find(
        (row) =>
          row.provider_slug === leader.provider_slug &&
          row.endpoint_tag === leader.endpoint_tag &&
          row.provider_name === leader.provider_name,
      ) ?? null
    );
  }

  function findRenderedRow(key: string): HTMLTableRowElement | null {
    return (
      Array.from(
        document.querySelectorAll<HTMLTableRowElement>('table.provider-table tbody tr'),
      ).find((row) => row.dataset.rowKey === key) ?? null
    );
  }

  async function jumpToProviderRow(row: ProviderRow): Promise<void> {
    const key = rowKey(row);
    let target = findRenderedRow(key);
    if (!target && onlyPolicyProviders) {
      onlyPolicyProviders = false;
      await tick();
      target = findRenderedRow(key);
    }
    if (!target) return;
    target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    highlightedRowKey = key;
    if (rowHighlightTimer) window.clearTimeout(rowHighlightTimer);
    rowHighlightTimer = window.setTimeout(() => {
      if (highlightedRowKey === key) highlightedRowKey = null;
    }, 1600);
  }

  function jumpToProviderRef(ref: ProviderRef | null | undefined): void {
    const row = findRowForRef(ref);
    if (row) void jumpToProviderRow(row);
  }

  function jumpToCheapestInput(): void {
    jumpToProviderRef(analysis?.summary.cheapest_input);
  }

  function jumpToCheapestOutput(): void {
    jumpToProviderRef(analysis?.summary.cheapest_output);
  }

  function jumpToValueLeader(leader: ValueLeader): void {
    const row = findRowForValueLeader(leader);
    if (row) void jumpToProviderRow(row);
  }

  function jumpToRow(row: ProviderRow): void {
    void jumpToProviderRow(row);
  }

  function jumpToPerformanceLeader(leader: PerformanceLeader | null): void {
    if (leader) void jumpToProviderRow(leader.row);
  }

  function refUnit(ref: ProviderRef | null): string {
    if (!ref) return analysisUnit;
    const match = analysis?.providers.find((row) =>
      ref.endpoint_id && row.endpoint_id
        ? row.endpoint_id === ref.endpoint_id
        : row.provider_name === ref.provider_name,
    );
    return match?.pricing.unit ?? analysisUnit;
  }

  function selectPolicy(event: Event): void {
    const value = (event.currentTarget as HTMLSelectElement).value;
    selectedPolicyId.set(value || null);
  }

  function openApplyGuardrail(): void {
    applyGuardrailModalOpen = true;
  }

  function openNewGuardrail(): void {
    policyModalMode = 'new';
    policyModalPolicyId = null;
    policyModalProviders = [];
    policyModalSync = false;
    policyModalOpen = true;
  }

  function openEditGuardrail(): void {
    if (!activePolicy) return;
    policyModalMode = 'existing';
    policyModalPolicyId = activePolicy.id;
    policyModalProviders = activePolicy.allowed_providers;
    policyModalSync = true;
    policyModalOpen = true;
  }

  function handlePolicyApplied(result: ApplyPolicyResult): void {
    selectedPolicyId.set(result.policy.id);
    selectedProviders = [];
    applyGuardrailModalOpen = false;
    policyModalOpen = false;
    void loadPolicyOverview({ force: true });
  }

  function handlePolicyDeleted(policyId: string): void {
    const remaining = ($policyOverview?.policies ?? []).filter((policy) => policy.id !== policyId);
    removeCachedPolicy(policyId);
    if (get(selectedPolicyId) === policyId) {
      selectedPolicyId.set(remaining[0]?.id ?? null);
    }
    void loadPolicyOverview({ force: true });
  }

  async function refreshGuardrailKeys(): Promise<void> {
    await loadPolicyOverview({ force: true });
    if (get(policyError)) {
      pushToast(errorMessage(get(policyError)), 'error');
    } else {
      pushToast(get(t)('policy.keysRefreshed'), 'success');
    }
  }

  function toggleSort(key: SortKey): void {
    if (sortKey === key) {
      sortDir = sortDir === 'asc' ? 'desc' : 'asc';
    } else {
      sortKey = key;
      sortDir = 'asc';
    }
  }

  function openSettings(): void {
    window.location.hash = '#/settings';
  }

  function changeFieldLabel(field: string): string {
    const key = `analyze.priceField.${field}`;
    const translated = get(t)(key);
    return translated === key ? field : translated;
  }

  async function writeClipboard(text: string): Promise<void> {
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return;
    }
    const area = document.createElement('textarea');
    area.value = text;
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    const copied = document.execCommand('copy');
    area.remove();
    if (!copied) throw new Error('copy_failed');
  }

  async function copyEndpointRouting(row: ProviderRow): Promise<void> {
    const endpoint = row.endpoint_tag || row.provider_slug;
    const snippet = JSON.stringify(
      { provider: { only: [endpoint], allow_fallbacks: false } },
      null,
      2,
    );
    try {
      await writeClipboard(snippet);
      pushToast(get(t)('analyze.endpointRoutingCopied', { endpoint }), 'success');
    } catch {
      pushToast(get(t)('analyze.copyFailed'), 'error');
    }
  }

  async function copyModelSlug(): Promise<void> {
    if (!analysis) return;
    try {
      await writeClipboard(analysis.model.id);
      pushToast(get(t)('analyze.modelSlugCopied'), 'success');
    } catch {
      pushToast(get(t)('analyze.copyFailed'), 'error');
    }
  }
</script>

<section
  class={{ 'view stack analyze-view': true, 'with-sel-bar': selectedProviders.length > 0 }}
>
  {#if !$selectedModelId}
    <div class="empty-hero stack">
      <p class="eyebrow">{$t('view.analyze.eyebrow')}</p>
      <h1>{$t('analyze.emptyTitle')}</h1>
      <p class="lead">{$t('analyze.emptyDescription')}</p>
      <button
        type="button"
        class="hero-search"
        onclick={() => commandPaletteOpen.set(true)}
      >
        <Icon name="search" size={18} />
        <span class="hero-search-text">{$t('search.placeholder')}</span>
        <kbd class="kbd">Ctrl K</kbd>
      </button>
      {@render quickstartBar()}
      <div class="feature-grid">
        <div class="feature-card">
          <div class="row-tight">
            <strong>{$t('analyze.featurePricesTitle')}</strong>
            <HelpTip text={$t('analyze.featurePricesHelp')} />
          </div>
          <p class="muted small">{$t('analyze.featurePricesText')}</p>
        </div>
        <div class="feature-card">
          <div class="row-tight">
            <strong>{$t('analyze.featurePerformanceTitle')}</strong>
            <HelpTip text={$t('analyze.featurePerformanceHelp')} />
          </div>
          <p class="muted small">{$t('analyze.featurePerformanceText')}</p>
        </div>
        <div class="feature-card">
          <div class="row-tight">
            <strong>{$t('analyze.featureGuardrailTitle')}</strong>
            <HelpTip text={$t('analyze.featureGuardrailHelp')} />
          </div>
          <p class="muted small">{$t('analyze.featureGuardrailText')}</p>
        </div>
      </div>
    </div>
  {:else if loading && !analysis}
    <div class="stack" aria-busy="true">
      <div class="panel skeleton-panel">
        <div class="skeleton skeleton-line wide"></div>
        <div class="skeleton skeleton-line medium"></div>
      </div>
      <div class="kpi-grid">
        {#each Array(5) as _, index (index)}
          <div class="kpi-card">
            <div class="skeleton skeleton-line short"></div>
            <div class="skeleton skeleton-line medium"></div>
          </div>
        {/each}
      </div>
      <div class="panel skeleton-panel">
        <div class="skeleton skeleton-line wide"></div>
        <div class="skeleton skeleton-line wide"></div>
        <div class="skeleton skeleton-line wide"></div>
      </div>
    </div>
  {:else if loadErrorKey}
    <div class="panel stack-sm">
      <div class="alert alert-error" role="alert">
        <Icon name="warning" size={16} />
        <span>{$t(loadErrorKey)}</span>
      </div>
      <div class="row-tight">
        <button
          type="button"
          class="btn btn-primary btn-sm"
          onclick={() => commandPaletteOpen.set(true)}
        >
          <Icon name="search" size={14} />
          {$t('analyze.chooseAnotherModel')}
        </button>
        <button type="button" class="btn btn-secondary btn-sm" onclick={manualRefresh}>
          {$t('common.retry')}
        </button>
      </div>
    </div>
  {:else if analysis}
    {#key analysis.model.id}
      <div class={{ 'analyze-content stack': true, 'is-loading': switchingModel }}>
    <div class="analyze-search stack-sm">
    <header class="model-head">
      <div class="model-head-main">
        <div class="row-tight wrap">
          {#if showAddQuickstart}
            <HelpTip
              text={$t('quickstarts.addAria', { model: analysis.model.name })}
              trigger="span"
            >
              <button
                type="button"
                class="quickstart-add-badge"
                aria-label={$t('quickstarts.addAria', { model: analysis.model.name })}
                disabled={addingQuickstart}
                onclick={() => void addCurrentQuickstart()}
              >
                <Icon name="plus" size={14} />
              </button>
            </HelpTip>
          {/if}
          <h1>{analysis.model.name}</h1>
          {#if analysis.model.is_free}
            <span class="badge badge-success">{$t('analyze.free')}</span>
          {/if}
          <ModalityBadge
            input={analysis.model.input_modalities}
            output={analysis.model.output_modalities}
          />
          {#if analysis.variant !== 'standard'}
            <span class="badge badge-neutral">{analysis.variant}</span>
          {/if}
        </div>
        <div class="model-meta">
          <span class="model-slug-line">
            <span class="mono">{analysis.model.id}</span>
            <HelpTip text={$t('analyze.copyModelSlug')} trigger="span">
              <button
                type="button"
                class="copy-tag-btn"
                aria-label={$t('analyze.copyModelSlug')}
                onclick={() => void copyModelSlug()}
              >
                <Icon name="copy" size={12} />
              </button>
            </HelpTip>
          </span>
          {#if analysis.model.context_length}
            <span>·</span>
            <span>{$t('analyze.contextLabel')} {formatContext(analysis.model.context_length)}</span>
          {/if}
          <span>·</span>
          <a
            class="link"
            href={analysis.model.url}
            target="_blank"
            rel="noopener noreferrer"
          >
            OpenRouter
            <Icon name="external" size={13} />
          </a>
        </div>
      </div>
      <div class="model-head-actions">
        <button
          type="button"
          class="btn btn-secondary btn-sm"
          onclick={() => commandPaletteOpen.set(true)}
        >
          <Icon name="search" size={14} />
          {$t('analyze.changeModel')}
        </button>
      </div>
    </header>

    {@render quickstartBar()}

    {#if analysis.warnings.length > 0}
      <div class="alert alert-warning" role="status">
        <Icon name="warning" size={15} />
        <div class="stack-xs">
          {#each analysis.warnings as warning (warning.code)}
            <div>{$t(`warnings.${warning.code}`)}</div>
          {/each}
        </div>
      </div>
    {/if}
    </div>

    <WorkloadChart rows={analysis.providers} onSelect={jumpToRow} />

    <div class="analyze-facts stack">
    <div class="kpi-grid">
      <div class="kpi-card kpi-input-card">
        <div class="kpi-label">
          {$t('analyze.kpi.cheapestInput')}
          <HelpTip text={$t('analyze.kpi.cheapestInputHelp')} />
        </div>
        {#if analysis.summary.cheapest_input}
          <button
            type="button"
            class="kpi-provider provider-jump"
            onclick={jumpToCheapestInput}
          >
            {analysis.summary.cheapest_input.provider_name}
          </button>
        {:else}
          <div class="kpi-provider empty">{$t('analyze.kpi.noData')}</div>
        {/if}
        <div class="kpi-price kpi-price-input">
          {formatPrice(
            analysis.summary.cheapest_input?.value ?? null,
            refUnit(analysis.summary.cheapest_input),
          )}
        </div>
        <div class="kpi-footnote">
          <span>{$t('analyze.kpi.weightedAvgInput')}</span>
          <strong>{formatPrice(analysis.summary.weighted_input_price, analysisUnit)}</strong>
        </div>
      </div>
      <div class="kpi-card kpi-output-card">
        <div class="kpi-label">
          {$t('analyze.kpi.cheapestOutput')}
          <HelpTip text={$t('analyze.kpi.cheapestOutputHelp')} />
        </div>
        {#if analysis.summary.cheapest_output}
          <button
            type="button"
            class="kpi-provider provider-jump"
            onclick={jumpToCheapestOutput}
          >
            {analysis.summary.cheapest_output.provider_name}
          </button>
        {:else}
          <div class="kpi-provider empty">{$t('analyze.kpi.noData')}</div>
        {/if}
        <div class="kpi-price kpi-price-output">
          {formatPrice(
            analysis.summary.cheapest_output?.value ?? null,
            refUnit(analysis.summary.cheapest_output),
          )}
        </div>
        <div class="kpi-footnote">
          <span>{$t('analyze.kpi.weightedAvgOutput')}</span>
          <strong>{formatPrice(analysis.summary.weighted_output_price, analysisUnit)}</strong>
        </div>
      </div>
      <div class="kpi-card kpi-value-card">
        <div class="kpi-label">
          {$t('analyze.kpi.bestValue')}
          <HelpTip text={$t('analyze.kpi.bestValueHelp')} />
        </div>
        {#if valueLeaders.length === 0}
          <div class="kpi-value muted small kpi-empty-value">
            {$t('analyze.kpi.noValueData')}
          </div>
        {:else}
          <div class="value-list">
            {#each valueLeaders as leader (leader.rank)}
              <div class="value-row">
                <span class="value-rank">{leader.rank}</span>
                <div class="value-main">
                  <div class="value-head">
                    <button
                      type="button"
                      class="value-provider provider-jump"
                      onclick={() => jumpToValueLeader(leader)}
                    >
                      {leader.provider_name}
                    </button>
                    <span class="value-score">{leader.score.toFixed(0)}</span>
                  </div>
                  <div class="value-metrics">
                    <span class="eff-input">{formatPrice(leader.effective_input)}</span>
                    {$t('analyze.listIn')}
                    <span class="value-sep">·</span>
                    <span class="eff-output">{formatPrice(leader.effective_output)}</span>
                    {$t('analyze.listOut')}
                    <span class="value-sep">·</span>
                    {formatThroughput(leader.throughput)}
                    <span class="value-sep">·</span>
                    {formatPercentRatio(leader.cache_hit_rate)} {$t('analyze.kpi.metricCache')}
                    @ {formatPrice(leader.cache_read_price)}
                  </div>
                </div>
              </div>
            {/each}
          </div>
        {/if}
      </div>
      <div class="kpi-card kpi-performance-card">
        <div class="kpi-label">
          {$t('analyze.kpi.performanceLeaders')}
          <HelpTip text={$t('analyze.kpi.performanceLeadersHelp')} />
        </div>
        <div class="leader-list">
          <div class="leader-row">
            <span class="leader-label">{$t('analyze.kpi.highestThroughput')}</span>
            {#if performanceLeaders.throughput}
              <span class="leader-result">
                <button
                  type="button"
                  class="leader-provider provider-jump"
                  onclick={() => jumpToPerformanceLeader(performanceLeaders.throughput)}
                >
                  {performanceLeaders.throughput.row.provider_name}
                </button>
                <span class="leader-metric">
                  {formatThroughput(performanceLeaders.throughput.value)}
                </span>
              </span>
            {:else}
              <span class="muted">—</span>
            {/if}
          </div>
          <div class="leader-row">
            <span class="leader-label">{$t('analyze.kpi.lowestLatency')}</span>
            {#if performanceLeaders.latency}
              <span class="leader-result">
                <button
                  type="button"
                  class="leader-provider provider-jump"
                  onclick={() => jumpToPerformanceLeader(performanceLeaders.latency)}
                >
                  {performanceLeaders.latency.row.provider_name}
                </button>
                <span class="leader-metric">
                  {formatLatency(performanceLeaders.latency.value)}
                </span>
              </span>
            {:else}
              <span class="muted">—</span>
            {/if}
          </div>
          <div class="leader-row">
            <span class="leader-label">{$t('analyze.kpi.highestUptime')}</span>
            {#if performanceLeaders.uptime}
              <span class="leader-result">
                <button
                  type="button"
                  class="leader-provider provider-jump"
                  onclick={() => jumpToPerformanceLeader(performanceLeaders.uptime)}
                >
                  {performanceLeaders.uptime.row.provider_name}
                </button>
                <span class="leader-metric">
                  {formatUptime(performanceLeaders.uptime.value)}
                </span>
              </span>
            {:else}
              <span class="muted">—</span>
            {/if}
          </div>
        </div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">
          {$t('analyze.kpi.endpoints')}
          <HelpTip text={$t('analyze.kpi.endpointsHelp')} />
        </div>
        <div class="kpi-value">{analysis.summary.endpoint_count}</div>
        <div class="kpi-sub">
          {$t('analyze.kpi.providersCount', { count: analysis.summary.provider_count })}
        </div>
      </div>
    </div>

    <div class="toolbar">
      <div class="toolbar-group">
        <div class="toolbar-field">
          <span class="toolbar-label">
            {$t('analyze.policyLabel')}
            <HelpTip text={$t('analyze.guardrailHelp')} />
          </span>
          {#if policyErrorKey === 'errors.management_key_missing'}
            <button type="button" class="btn btn-ghost btn-sm" onclick={openSettings}>
              <Icon name="key" size={14} />
              {$t('keys.goToSettings')}
            </button>
          {:else if policyErrorKey}
            <span class="muted small">{$t(policyErrorKey)}</span>
            <button
              type="button"
              class="link-btn"
              onclick={() => void loadPolicyOverview({ force: true })}
            >
              {$t('common.retry')}
            </button>
          {:else}
            <select
              class="input input-sm policy-select"
              value={$selectedPolicyId ?? ''}
              aria-label={$t('analyze.policyLabel')}
              disabled={$policyLoading}
              onchange={selectPolicy}
            >
              <option value="">{$t('analyze.noPolicy')}</option>
              {#each $policyOverview?.policies ?? [] as policy (policy.id)}
                <option value={policy.id}>
                  {policy.name}{policy.is_legacy_mapped ? ` (${$t('policy.legacyTag')})` : ''}
                </option>
              {/each}
            </select>
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              onclick={openNewGuardrail}
            >
              <Icon name="plus" size={14} />
              {$t('policy.newButton')}
            </button>
            <HelpTip text={$t('analyze.editGuardrailAria')} trigger="span">
              <button
                type="button"
                class="btn btn-secondary btn-sm"
                disabled={!activePolicy}
                onclick={openEditGuardrail}
              >
                <Icon name="edit" size={13} />
                {$t('common.edit')}
              </button>
            </HelpTip>
          {/if}
        </div>
        {#if activePolicy}
          <label class="check-inline">
            <input type="checkbox" bind:checked={onlyPolicyProviders} />
            {$t('analyze.onlyPolicyProviders')}
          </label>
        {/if}
      </div>
      <div class="toolbar-group toolbar-provider-tools">
        {#if lastUpdated}
          <span class="muted small updated-note">
            {$t('analyze.updatedAt', { time: formatTime(lastUpdated) })}
          </span>
        {/if}
        <HelpTip text={$t('analyze.refreshHelp')} trigger="span">
          <button
            type="button"
            class={{ 'btn btn-secondary btn-sm refresh-btn': true, refreshing: loading || refreshing }}
            disabled={loading || refreshing}
            onclick={manualRefresh}
          >
            <span class={{ spin: loading || refreshing }}><Icon name="refresh" size={14} /></span>
            {loading || refreshing ? $t('analyze.refreshing') : $t('common.refresh')}
          </button>
        </HelpTip>
        <span class="muted small">
          {$t('analyze.rowsShown', { shown: sortedRows.length, total: analysis.providers.length })}
        </span>
        <span class="check-inline">
          <input
            id="analyze-auto-refresh"
            type="checkbox"
            checked={$autoRefresh}
            onchange={(event) => autoRefresh.set(event.currentTarget.checked)}
          />
          <label for="analyze-auto-refresh">{$t('analyze.autoRefresh')}</label>
          <HelpTip text={$t('analyze.autoRefreshHelp')} />
        </span>
      </div>
    </div>

    {#if analysis.providers.length === 0}
      <div class="panel empty-inline">{$t('analyze.noProviders')}</div>
    {:else}
      <div class={{ 'panel table-panel provider-table-panel': true, 'refresh-highlight': refreshHighlight }}>
        <div class="table-wrap">
          <table class="data-table provider-table">
            <thead>
              <tr>
                <th class={{ 'sorted-col': sortKey === 'provider' }}>
                  {@render sortHeader('provider', $t('analyze.colProvider'), $t('analyze.help.provider'))}
                </th>
                <th class={{ num: true, 'sorted-col': sortKey === 'effective_input' }}>
                  {@render sortHeader('effective_input', $t('analyze.colEffectiveInput'), $t('analyze.help.effectiveInput'))}
                </th>
                <th class={{ num: true, 'sorted-col': sortKey === 'effective_output' }}>
                  {@render sortHeader('effective_output', $t('analyze.colEffectiveOutput'), $t('analyze.help.effectiveOutput'))}
                </th>
                <th class={{ num: true, 'sorted-col': sortKey === 'cache_hit' }}>
                  {@render sortHeader('cache_hit', $t('analyze.colCacheHit'), $t('analyze.help.cacheHit'))}
                </th>
                <th
                  class={{
                    num: true,
                    'sorted-col': sortKey === 'list_input' || sortKey === 'list_output',
                  }}
                >
                  <div class="th-list-prices">
                    <div class="th-content">
                      <span class="th-title">{$t('analyze.colListPrices')}</span>
                      <HelpTip text={$t('analyze.help.listPrices')} side="left" />
                    </div>
                    <div class="th-sort-pair">
                      <button
                        type="button"
                        class={{ 'th-mini': true, active: sortKey === 'list_input' }}
                        onclick={() => toggleSort('list_input')}
                      >
                        {$t('analyze.listIn')}
                        {#if sortKey === 'list_input'}
                          <Icon name={sortDir === 'asc' ? 'chevron-up' : 'chevron-down'} size={11} />
                        {/if}
                      </button>
                      <button
                        type="button"
                        class={{ 'th-mini': true, active: sortKey === 'list_output' }}
                        onclick={() => toggleSort('list_output')}
                      >
                        {$t('analyze.listOut')}
                        {#if sortKey === 'list_output'}
                          <Icon name={sortDir === 'asc' ? 'chevron-up' : 'chevron-down'} size={11} />
                        {/if}
                      </button>
                    </div>
                  </div>
                </th>
                <th class={{ num: true, 'sorted-col': sortKey === 'throughput' }}>
                  {@render sortHeader('throughput', $t('analyze.colThroughput'), $t('analyze.help.throughput'))}
                </th>
                <th class={{ num: true, 'sorted-col': sortKey === 'latency' }}>
                  {@render sortHeader('latency', $t('analyze.colLatency'), $t('analyze.help.latency'))}
                </th>
                <th class={{ num: true, 'sorted-col': sortKey === 'uptime' }}>
                  {@render sortHeader('uptime', $t('analyze.colUptime'), $t('analyze.help.uptime'))}
                </th>
                <th class={{ num: true, 'sorted-col': sortKey === 'change' }}>
                  {@render sortHeader('change', $t('analyze.colChange'), $t('analyze.help.change'))}
                </th>
              </tr>
            </thead>
            <tbody>
              {#each sortedRows as row (rowKey(row))}
                <tr
                  data-row-key={rowKey(row)}
                  class={{
                    'selected-row': isSelected(row),
                    'flash-row': highlightedRowKey === rowKey(row),
                  }}
                >
                  <td class={{ 'provider-cell': true, 'sorted-col': sortKey === 'provider' }}>
                    <div class="provider-row">
                      <div class="provider-leading">
                        <label class="provider-check">
                          <input
                            type="checkbox"
                            checked={isSelected(row)}
                            aria-label={$t('analyze.selectProviderAria', { provider: row.provider_name })}
                            onchange={() => toggleProvider(row.provider_slug)}
                          />
                        </label>
                        {#if isAllowed(row)}
                          <HelpTip
                            text={$t('analyze.policyLockTitle', { policy: activePolicy?.name ?? '' })}
                            label={$t('analyze.policyLockAria', { policy: activePolicy?.name ?? '' })}
                          >
                            <span class="policy-lock">
                              <Icon name="lock" size={18} />
                            </span>
                          </HelpTip>
                        {/if}
                      </div>
                      <div class="provider-info">
                        <div class="provider-name-row">
                          <button
                            type="button"
                            class="provider-name provider-jump"
                            onclick={() => void jumpToProviderRow(row)}
                          >
                            {row.provider_name}
                          </button>
                          {#if providerEndpointCount(row.provider_slug) > 1}
                            <HelpTip
                              text={$t('analyze.multiEndpointTitle', {
                                provider: row.provider_name,
                                count: providerEndpointCount(row.provider_slug),
                              })}
                              label={$t('analyze.multiEndpointTitle', {
                                provider: row.provider_name,
                                count: providerEndpointCount(row.provider_slug),
                              })}
                            >
                              <span class="badge badge-multi-endpoints">
                                {$t('analyze.multiEndpointShort')}
                                <span class="multi-alert-mark" aria-hidden="true">!</span>
                              </span>
                            </HelpTip>
                          {/if}
                          {#if isCheapestInputRow(row)}
                            <span class="badge badge-cheapest-input">
                              {$t('analyze.cheapestInputBadge')}
                            </span>
                          {/if}
                          {#if isCheapestOutputRow(row)}
                            <span class="badge badge-cheapest-output">
                              {$t('analyze.cheapestOutputBadge')}
                            </span>
                          {/if}
                          {#if valueRank(row) !== null}
                            <span class="badge badge-value">
                              {$t('analyze.valueBadge', { rank: valueRank(row) ?? '' })}
                            </span>
                          {/if}
                        </div>
                        <div class="provider-tags">
                          <span class="endpoint-tag-line">
                            <span class="mono small muted">
                              {row.endpoint_tag || row.provider_slug}
                            </span>
                            <HelpTip
                              text={$t('analyze.copyEndpointRoutingTitle', {
                                endpoint: row.endpoint_tag || row.provider_slug,
                              })}
                              trigger="span"
                            >
                              <button
                                type="button"
                                class="copy-tag-btn"
                                aria-label={$t('analyze.copyEndpointRoutingAria', {
                                  endpoint: row.endpoint_tag || row.provider_slug,
                                })}
                                onclick={() => void copyEndpointRouting(row)}
                              >
                                <Icon name="copy" size={12} />
                              </button>
                            </HelpTip>
                          </span>
                          {#if row.quantization}
                            <HelpTip text={$t('analyze.precisionHelp')}>
                              <span
                                class={`badge badge-tag badge-precision ${quantizationClass(row.quantization)}`}
                              >
                                {#if isUnknownPrecision(row.quantization)}
                                  <Icon name="warning" size={11} />
                                  {$t('analyze.precisionUnknown')}
                                {:else}
                                  {row.quantization.toUpperCase()}
                                {/if}
                              </span>
                            </HelpTip>
                          {/if}
                          {#if row.zdr}
                            <HelpTip text={$t('analyze.zdrHelp')}>
                              <span class="badge badge-tag badge-zdr">ZDR</span>
                            </HelpTip>
                          {/if}
                          {#if row.supports_tools}
                            <span class="badge badge-tag badge-tools">Tools</span>
                          {/if}
                          {#if row.service_tier}
                            <span
                              class={`badge badge-tag badge-tier ${tierClass(row.service_tier)}`}
                            >
                              {row.service_tier}
                            </span>
                          {/if}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td class={{ num: true, 'sorted-col': sortKey === 'effective_input', 'col-eff-in': true }}>
                    <div class="price-stack">
                      <span class="eff-price eff-input">{formatPrice(row.effective?.input)}</span>
                      {#if row.effective?.input !== null && row.effective?.input !== undefined}
                        <span class="price-unit">{row.pricing.unit ?? analysisUnit}</span>
                      {/if}
                    </div>
                  </td>
                  <td class={{ num: true, 'sorted-col': sortKey === 'effective_output', 'col-eff-out': true }}>
                    <div class="price-stack">
                      <span class="eff-price eff-output">{formatPrice(row.effective?.output)}</span>
                      {#if row.effective?.output !== null && row.effective?.output !== undefined}
                        <span class="price-unit">{row.pricing.unit ?? analysisUnit}</span>
                      {/if}
                    </div>
                  </td>
                  <td
                    class={{ num: true, 'sorted-col': sortKey === 'cache_hit', 'strong-cell': true }}
                  >
                    {formatPercentRatio(row.effective?.cache_hit_rate)}
                  </td>
                  <td
                    class={{
                      num: true,
                      'sorted-col': sortKey === 'list_input' || sortKey === 'list_output',
                      'strong-cell': true,
                    }}
                  >
                    <div class="price-stack">
                      <span class="list-price-line">
                        <span class="list-price-tag">{$t('analyze.listIn')}</span>
                        {formatPrice(row.pricing.input)}
                      </span>
                      <span class="list-price-line">
                        <span class="list-price-tag">{$t('analyze.listOut')}</span>
                        {formatPrice(row.pricing.output)}
                      </span>
                      <span class="list-price-line list-price-cache">
                        <span class="list-price-tag">{$t('analyze.listCacheRead')}</span>
                        <span>{formatPrice(row.pricing.cache_read)}</span>
                      </span>
                      {#if row.pricing.unit}
                        <span class="price-unit">{row.pricing.unit}</span>
                      {/if}
                    </div>
                  </td>
                  <td class={{ num: true, 'sorted-col': sortKey === 'throughput', 'strong-cell': true }}>
                    {formatThroughput(row.performance.throughput)}
                  </td>
                  <td class={{ num: true, 'sorted-col': sortKey === 'latency', 'strong-cell': true }}>
                    {formatLatency(row.performance.latency)}
                  </td>
                  <td class={{ num: true, 'sorted-col': sortKey === 'uptime', 'strong-cell': true }}>
                    {formatUptime(row.uptime.last_30m)}
                  </td>
                  <td class={{ num: true, 'sorted-col': sortKey === 'change' }}>
                    {#if row.last_price_change}
                      <HelpTip text={formatDateTime(row.last_price_change.at)}>
                        <span class="price-change">
                          <span class="muted small">
                            {changeFieldLabel(row.last_price_change.field)}
                          </span>
                          <span
                            class={{
                              'price-down': row.last_price_change.to < row.last_price_change.from,
                              'price-up': row.last_price_change.to > row.last_price_change.from,
                            }}
                          >
                            {formatPrice(row.last_price_change.from)} → {formatPrice(row.last_price_change.to)}
                          </span>
                        </span>
                      </HelpTip>
                    {:else}
                      <span class="muted">—</span>
                    {/if}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        {#if sortedRows.length === 0}
          <div class="empty-inline">{$t('analyze.noFilteredProviders')}</div>
        {/if}
      </div>
    {/if}

    {#if selectedProviders.length > 0}
      <div class="selection-bar" role="region" aria-label={$t('analyze.selectionAria')}>
        <span class="selection-count">
          {$t('analyze.selectedProviders', { count: selectedProviders.length })}
        </span>
        <div class="row-tight">
          <button type="button" class="btn btn-ghost btn-sm" onclick={clearSelection}>
            {$t('analyze.clearSelection')}
          </button>
          {#if policyErrorKey === 'errors.management_key_missing'}
            <button type="button" class="btn btn-primary btn-sm" onclick={openSettings}>
              <Icon name="key" size={14} />
              {$t('keys.goToSettings')}
            </button>
          {:else}
            <button
              type="button"
              class="btn btn-primary btn-sm"
              disabled={$policyLoading || $policyOverview === null}
              onclick={openApplyGuardrail}
            >
              <Icon name="lock" size={14} />
              {$t('analyze.applyPolicy')}
            </button>
          {/if}
        </div>
      </div>
    {/if}
    </div>
      </div>
    {/key}
  {/if}
</section>

{#snippet quickstartBar()}
  <div class="quickstart-bar">
    <div class="quickstart-chips">
      {#if $quickstarts}
        {#each $quickstarts.items as item, index (item.modelId)}
          <span
            class={`quick-chip-wrap quick-tone-${index % 7}${$selectedModelId === item.modelId ? ' active' : ''}`}
          >
            <HelpTip text={item.modelId} trigger="span">
              <button
                type="button"
                class="quick-chip-main"
                onclick={() => chooseQuickstart(item.modelId)}
              >
                {item.label || item.modelId}
              </button>
            </HelpTip>
            <HelpTip text={$t('quickstarts.removeButton')} trigger="span">
              <button
                type="button"
                class="quick-chip-remove"
                aria-label={$t('quickstarts.removeAria', {
                  model: item.label || item.modelId,
                })}
                onclick={() => removeQuickstart(item.modelId, item.label || item.modelId)}
              >
                <Icon name="x" size={12} />
              </button>
            </HelpTip>
          </span>
        {/each}
      {:else if $quickstartsErrorKey}
        <span class="muted small">{$t($quickstartsErrorKey)}</span>
      {:else}
        <span class="muted small">{$t('common.loading')}</span>
      {/if}
    </div>
    <button
      type="button"
      class="btn btn-ghost btn-sm"
      onclick={() => (quickstartsModalOpen = true)}
    >
      <Icon name="sliders" size={14} />
      {$t('quickstarts.manage')}
    </button>
  </div>
{/snippet}

{#snippet sortHeader(key: SortKey, label: string, help: string)}
  <div class="th-content">
    <button type="button" class="th-sort" onclick={() => toggleSort(key)}>
      {label}
      {#if sortKey === key}
        <Icon name={sortDir === 'asc' ? 'chevron-up' : 'chevron-down'} size={12} />
      {/if}
    </button>
    <HelpTip text={help} side="left" />
  </div>
{/snippet}

<ApplyGuardrailModal
  open={applyGuardrailModalOpen}
  rows={analysis?.providers ?? []}
  selectedProviders={selectedProviders}
  keys={$policyOverview?.keys ?? []}
  policies={$policyOverview?.policies ?? []}
  initialPolicyId={$selectedPolicyId}
  modelName={analysis?.model.name ?? null}
  onclose={() => (applyGuardrailModalOpen = false)}
  onapplied={handlePolicyApplied}
  onrefreshkeys={refreshGuardrailKeys}
/>

<PolicyModal
  open={policyModalOpen}
  providers={policyModalProviders}
  availableProviders={availableProviders}
  keys={$policyOverview?.keys ?? []}
  policies={$policyOverview?.policies ?? []}
  initialPolicyId={policyModalPolicyId}
  initialMode={policyModalMode}
  syncFromPolicy={policyModalSync}
  modelName={analysis?.model.name ?? null}
  onclose={() => (policyModalOpen = false)}
  onapplied={handlePolicyApplied}
  ondeleted={handlePolicyDeleted}
/>

<QuickstartsModal
  open={quickstartsModalOpen}
  onclose={() => (quickstartsModalOpen = false)}
/>
