<script lang="ts">
  import { get } from 'svelte/store';

  import HelpTip from './HelpTip.svelte';
  import Icon from './Icon.svelte';
  import Modal from './Modal.svelte';
  import { t } from '../i18n';
  import {
    applyPolicy,
    type ApiKey,
    type ApplyPolicyRequest,
    type ApplyPolicyResult,
    type Policy,
    type ProviderRow,
  } from '../lib/api';
  import { errorMessageKey } from '../lib/errors';
  import { formatUsd, shortHash } from '../lib/format';
  import { isUnknownPrecision, quantizationClass, tierClass } from '../lib/providerTags';
  import { pushToast } from '../lib/stores';

  const LAST_KEYS_STORAGE = 'orwatch.lastKeyHashes';

  interface EndpointItem {
    tag: string;
    row: ProviderRow;
  }

  interface ProviderGroup {
    slug: string;
    name: string;
    endpoints: EndpointItem[];
  }

  interface KeyReplacement {
    key: ApiKey;
    guardrails: Policy[];
  }

  let {
    open,
    rows,
    selectedProviders,
    keys,
    policies,
    initialPolicyId,
    modelName,
    onclose,
    onapplied,
    onrefreshkeys,
  }: {
    open: boolean;
    rows: ProviderRow[];
    selectedProviders: string[];
    keys: ApiKey[];
    policies: Policy[];
    initialPolicyId: string | null;
    modelName: string | null;
    onclose: () => void;
    onapplied: (result: ApplyPolicyResult) => void;
    onrefreshkeys?: () => Promise<void>;
  } = $props();

  let mode = $state<'existing' | 'new'>('existing');
  let existingId = $state('');
  let newName = $state('');
  let selectedKeyHashes = $state<string[]>([]);
  let submitting = $state(false);
  let refreshingKeys = $state(false);
  let errorKey = $state('');

  async function refreshKeys(): Promise<void> {
    if (!onrefreshkeys || refreshingKeys) return;
    refreshingKeys = true;
    try {
      await onrefreshkeys();
    } finally {
      refreshingKeys = false;
    }
  }

  let providerGroups = $derived.by((): ProviderGroup[] => {
    const groups: ProviderGroup[] = [];
    const seen = new Set<string>();
    for (const slug of selectedProviders) {
      if (!slug || seen.has(slug)) continue;
      seen.add(slug);
      const providerRows = rows.filter((row) => row.provider_slug === slug);
      const name = providerRows[0]?.provider_name ?? slug;
      const endpoints: EndpointItem[] = providerRows.map((row) => ({
        tag: row.endpoint_tag || row.provider_slug,
        row,
      }));
      endpoints.sort((a, b) => a.tag.localeCompare(b.tag));
      groups.push({ slug, name, endpoints });
    }
    return groups.sort((a, b) => a.name.localeCompare(b.name));
  });

  let targetPolicy = $derived(
    mode === 'existing' ? (policies.find((policy) => policy.id === existingId) ?? null) : null,
  );
  let currentKeyHashes = $derived(targetPolicy?.api_key_hashes ?? []);
  let removedKeyHashes = $derived(
    currentKeyHashes.filter((hash) => !selectedKeyHashes.includes(hash)),
  );
  let removedProviders = $derived(
    (targetPolicy?.allowed_providers ?? []).filter(
      (provider) => !selectedProviders.includes(provider),
    ),
  );
  let replacements = $derived.by(() => {
    const result: KeyReplacement[] = [];
    const excludeId = mode === 'existing' ? existingId : null;
    for (const hash of selectedKeyHashes) {
      const key = keys.find((item) => item.hash === hash);
      if (!key) continue;
      const guardrails = policies.filter(
        (policy) => policy.id !== excludeId && policy.api_key_hashes.includes(hash),
      );
      if (guardrails.length > 0) result.push({ key, guardrails });
    }
    return result;
  });
  let canSubmit = $derived(
    selectedProviders.length > 0 &&
      selectedKeyHashes.length > 0 &&
      (mode === 'existing'
        ? Boolean(existingId && targetPolicy)
        : newName.trim().length > 0) &&
      !submitting,
  );

  function keyName(key: ApiKey): string {
    return key.name || key.label || shortHash(key.hash);
  }

  function keyNameByHash(hash: string): string {
    const key = keys.find((item) => item.hash === hash);
    return key ? keyName(key) : shortHash(hash);
  }

  function guardrailsForKey(hash: string): Policy[] {
    return policies.filter((policy) => policy.api_key_hashes.includes(hash));
  }

  function otherGuardrailsForKey(hash: string): Policy[] {
    const excludeId = mode === 'existing' ? existingId : null;
    return policies.filter(
      (policy) => policy.id !== excludeId && policy.api_key_hashes.includes(hash),
    );
  }

  function guardrailNames(list: Policy[]): string {
    return list.map((policy) => policy.name).join(', ');
  }

  function targetGuardrailName(): string {
    if (mode === 'existing') return targetPolicy?.name.trim() ?? '';
    return newName.trim();
  }

  function currentGuardrailClass(keyHash: string, guardrail: Policy): string {
    if (!selectedKeyHashes.includes(keyHash)) return 'badge-neutral';
    const target = targetGuardrailName().toLowerCase();
    if (target && guardrail.name.trim().toLowerCase() === target) return 'badge-state-success';
    return 'badge-state-attention';
  }

  function policyForInitialState(): Policy | null {
    if (initialPolicyId) {
      return policies.find((policy) => policy.id === initialPolicyId) ?? policies[0] ?? null;
    }
    return policies[0] ?? null;
  }

  function initialKeySelection(policy: Policy | null | undefined): string[] {
    const valid = new Set(keys.map((key) => key.hash));
    if (policy) {
      const matching = policy.api_key_hashes.filter((hash) => valid.has(hash));
      if (matching.length > 0) return matching;
    }
    try {
      const raw = window.localStorage.getItem(LAST_KEYS_STORAGE);
      const parsed: unknown = raw ? JSON.parse(raw) : null;
      if (Array.isArray(parsed)) {
        return parsed.filter(
          (hash): hash is string => typeof hash === 'string' && valid.has(hash),
        );
      }
    } catch {
      // ignore malformed local selection
    }
    return [];
  }

  $effect(() => {
    if (!open) return;
    const initial = policyForInitialState();
    mode = initial ? 'existing' : 'new';
    existingId = initial?.id ?? '';
    newName = get(t)('policy.defaultName');
    selectedKeyHashes = initialKeySelection(initial);
    errorKey = '';
    submitting = false;
  });

  function selectMode(next: 'existing' | 'new'): void {
    mode = next;
    errorKey = '';
    if (next === 'existing') {
      const target = policyForInitialState() ?? policies[0] ?? null;
      if (target) {
        existingId = target.id;
        selectedKeyHashes = initialKeySelection(target);
      }
    } else if (!newName.trim()) {
      newName = get(t)('policy.defaultName');
    }
  }

  function chooseExisting(event: Event): void {
    existingId = (event.currentTarget as HTMLSelectElement).value;
    const target = policies.find((policy) => policy.id === existingId);
    if (target) selectedKeyHashes = initialKeySelection(target);
    errorKey = '';
  }

  function toggleKey(hash: string): void {
    selectedKeyHashes = selectedKeyHashes.includes(hash)
      ? selectedKeyHashes.filter((item) => item !== hash)
      : [...selectedKeyHashes, hash];
  }

  function toggleAllKeys(): void {
    const validHashes = keys.map((key) => key.hash);
    const allSelected =
      validHashes.length > 0 && validHashes.every((hash) => selectedKeyHashes.includes(hash));
    selectedKeyHashes = allSelected ? [] : validHashes;
  }

  async function submit(): Promise<void> {
    if (!canSubmit) return;
    submitting = true;
    errorKey = '';
    try {
      const payload: ApplyPolicyRequest = {
        allowed_providers: selectedProviders.slice().sort(),
        key_hashes: selectedKeyHashes,
      };
      if (mode === 'existing') {
        payload.policy_id = existingId;
      } else {
        payload.name = newName.trim();
      }
      const result = await applyPolicy(payload);
      try {
        window.localStorage.setItem(LAST_KEYS_STORAGE, JSON.stringify(selectedKeyHashes));
      } catch {
        // ignore storage failures
      }
      const message = result.migrated_from_legacy
        ? get(t)('policy.appliedMigrated')
        : result.created
          ? get(t)('policy.appliedCreated')
          : get(t)('policy.appliedUpdated');
      pushToast(message, 'success');
      onapplied(result);
      onclose();
    } catch (err) {
      errorKey = errorMessageKey(err);
    } finally {
      submitting = false;
    }
  }
</script>

<Modal open={open} title={$t('policy.title')} onclose={onclose} size="xl">
  <div class="stack">
    <div class="modal-intro">
      <p>{$t('policy.applyIntro')}</p>
      <HelpTip text={$t('policy.applyHelp')} />
    </div>
    {#if modelName}
      <p class="muted small apply-model-context">
        {$t('policy.modelContext', { model: modelName })}
      </p>
    {/if}

    {#if errorKey}
      <div class="alert alert-error" role="alert">{$t(errorKey)}</div>
    {/if}

    <div class="apply-layout">
      <section class="apply-card apply-source">
        <div class="apply-card-head">
          <div class="row-tight">
            <span class="section-label">{$t('policy.applyGuardrailSection')}</span>
            <HelpTip text={$t('policy.applyGuardrailHelp')} />
          </div>
        </div>

        {#if policies.length > 0}
          <div class="segmented" role="group" aria-label={$t('policy.targetLabel')}>
            <button
              type="button"
              class={{ segment: true, active: mode === 'existing' }}
              aria-pressed={mode === 'existing'}
              onclick={() => selectMode('existing')}
            >
              {$t('policy.modeExisting')}
            </button>
            <button
              type="button"
              class={{ segment: true, active: mode === 'new' }}
              aria-pressed={mode === 'new'}
              onclick={() => selectMode('new')}
            >
              {$t('policy.modeNew')}
            </button>
          </div>
        {/if}

        {#if mode === 'existing'}
          {#if policies.length === 0}
            <p class="muted small">{$t('policy.noPolicies')}</p>
          {:else}
            <select
              class="input"
              aria-label={$t('policy.existingLabel')}
              value={existingId}
              onchange={chooseExisting}
            >
              {#each policies as policy (policy.id)}
                <option value={policy.id}>
                  {policy.name}{policy.is_legacy_mapped ? ` (${$t('policy.legacyTag')})` : ''}
                </option>
              {/each}
            </select>
            {#if targetPolicy?.is_legacy_mapped}
              <div class="alert alert-warning" role="note">
                <Icon name="warning" size={15} />
                <div class="stack-xs">
                  <strong>{$t('policy.legacyTitle')}</strong>
                  <span>{$t('policy.legacyWarning')}</span>
                </div>
              </div>
            {/if}
          {/if}
        {:else}
          <label class="field">
            <span class="field-label">{$t('policy.nameLabel')}</span>
            <input
              class="input"
              type="text"
              bind:value={newName}
              placeholder={$t('policy.namePlaceholder')}
              maxlength="120"
            />
          </label>
        {/if}

        {#if removedProviders.length > 0}
          <div class="alert alert-warning apply-inline-alert" role="note">
            <Icon name="warning" size={14} />
            <span>{$t('policy.applyRemovedProviders', { providers: removedProviders.join(', ') })}</span>
          </div>
        {/if}

        <div class="apply-list-head">
          <span class="section-label">{$t('policy.applyProvidersLabel')}</span>
          <span class="muted small">
            {$t('policy.applyProviderCount', { count: providerGroups.length })}
          </span>
        </div>

        {#if providerGroups.length === 0}
          <div class="alert alert-warning">{$t('policy.noProviders')}</div>
        {:else}
          <div class="apply-provider-list">
            {#each providerGroups as group (group.slug)}
              <div class="apply-provider-block">
                <div class="apply-provider-head">
                  <span class="apply-provider-name">{group.name}</span>
                  <span class="mono small muted">{group.slug}</span>
                </div>
                <div class="apply-endpoint-list">
                  {#each group.endpoints as endpoint (endpoint.tag)}
                    <div class="apply-endpoint-row">
                      <span class="apply-endpoint-tag mono">{endpoint.tag}</span>
                      <span class="apply-endpoint-badges">
                        {#if endpoint.row.quantization}
                          <HelpTip text={$t('analyze.precisionHelp')}>
                            <span
                              class={`badge badge-tag badge-precision ${quantizationClass(endpoint.row.quantization)}`}
                            >
                              {#if isUnknownPrecision(endpoint.row.quantization)}
                                <Icon name="warning" size={11} />
                                {$t('analyze.precisionUnknown')}
                              {:else}
                                {endpoint.row.quantization.toUpperCase()}
                              {/if}
                            </span>
                          </HelpTip>
                        {/if}
                        {#if endpoint.row.zdr}
                          <HelpTip text={$t('analyze.zdrHelp')}>
                            <span class="badge badge-tag badge-zdr">ZDR</span>
                          </HelpTip>
                        {/if}
                        {#if endpoint.row.supports_tools}
                          <span class="badge badge-tag badge-tools">Tools</span>
                        {/if}
                        {#if endpoint.row.service_tier}
                          <span
                            class={`badge badge-tag badge-tier ${tierClass(endpoint.row.service_tier)}`}
                          >
                            {endpoint.row.service_tier}
                          </span>
                        {/if}
                      </span>
                    </div>
                  {/each}
                </div>
              </div>
            {/each}
          </div>
        {/if}
      </section>

      <div class="apply-arrow" aria-hidden="true">
        <Icon name="arrow-right" size={24} />
      </div>

      <section class="apply-card apply-target">
        <div class="apply-card-head">
          <div class="row-tight">
            <span class="section-label">{$t('policy.applyKeysLabel')}</span>
            <HelpTip text={$t('policy.keysHelp')} />
          </div>
          <div class="row-tight">
            {#if onrefreshkeys}
              <button
                type="button"
                class="btn btn-secondary btn-sm"
                disabled={refreshingKeys || submitting}
                onclick={() => void refreshKeys()}
              >
                <span class={{ spin: refreshingKeys }}><Icon name="refresh" size={13} /></span>
                {refreshingKeys ? $t('policy.refreshingKeys') : $t('policy.refreshKeys')}
              </button>
            {/if}
            {#if keys.length > 0}
              <button type="button" class="link-btn" onclick={toggleAllKeys}>
                {keys.every((key) => selectedKeyHashes.includes(key.hash))
                  ? $t('policy.clearAll')
                  : $t('policy.selectAll')}
              </button>
            {/if}
          </div>
        </div>

        {#if keys.length === 0}
          <div class="alert alert-warning">{$t('policy.noKeys')}</div>
        {:else}
          <ul class="check-list apply-key-list">
            {#each keys as key (key.hash)}
              <li class="key-option">
                <label class="check-row">
                  <input
                    type="checkbox"
                    checked={selectedKeyHashes.includes(key.hash)}
                    onchange={() => toggleKey(key.hash)}
                  />
                  <span class="check-row-main">
                    <span class="check-row-title">{keyName(key)}</span>
                    <span class="muted small mono">{shortHash(key.hash)}</span>
                  </span>
                  {#if key.limit !== null && key.limit !== undefined}
                    <span class="muted small">{formatUsd(key.limit)}</span>
                  {:else}
                    <span class="muted small">{$t('common.unlimited')}</span>
                  {/if}
                </label>
                <div class="apply-key-meta">
                  {#if guardrailsForKey(key.hash).length > 0}
                    <span class="muted small">{$t('policy.applyCurrentGuardrail')}:</span>
                    {#each guardrailsForKey(key.hash) as guardrail (guardrail.id)}
                      <span class={`badge ${currentGuardrailClass(key.hash, guardrail)}`}>
                        {guardrail.name}
                      </span>
                    {/each}
                  {:else}
                    <span class="muted small">{$t('policy.applyNoGuardrail')}</span>
                  {/if}
                </div>
                {#if selectedKeyHashes.includes(key.hash) && otherGuardrailsForKey(key.hash).length > 0}
                  <div class="key-guardrail-note replacing">
                    <Icon name="warning" size={12} />
                    <span>
                      {$t('policy.keyWillReplace', {
                        guardrails: guardrailNames(otherGuardrailsForKey(key.hash)),
                      })}
                    </span>
                  </div>
                {/if}
              </li>
            {/each}
          </ul>
        {/if}

        {#if replacements.length > 0}
          <div class="alert alert-warning stack-sm" role="alert">
            <div class="row-tight">
              <Icon name="warning" size={15} />
              <strong>{$t('policy.replaceWarningTitle', { count: replacements.length })}</strong>
            </div>
            <ul class="replace-list">
              {#each replacements as item (item.key.hash)}
                <li>
                  <strong>{keyName(item.key)}</strong>: {guardrailNames(item.guardrails)}
                </li>
              {/each}
            </ul>
          </div>
        {/if}

        {#if removedKeyHashes.length > 0}
          <div class="alert alert-info" role="status">
            <Icon name="info" size={15} />
            <span>
              {$t('policy.unassignWarning', {
                keys: removedKeyHashes.map(keyNameByHash).join(', '),
              })}
            </span>
          </div>
        {/if}
      </section>
    </div>
  </div>

  {#snippet footer()}
    <span class="muted small">
      {$t('policy.applySummary', {
        providers: providerGroups.length,
        keys: selectedKeyHashes.length,
      })}
    </span>
    <span class="spacer"></span>
    <button type="button" class="btn btn-secondary" onclick={onclose}>
      {$t('common.cancel')}
    </button>
    <button
      type="button"
      class="btn btn-primary"
      disabled={!canSubmit}
      onclick={() => void submit()}
    >
      <Icon name="lock" size={14} />
      {submitting ? $t('policy.applying') : $t('policy.applyButton')}
    </button>
  {/snippet}
</Modal>
