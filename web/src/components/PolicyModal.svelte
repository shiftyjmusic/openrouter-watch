<script lang="ts">
  import { get } from 'svelte/store';

  import { t } from '../i18n';
  import {
    applyPolicy,
    deletePolicy,
    type ApiKey,
    type ApplyPolicyRequest,
    type ApplyPolicyResult,
    type Policy,
  } from '../lib/api';
  import { errorMessageKey } from '../lib/errors';
  import { formatUsd, shortHash } from '../lib/format';
  import { pushToast } from '../lib/stores';
  import HelpTip from './HelpTip.svelte';
  import Icon from './Icon.svelte';
  import Modal from './Modal.svelte';

  const LAST_KEYS_STORAGE = 'orwatch.lastKeyHashes';

  interface KeyReplacement {
    key: ApiKey;
    guardrails: Policy[];
  }

  let {
    open,
    providers,
    availableProviders = [],
    keys,
    policies,
    initialPolicyId,
    initialMode = null,
    syncFromPolicy = false,
    modelName,
    onclose,
    onapplied,
    ondeleted,
  }: {
    open: boolean;
    providers: string[];
    availableProviders?: string[];
    keys: ApiKey[];
    policies: Policy[];
    initialPolicyId: string | null;
    initialMode?: 'existing' | 'new' | null;
    syncFromPolicy?: boolean;
    modelName: string | null;
    onclose: () => void;
    onapplied: (result: ApplyPolicyResult) => void;
    ondeleted: (policyId: string) => void;
  } = $props();

  let mode = $state<'existing' | 'new'>('existing');
  let existingId = $state('');
  let newName = $state('');
  let providerList = $state<string[]>([]);
  let providerInput = $state('');
  let providerPick = $state('');
  let selectedKeyHashes = $state<string[]>([]);
  let submitting = $state(false);
  let deleting = $state(false);
  let confirmDelete = $state(false);
  let errorKey = $state('');

  let targetPolicy = $derived(
    mode === 'existing' ? (policies.find((policy) => policy.id === existingId) ?? null) : null,
  );
  let targetProviderList = $derived(targetPolicy?.allowed_providers ?? []);
  let availableOptions = $derived(
    availableProviders
      .filter((provider) => !providerList.includes(provider))
      .slice()
      .sort(),
  );
  let addedProviders = $derived(
    providerList
      .filter((provider) => !targetProviderList.includes(provider))
      .slice()
      .sort(),
  );
  let removedProviders = $derived(
    targetProviderList
      .filter((provider) => !providerList.includes(provider))
      .slice()
      .sort(),
  );
  let unchangedCount = $derived(
    providerList.filter((provider) => targetProviderList.includes(provider)).length,
  );
  let currentKeyHashes = $derived(targetPolicy?.api_key_hashes ?? []);
  let addedKeyHashes = $derived(
    selectedKeyHashes.filter((hash) => !currentKeyHashes.includes(hash)),
  );
  let removedKeyHashes = $derived(
    currentKeyHashes.filter((hash) => !selectedKeyHashes.includes(hash)),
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
    providerList.length > 0 &&
      selectedKeyHashes.length > 0 &&
      (mode === 'existing' ? Boolean(existingId) : newName.trim().length > 0) &&
      !submitting &&
      !deleting,
  );

  function uniqueProviders(values: string[]): string[] {
    const result: string[] = [];
    for (const raw of values) {
      const value = raw.trim().toLowerCase();
      if (value && !result.includes(value)) result.push(value);
    }
    return result;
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

  function policyForInitialState(): Policy | null {
    if (initialMode === 'new') return null;
    if (initialPolicyId) {
      return policies.find((policy) => policy.id === initialPolicyId) ?? policies[0] ?? null;
    }
    if (initialMode === 'existing' || policies.length > 0) return policies[0] ?? null;
    return null;
  }

  $effect(() => {
    if (!open) return;
    const initial = policyForInitialState();
    mode = initial ? 'existing' : 'new';
    existingId = initial?.id ?? '';
    newName = get(t)('policy.defaultName');
    const baseProviders = syncFromPolicy
      ? (initial?.allowed_providers ?? [])
      : providers.length > 0
        ? providers
        : (initial?.allowed_providers ?? []);
    providerList = uniqueProviders(baseProviders);
    selectedKeyHashes = initialKeySelection(initial);
    providerInput = '';
    providerPick = '';
    errorKey = '';
    confirmDelete = false;
    deleting = false;
    submitting = false;
  });

  function selectMode(next: 'existing' | 'new'): void {
    mode = next;
    confirmDelete = false;
    if (next === 'existing') {
      const target = policies.find((policy) => policy.id === existingId) ?? policies[0] ?? null;
      if (target) {
        existingId = target.id;
        if (syncFromPolicy) providerList = uniqueProviders(target.allowed_providers);
        selectedKeyHashes = initialKeySelection(target);
      }
    }
  }

  function chooseExisting(event: Event): void {
    existingId = (event.currentTarget as HTMLSelectElement).value;
    const target = policies.find((policy) => policy.id === existingId);
    if (syncFromPolicy && target) {
      providerList = uniqueProviders(target.allowed_providers);
    }
    selectedKeyHashes = initialKeySelection(target);
    confirmDelete = false;
  }

  function addPickedProvider(): void {
    if (!providerPick) return;
    providerList = uniqueProviders([...providerList, providerPick]);
    providerPick = '';
  }

  function addProvidersFromInput(): void {
    const parts = providerInput
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean);
    if (parts.length === 0) return;
    providerList = uniqueProviders([...providerList, ...parts]);
    providerInput = '';
  }

  function removeProvider(provider: string): void {
    providerList = providerList.filter((item) => item !== provider);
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

  function keyName(key: ApiKey): string {
    return key.name || key.label || shortHash(key.hash);
  }

  function keyNameByHash(hash: string): string {
    const key = keys.find((item) => item.hash === hash);
    return key ? keyName(key) : shortHash(hash);
  }

  function otherGuardrailsForKey(hash: string): Policy[] {
    const excludeId = mode === 'existing' ? existingId : null;
    return policies.filter(
      (policy) => policy.id !== excludeId && policy.api_key_hashes.includes(hash),
    );
  }

  function guardrailNames(policiesList: Policy[]): string {
    return policiesList.map((policy) => policy.name).join(', ');
  }

  async function submit(): Promise<void> {
    if (!canSubmit) return;
    submitting = true;
    errorKey = '';
    try {
      const payload: ApplyPolicyRequest = {
        allowed_providers: providerList.slice().sort(),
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

  async function removePolicy(): Promise<void> {
    if (!targetPolicy) return;
    deleting = true;
    errorKey = '';
    try {
      const policyId = targetPolicy.id;
      await deletePolicy(policyId);
      pushToast(get(t)('policy.deletedToast'), 'success');
      confirmDelete = false;
      onclose();
      ondeleted(policyId);
    } catch (err) {
      errorKey = errorMessageKey(err);
      confirmDelete = false;
    } finally {
      deleting = false;
    }
  }
</script>

<Modal open={open} title={$t('policy.title')} onclose={onclose} size="lg">
  <div class="stack">
    <div class="modal-intro">
      <p>{modelName ? $t('policy.subtitle', { model: modelName }) : $t('policy.intro')}</p>
      <HelpTip text={$t('policy.introHelp')} />
    </div>

    {#if errorKey}
      <div class="alert alert-error" role="alert">{$t(errorKey)}</div>
    {/if}

    <section class="stack-sm">
      <div class="section-row">
        <h3 class="section-label">{$t('policy.providersLabel')}</h3>
        <HelpTip text={$t('policy.providerScopeHelp')} />
      </div>
      <div class="chip-row">
        {#each providerList as provider (provider)}
          <span class="chip chip-editable">
            {provider}
            <button
              type="button"
              class="chip-remove-btn"
              aria-label={$t('policy.removeProviderAria', { provider })}
              onclick={() => removeProvider(provider)}
            >
              <Icon name="x" size={11} />
            </button>
          </span>
        {:else}
          <span class="muted small">{$t('policy.providersEmpty')}</span>
        {/each}
      </div>
      {#if availableOptions.length > 0}
        <div class="provider-add-row">
          <select
            class="input input-sm"
            bind:value={providerPick}
            aria-label={$t('policy.pickProviderLabel')}
          >
            <option value="">{$t('policy.pickProviderPlaceholder')}</option>
            {#each availableOptions as option (option)}
              <option value={option}>{option}</option>
            {/each}
          </select>
          <button
            type="button"
            class="btn btn-secondary btn-sm"
            disabled={!providerPick}
            onclick={addPickedProvider}
          >
            <Icon name="plus" size={13} />
            {$t('common.add')}
          </button>
        </div>
      {/if}
      <div class="provider-add-row">
        <input
          class="input input-sm"
          type="text"
          list="guardrail-provider-options"
          bind:value={providerInput}
          placeholder={$t('policy.addProviderPlaceholder')}
          aria-label={$t('policy.addProviderPlaceholder')}
          onkeydown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault();
              addProvidersFromInput();
            }
          }}
        />
        <datalist id="guardrail-provider-options">
          {#each availableProviders as provider (provider)}
            <option value={provider}></option>
          {/each}
        </datalist>
        <button
          type="button"
          class="btn btn-secondary btn-sm"
          disabled={!providerInput.trim()}
          onclick={addProvidersFromInput}
        >
          <Icon name="plus" size={13} />
          {$t('common.add')}
        </button>
      </div>
      <p class="muted small">{$t('policy.providerScopeNote')}</p>
    </section>

    <section class="stack-sm">
      <div class="section-row">
        <h3 class="section-label">{$t('policy.targetLabel')}</h3>
        <HelpTip text={$t('policy.targetHelp')} />
      </div>
      <div class="segmented" role="group" aria-label={$t('policy.targetLabel')}>
        <button
          type="button"
          class={{ segment: true, active: mode === 'existing' }}
          disabled={policies.length === 0}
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
    </section>

    <section class="stack-sm">
      <div class="section-row">
        <h3 class="section-label">{$t('policy.keysLabel')}</h3>
        <div class="row-tight">
          <HelpTip text={$t('policy.keysHelp')} />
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
        <ul class="check-list">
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
                  <span class="muted small">
                    {$t('keys.limitValue', { value: formatUsd(key.limit) })}
                  </span>
                {:else}
                  <span class="muted small">{$t('common.unlimited')}</span>
                {/if}
              </label>
              {#if otherGuardrailsForKey(key.hash).length > 0}
                <div
                  class={{
                    'key-guardrail-note': true,
                    replacing: selectedKeyHashes.includes(key.hash),
                  }}
                >
                  <Icon name="warning" size={12} />
                  <span>
                    {selectedKeyHashes.includes(key.hash)
                      ? $t('policy.keyWillReplace', {
                          guardrails: guardrailNames(otherGuardrailsForKey(key.hash)),
                        })
                      : $t('policy.keyCurrentlyIn', {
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
          <p class="small">{$t('policy.replaceWarningText')}</p>
          <ul class="replace-list">
            {#each replacements as item (item.key.hash)}
              <li>
                <strong>{keyName(item.key)}</strong>: {guardrailNames(item.guardrails)}
              </li>
            {/each}
          </ul>
        </div>
      {:else if selectedKeyHashes.length > 0}
        <p class="muted small">{$t('policy.noReplacements')}</p>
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

    <section class="stack-sm">
      <h3 class="section-label">{$t('policy.diffTitle')}</h3>
      {#if addedProviders.length === 0 && removedProviders.length === 0 && addedKeyHashes.length === 0 && removedKeyHashes.length === 0}
        <p class="muted small">{$t('policy.noChanges')}</p>
      {:else}
        <div class="diff-grid">
          {#if addedProviders.length > 0}
            <div class="diff-col">
              <span class="diff-label diff-add">
                {$t('policy.diffAdded', { count: addedProviders.length })}
              </span>
              <div class="chip-row">
                {#each addedProviders as provider (provider)}
                  <span class="chip chip-add">+ {provider}</span>
                {/each}
              </div>
            </div>
          {/if}
          {#if removedProviders.length > 0}
            <div class="diff-col">
              <span class="diff-label diff-remove">
                {$t('policy.diffRemoved', { count: removedProviders.length })}
              </span>
              <div class="chip-row">
                {#each removedProviders as provider (provider)}
                  <span class="chip chip-remove">− {provider}</span>
                {/each}
              </div>
            </div>
          {/if}
          {#if addedKeyHashes.length > 0}
            <div class="diff-col">
              <span class="diff-label diff-add">
                {$t('policy.keysAdded', { count: addedKeyHashes.length })}
              </span>
              <div class="chip-row">
                {#each addedKeyHashes as hash (hash)}
                  <span class="chip chip-add">+ {keyNameByHash(hash)}</span>
                {/each}
              </div>
            </div>
          {/if}
          {#if removedKeyHashes.length > 0}
            <div class="diff-col">
              <span class="diff-label diff-remove">
                {$t('policy.keysRemoved', { count: removedKeyHashes.length })}
              </span>
              <div class="chip-row">
                {#each removedKeyHashes as hash (hash)}
                  <span class="chip chip-remove">− {keyNameByHash(hash)}</span>
                {/each}
              </div>
            </div>
          {/if}
        </div>
      {/if}
      {#if unchangedCount > 0}
        <p class="muted small">{$t('policy.diffUnchanged', { count: unchangedCount })}</p>
      {/if}
    </section>

    {#if confirmDelete && targetPolicy}
      <div
        class="alert alert-danger stack-sm"
        role="alertdialog"
        aria-label={$t('policy.deleteConfirmTitle')}
      >
        <div>
          <strong>{$t('policy.deleteConfirmTitle')}</strong>
          <p class="small">{$t('policy.deleteConfirmText', { name: targetPolicy.name })}</p>
        </div>
        <div class="row-tight">
          <button
            type="button"
            class="btn btn-secondary btn-sm"
            onclick={() => (confirmDelete = false)}
          >
            {$t('common.cancel')}
          </button>
          <button
            type="button"
            class="btn btn-danger btn-sm"
            disabled={deleting}
            onclick={() => void removePolicy()}
          >
            {$t('policy.deleteConfirmButton')}
          </button>
        </div>
      </div>
    {/if}
  </div>

  {#snippet footer()}
    {#if mode === 'existing' && targetPolicy}
      <button
        type="button"
        class="btn btn-danger-ghost"
        disabled={submitting || deleting}
        onclick={() => (confirmDelete = true)}
      >
        <Icon name="trash" size={14} />
        {$t('policy.deleteButton')}
      </button>
    {/if}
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
      {submitting
        ? $t('common.saving')
        : mode === 'new'
          ? $t('policy.createButton')
          : $t('policy.applyButton')}
    </button>
  {/snippet}
</Modal>
