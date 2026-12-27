<script lang="ts">
  import { onMount } from 'svelte';
  import { get } from 'svelte/store';

  import HelpTip from '../components/HelpTip.svelte';
  import Icon from '../components/Icon.svelte';
  import KeyLimitModal from '../components/KeyLimitModal.svelte';
  import Modal from '../components/Modal.svelte';
  import PolicyModal from '../components/PolicyModal.svelte';
  import { t } from '../i18n';
  import { deletePolicy, type ApiKey, type Policy } from '../lib/api';
  import { errorMessageKey } from '../lib/errors';
  import { formatUsd, shortHash } from '../lib/format';
  import {
    loadPolicyOverview,
    policyError,
    policyLoading,
    policyOverview,
    removeCachedPolicy,
    updateCachedApiKey,
  } from '../lib/policyData';
  import { pushToast } from '../lib/stores';

  let overview = $derived($policyOverview);
  let loading = $derived($policyLoading);
  let errorKey = $derived($policyError ? errorMessageKey($policyError) : '');

  let editingKey = $state<ApiKey | null>(null);
  let keyModalOpen = $state(false);

  let deletingPolicy = $state<Policy | null>(null);
  let deleteModalOpen = $state(false);
  let deleteErrorKey = $state('');
  let deleting = $state(false);

  let guardrailModalOpen = $state(false);
  let guardrailModalMode = $state<'existing' | 'new' | null>(null);
  let guardrailModalPolicyId = $state<string | null>(null);
  let guardrailModalSync = $state(false);

  onMount(() => {
    void loadPolicyOverview();
    const onKeyChanged = (): void => {
      void loadPolicyOverview({ force: true });
    };
    window.addEventListener('orwatch:key-changed', onKeyChanged);
    return () => window.removeEventListener('orwatch:key-changed', onKeyChanged);
  });

  function openEdit(key: ApiKey): void {
    editingKey = key;
    keyModalOpen = true;
  }

  function handleKeyUpdated(updated: ApiKey): void {
    updateCachedApiKey(updated);
  }

  function openNewGuardrail(): void {
    guardrailModalMode = 'new';
    guardrailModalPolicyId = null;
    guardrailModalSync = false;
    guardrailModalOpen = true;
  }

  function openEditGuardrail(policy: Policy): void {
    guardrailModalMode = 'existing';
    guardrailModalPolicyId = policy.id;
    guardrailModalSync = true;
    guardrailModalOpen = true;
  }

  function handleGuardrailApplied(): void {
    guardrailModalOpen = false;
    void loadPolicyOverview({ force: true });
  }

  function handleGuardrailDeleted(): void {
    guardrailModalOpen = false;
    void loadPolicyOverview({ force: true });
  }

  function openDelete(policy: Policy): void {
    deletingPolicy = policy;
    deleteErrorKey = '';
    deleteModalOpen = true;
  }

  function closeDelete(): void {
    deleteModalOpen = false;
    deletingPolicy = null;
    deleteErrorKey = '';
  }

  async function confirmDelete(): Promise<void> {
    if (!deletingPolicy) return;
    deleting = true;
    deleteErrorKey = '';
    try {
      await deletePolicy(deletingPolicy.id);
      removeCachedPolicy(deletingPolicy.id);
      pushToast(get(t)('keys.policyDeleted'), 'success');
      closeDelete();
      await loadPolicyOverview({ force: true });
    } catch (err) {
      deleteErrorKey = errorMessageKey(err);
    } finally {
      deleting = false;
    }
  }

  function policiesForHash(hash: string): Policy[] {
    return overview?.policies.filter((policy) => policy.api_key_hashes.includes(hash)) ?? [];
  }

  function keyName(hash: string): string {
    const key = overview?.keys.find((item) => item.hash === hash);
    return key ? key.name || key.label || shortHash(hash) : shortHash(hash);
  }

  function resetLabel(value: string | null | undefined): string {
    if (value === 'daily') return get(t)('keys.resetDaily');
    if (value === 'weekly') return get(t)('keys.resetWeekly');
    if (value === 'monthly') return get(t)('keys.resetMonthly');
    return get(t)('keys.resetNone');
  }

  function keyNameFor(key: ApiKey): string {
    return key.name || key.label || get(t)('keys.unnamed');
  }
</script>

<section class="view stack">
  <header class="view-header">
    <div>
      <h1>{$t('view.keys.title')}</h1>
      <p class="lead">{$t('view.keys.description')}</p>
    </div>
    <div class="row-tight">
      <HelpTip text={$t('keys.helpPermissions')} />
      <a
        class="btn btn-secondary btn-sm"
        href="https://openrouter.ai/workspaces/default/keys"
        target="_blank"
        rel="noopener noreferrer"
      >
        {$t('keys.createKeyLink')}
        <Icon name="external" size={14} />
      </a>
      <HelpTip text={$t('keys.refreshHelp')} trigger="span">
        <button
          type="button"
          class="btn btn-secondary btn-sm"
          disabled={loading}
          onclick={() => void loadPolicyOverview({ force: true })}
        >
          <span class={{ spin: loading }}><Icon name="refresh" size={14} /></span>
          {$t('common.refresh')}
        </button>
      </HelpTip>
    </div>
  </header>

  {#if loading && !overview}
    <div class="panel skeleton-panel" aria-busy="true">
      <div class="skeleton skeleton-line wide"></div>
      <div class="skeleton skeleton-line"></div>
      <div class="skeleton skeleton-line"></div>
    </div>
  {:else if errorKey && !overview}
    <div class="panel stack-sm">
      {#if errorKey === 'errors.management_key_missing'}
        <div class="callout">
          <div class="callout-icon"><Icon name="key" size={18} /></div>
          <div class="stack-xs">
            <strong>{$t('keys.noKeyTitle')}</strong>
            <p class="muted small">{$t('keys.noKeyDescription')}</p>
          </div>
        </div>
        <div>
          <button
            type="button"
            class="btn btn-primary btn-sm"
            onclick={() => (window.location.hash = '#/settings')}
          >
            {$t('keys.goToSettings')}
          </button>
        </div>
      {:else}
        <div class="alert alert-error" role="alert">{$t(errorKey)}</div>
        <div>
          <button
            type="button"
            class="btn btn-secondary btn-sm"
            onclick={() => void loadPolicyOverview({ force: true })}
          >
            {$t('common.retry')}
          </button>
        </div>
      {/if}
    </div>
  {:else if overview}
    {#if errorKey}
      <div class="alert alert-error" role="alert">{$t(errorKey)}</div>
    {/if}
    {#if overview.warnings.length > 0}
      <div class="alert alert-warning" role="status">
        {#each overview.warnings as warning (warning.code)}
          <div>{warning.message}</div>
        {/each}
      </div>
    {/if}

    <section class="panel">
      <div class="panel-header">
        <div class="row-tight">
          <h2>{$t('keys.keysTitle')}</h2>
          <HelpTip text={$t('keys.keysHelp')} />
        </div>
        <span class="muted small">{$t('keys.keyCount', { count: overview.keys.length })}</span>
      </div>
      {#if overview.keys.length === 0}
        <div class="empty-inline">{$t('keys.noKeys')}</div>
      {:else}
        <div class="table-wrap">
          <table class="data-table keys-table">
            <thead>
              <tr>
                <th>{$t('keys.colName')}</th>
                <th>{$t('keys.colLimit')}</th>
                <th>{$t('keys.colReset')}</th>
                <th>{$t('keys.colUsage')}</th>
                <th>{$t('keys.colPolicies')}</th>
                <th><span class="sr-only">{$t('keys.colActions')}</span></th>
              </tr>
            </thead>
            <tbody>
              {#each overview.keys as key (key.hash)}
                <tr>
                  <td>
                    <div class="cell-stack">
                      <strong>{keyNameFor(key)}</strong>
                      <span class="muted small">
                        {#if key.label && key.name && key.label !== key.name}
                          {key.label} ·
                        {/if}
                        <span class="mono">{shortHash(key.hash)}</span>
                      </span>
                    </div>
                  </td>
                  <td>
                    {#if key.limit === null || key.limit === undefined}
                      <span class="muted">{$t('common.unlimited')}</span>
                    {:else}
                      <div class="cell-stack">
                        <strong>{formatUsd(key.limit)}</strong>
                        {#if key.limit_remaining !== null && key.limit_remaining !== undefined}
                          <span class="muted small">
                            {$t('keys.remaining', { value: formatUsd(key.limit_remaining) })}
                          </span>
                        {/if}
                      </div>
                    {/if}
                  </td>
                  <td>{resetLabel(key.limit_reset)}</td>
                  <td>
                    <div class="cell-stack">
                      <span>{formatUsd(key.usage ?? 0)}</span>
                      {#if key.usage_daily !== null && key.usage_daily !== undefined}
                        <span class="muted small">
                          {$t('keys.usageToday', { value: formatUsd(key.usage_daily) })}
                        </span>
                      {/if}
                    </div>
                  </td>
                  <td>
                    {#if policiesForHash(key.hash).length === 0}
                      <span class="muted small">{$t('keys.unassigned')}</span>
                    {:else}
                      <div class="chip-row">
                        {#each policiesForHash(key.hash) as policy (policy.id)}
                          <span class={{ badge: true, 'badge-warning': policy.is_legacy_mapped }}>
                            {policy.name}
                          </span>
                        {/each}
                      </div>
                    {/if}
                  </td>
                  <td class="cell-actions">
                    <button
                      type="button"
                      class="btn btn-secondary btn-sm"
                      aria-label={$t('keys.editAria', { name: keyNameFor(key) })}
                      onclick={() => openEdit(key)}
                    >
                      <Icon name="edit" size={14} />
                      {$t('keys.editLimit')}
                    </button>
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    </section>

    <section class="panel">
      <div class="panel-header">
        <div class="row-tight">
          <h2>{$t('keys.policiesTitle')}</h2>
          <HelpTip text={$t('keys.policiesHelp')} />
        </div>
        <div class="row-tight">
          <span class="muted small">
            {overview.policies.length === 1
              ? $t('keys.policyCountOne')
              : $t('keys.policyCount', { count: overview.policies.length })}
          </span>
          <button type="button" class="btn btn-primary btn-sm" onclick={openNewGuardrail}>
            <Icon name="plus" size={14} />
            {$t('policy.newButton')}
          </button>
        </div>
      </div>
      {#if overview.policies.length === 0}
        <div class="empty-inline">{$t('keys.noPolicies')}</div>
      {:else}
        <div class="policy-list">
          {#each overview.policies as policy (policy.id)}
            <div class="policy-row">
              <div class="policy-main">
                <div class="row-tight">
                  <strong>{policy.name}</strong>
                  {#if policy.is_legacy_mapped}
                    <span class="badge badge-warning">{$t('policy.legacyTag')}</span>
                  {/if}
                </div>
                <div class="chip-row">
                  {#each policy.allowed_providers as provider (provider)}
                    <span class="chip chip-static">{provider}</span>
                  {:else}
                    <span class="muted small">—</span>
                  {/each}
                </div>
                <span class="muted small">
                  {$t('keys.assignedKeys', {
                    keys:
                      policy.api_key_hashes.length > 0
                        ? policy.api_key_hashes.map(keyName).join(', ')
                        : $t('keys.noneAssigned'),
                  })}
                </span>
              </div>
              <div class="row-tight">
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  aria-label={$t('policy.editAria', { name: policy.name })}
                  onclick={() => openEditGuardrail(policy)}
                >
                  <Icon name="edit" size={14} />
                  {$t('common.edit')}
                </button>
                <button
                  type="button"
                  class="btn btn-danger-ghost btn-sm"
                  aria-label={$t('keys.deletePolicyAria', { name: policy.name })}
                  onclick={() => openDelete(policy)}
                >
                  <Icon name="trash" size={14} />
                  {$t('keys.deletePolicy')}
                </button>
              </div>
            </div>
          {/each}
        </div>
      {/if}
    </section>
  {/if}
</section>

<KeyLimitModal
  open={keyModalOpen}
  apiKey={editingKey}
  onclose={() => {
    keyModalOpen = false;
    editingKey = null;
  }}
  onupdated={handleKeyUpdated}
/>

<PolicyModal
  open={guardrailModalOpen}
  providers={[]}
  availableProviders={[]}
  keys={overview?.keys ?? []}
  policies={overview?.policies ?? []}
  initialPolicyId={guardrailModalPolicyId}
  initialMode={guardrailModalMode}
  syncFromPolicy={guardrailModalSync}
  modelName={null}
  onclose={() => (guardrailModalOpen = false)}
  onapplied={handleGuardrailApplied}
  ondeleted={handleGuardrailDeleted}
/>

<Modal
  open={deleteModalOpen}
  title={$t('keys.deletePolicyTitle')}
  onclose={closeDelete}
  size="sm"
>
  {#if deleteErrorKey}
    <div class="alert alert-error" role="alert">{$t(deleteErrorKey)}</div>
  {/if}
  {#if deletingPolicy}
    <div class="stack-sm">
      <p>{$t('keys.deletePolicyConfirm', { name: deletingPolicy.name })}</p>
      {#if deletingPolicy.is_legacy_mapped}
        <div class="alert alert-warning">{$t('keys.deleteLegacyNote')}</div>
      {/if}
    </div>
  {/if}
  {#snippet footer()}
    <button type="button" class="btn btn-secondary" onclick={closeDelete}>
      {$t('common.cancel')}
    </button>
    <button
      type="button"
      class="btn btn-danger"
      disabled={deleting}
      onclick={() => void confirmDelete()}
    >
      {deleting ? $t('keys.deletingPolicy') : $t('keys.deletePolicy')}
    </button>
  {/snippet}
</Modal>
