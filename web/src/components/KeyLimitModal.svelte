<script lang="ts">
  import { get } from 'svelte/store';

  import { t } from '../i18n';
  import { updateKeyLimit, type ApiKey } from '../lib/api';
  import { errorMessageKey } from '../lib/errors';
  import { formatUsd, shortHash } from '../lib/format';
  import { pushToast } from '../lib/stores';
  import HelpTip from './HelpTip.svelte';
  import Modal from './Modal.svelte';

  let {
    open,
    apiKey,
    onclose,
    onupdated,
  }: {
    open: boolean;
    apiKey: ApiKey | null;
    onclose: () => void;
    onupdated: (key: ApiKey) => void;
  } = $props();

  let limitInput = $state('');
  let resetValue = $state('');
  let includeByok = $state(false);
  let saving = $state(false);
  let errorKey = $state('');

  $effect(() => {
    if (!open || !apiKey) return;
    limitInput =
      apiKey.limit === null || apiKey.limit === undefined ? '' : String(apiKey.limit);
    resetValue = apiKey.limit_reset ?? '';
    includeByok = Boolean(apiKey.include_byok_in_limit);
    errorKey = '';
    saving = false;
  });

  async function save(): Promise<void> {
    if (!apiKey) return;
    const trimmed = limitInput.trim();
    let limit: number | null = null;
    if (trimmed !== '') {
      const parsed = Number(trimmed);
      if (!Number.isFinite(parsed)) {
        errorKey = 'errors.key_limit_invalid';
        return;
      }
      limit = parsed;
    }
    saving = true;
    errorKey = '';
    try {
      const result = await updateKeyLimit(apiKey.hash, {
        limit,
        limit_reset: resetValue === '' ? null : resetValue,
        include_byok_in_limit: includeByok,
      });
      onupdated(result.key);
      pushToast(get(t)('keys.savedToast'), 'success');
      onclose();
    } catch (err) {
      errorKey = errorMessageKey(err);
    } finally {
      saving = false;
    }
  }
</script>

<Modal open={open} title={$t('keys.modalTitle')} onclose={onclose} size="sm">
  {#if apiKey}
    <div class="stack">
      <div class="key-summary">
        <span class="key-summary-name">{apiKey.name || apiKey.label || $t('keys.unnamed')}</span>
        <span class="mono muted small">{shortHash(apiKey.hash)}</span>
        {#if apiKey.usage !== null && apiKey.usage !== undefined}
          <span class="muted small">{$t('keys.usageValue', { value: formatUsd(apiKey.usage) })}</span>
        {/if}
      </div>

      {#if errorKey}
        <div class="alert alert-error" role="alert">{$t(errorKey)}</div>
      {/if}

      <label class="field">
        <span class="field-label">
          {$t('keys.modalLimit')}
          <HelpTip text={$t('keys.modalLimitHelp')} />
        </span>
        <input
          class="input"
          type="text"
          inputmode="decimal"
          bind:value={limitInput}
          placeholder={$t('keys.modalLimitPlaceholder')}
          data-autofocus
        />
      </label>

      <label class="field">
        <span class="field-label">
          {$t('keys.modalReset')}
          <HelpTip text={$t('keys.modalResetHelp')} />
        </span>
        <select class="input" bind:value={resetValue}>
          <option value="">{$t('keys.resetNone')}</option>
          <option value="daily">{$t('keys.resetDaily')}</option>
          <option value="weekly">{$t('keys.resetWeekly')}</option>
          <option value="monthly">{$t('keys.resetMonthly')}</option>
        </select>
      </label>

      <label class="check-row check-row-plain">
        <input type="checkbox" bind:checked={includeByok} />
        <span class="check-row-main">
          <span class="check-row-title">{$t('keys.modalByok')}</span>
          <span class="muted small">{$t('keys.modalByokHelp')}</span>
        </span>
      </label>
    </div>
  {/if}

  {#snippet footer()}
    <button type="button" class="btn btn-secondary" onclick={onclose}>
      {$t('common.cancel')}
    </button>
    <button
      type="button"
      class="btn btn-primary"
      disabled={saving || !apiKey}
      onclick={() => void save()}
    >
      {saving ? $t('common.saving') : $t('common.save')}
    </button>
  {/snippet}
</Modal>
