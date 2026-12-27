<script lang="ts">

  import { t } from '../i18n';
  import { dismissToast, toasts } from '../lib/stores';
  import Icon from './Icon.svelte';
</script>

<div class="toast-host" aria-live="polite" aria-atomic="false">
  {#each $toasts as toast (toast.id)}
    <div class="toast toast-{toast.kind}" role="status">
      <Icon
        name={toast.kind === 'success' ? 'check' : toast.kind === 'error' ? 'warning' : 'info'}
        size={15}
      />
      <span>{toast.message}</span>
      <button
        type="button"
        class="toast-close"
        aria-label={$t('common.close')}
        onclick={() => dismissToast(toast.id)}
      >
        <Icon name="x" size={13} />
      </button>
    </div>
  {/each}
</div>
