<script lang="ts">
  import Icon from './Icon.svelte';
  import Modal from './Modal.svelte';
  import { LOCALES, locale, setLocale, t, type Locale } from '../i18n';

  let { open, onclose }: { open: boolean; onclose: () => void } = $props();

  let query = $state('');

  let filtered = $derived.by(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return LOCALES;
    return LOCALES.filter((item) =>
      [item.code, item.label, item.nativeLabel, item.short].some((value) =>
        value.toLowerCase().includes(needle),
      ),
    );
  });

  $effect(() => {
    if (open) query = '';
  });

  function choose(code: Locale): void {
    setLocale(code);
    onclose();
  }
</script>

<Modal open={open} title={$t('language.title')} onclose={onclose} size="md">
  <div class="stack-sm">
    <p class="muted small language-modal-help">{$t('language.help')}</p>
    <label class="field">
      <span class="field-label">{$t('language.searchLabel')}</span>
      <input
        class="input"
        type="search"
        bind:value={query}
        placeholder={$t('language.searchPlaceholder')}
        autocomplete="off"
        spellcheck="false"
      />
    </label>

    {#if filtered.length === 0}
      <div class="empty-inline">{$t('language.noResults')}</div>
    {:else}
      <div class="language-list" role="list">
        {#each filtered as item (item.code)}
          <button
            type="button"
            class={{ 'language-option': true, active: $locale === item.code }}
            aria-pressed={$locale === item.code}
            onclick={() => choose(item.code)}
          >
            <span class="language-flag" aria-hidden="true">{item.flag}</span>
            <span class="language-option-text">
              <span class="language-native">{item.nativeLabel}</span>
              <span class="muted small">{item.label} · {item.code}</span>
            </span>
            <span class="language-short mono">{item.short}</span>
            {#if $locale === item.code}
              <span class="language-check"><Icon name="check" size={15} /></span>
            {/if}
          </button>
        {/each}
      </div>
    {/if}

    <p class="muted small">{$t('language.fallbackNote')}</p>
  </div>
</Modal>
