<script lang="ts">
  import { onMount } from 'svelte';
  import { get } from 'svelte/store';

  import CommandPalette from './components/CommandPalette.svelte';
  import HelpTip from './components/HelpTip.svelte';
  import Icon from './components/Icon.svelte';
  import LanguageModal from './components/LanguageModal.svelte';
  import LogoMark from './components/LogoMark.svelte';
  import LogoWordmark from './components/LogoWordmark.svelte';
  import ToastHost from './components/ToastHost.svelte';
  import { locale, localeInfo, t } from './i18n';
  import { getCredits, type Credits } from './lib/api';
  import { errorCode } from './lib/errors';
  import { formatUsd } from './lib/format';
  import { refreshQuickstarts } from './lib/quickstarts';
  import {
    commandPaletteOpen,
    creditsRefreshMinutes,
    languageModalOpen,
    pushToast,
  } from './lib/stores';
  import AnalyzeView from './views/AnalyzeView.svelte';
  import KeysView from './views/KeysView.svelte';
  import SettingsView from './views/SettingsView.svelte';

  type View = 'analyze' | 'keys' | 'settings';
  type Health = 'checking' | 'online' | 'offline';

  const VIEWS: View[] = ['analyze', 'keys', 'settings'];

  let view = $state<View>(readView());
  let health = $state<Health>('checking');
  let version = $state('');
  let credits = $state<Credits | null>(null);
  let creditsLoading = $state(true);
  let creditsError = $state<unknown>(null);
  let creditsTimer: number | undefined;

  let creditsErrorCode = $derived(creditsError ? errorCode(creditsError) : '');
  let currentLocale = $derived(localeInfo($locale));
  let creditsTooltip = $derived(
    credits
      ? $t('credits.tooltip', {
          total: formatUsd(credits.total_credits),
          usage: formatUsd(credits.total_usage),
        })
      : $t('credits.unavailable'),
  );
  let healthLabel = $derived(
    health === 'online'
      ? $t('status.online')
      : health === 'offline'
        ? $t('status.offline')
        : $t('status.checking'),
  );

  function readView(): View {
    if (typeof window === 'undefined') return 'analyze';
    const hash = window.location.hash.replace(/^#\/?/, '');
    return hash === 'keys' || hash === 'settings' ? hash : 'analyze';
  }

  function navigate(next: View): void {
    view = next;
    window.location.hash = `#/${next}`;
  }

  async function checkHealth(): Promise<void> {
    try {
      const response = await fetch('/api/health');
      if (!response.ok) throw new Error('unhealthy');
      const payload: { status?: string; version?: string } = await response.json();
      version = payload.version ?? '';
      health = payload.status === 'ok' ? 'online' : 'offline';
    } catch {
      health = 'offline';
    }
  }

  async function loadCredits(notify = false): Promise<void> {
    creditsLoading = true;
    try {
      credits = await getCredits();
      creditsError = null;
      if (notify) pushToast(get(t)('credits.refreshedToast'), 'success');
    } catch (err) {
      credits = null;
      creditsError = err;
      if (notify) pushToast(get(t)('credits.unavailable'), 'error');
    } finally {
      creditsLoading = false;
    }
  }

  function onCreditsClick(): void {
    if (creditsErrorCode === 'management_key_missing') {
      navigate('settings');
    } else {
      void loadCredits();
    }
  }

  function scheduleCreditsRefresh(minutes: number): void {
    if (creditsTimer) window.clearInterval(creditsTimer);
    const intervalMinutes = Math.min(1440, Math.max(1, Math.round(minutes)));
    creditsTimer = window.setInterval(
      () => {
        void loadCredits();
      },
      intervalMinutes * 60_000,
    );
  }

  onMount(() => {
    void checkHealth();
    void loadCredits();
    void refreshQuickstarts();

    const unsubscribeCreditsInterval = creditsRefreshMinutes.subscribe((minutes) => {
      scheduleCreditsRefresh(minutes);
    });

    const onHashChange = (): void => {
      view = readView();
    };
    const onKeyChanged = (): void => {
      void loadCredits();
    };
    const onKeydown = (event: KeyboardEvent): void => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        commandPaletteOpen.update((open) => !open);
      }
    };

    window.addEventListener('hashchange', onHashChange);
    window.addEventListener('orwatch:key-changed', onKeyChanged);
    window.addEventListener('keydown', onKeydown);
    return () => {
      if (creditsTimer) window.clearInterval(creditsTimer);
      unsubscribeCreditsInterval();
      window.removeEventListener('hashchange', onHashChange);
      window.removeEventListener('orwatch:key-changed', onKeyChanged);
      window.removeEventListener('keydown', onKeydown);
    };
  });
</script>

<div class="app">
  <div class="app-header">
    <header class="topbar">
      <div class="topbar-inner">
        <button
          class="brand"
          type="button"
          onclick={() => navigate('analyze')}
          aria-label={$t('app.title')}
        >
          <span class="brand-mark" aria-hidden="true">
            <LogoMark />
          </span>
          <span class="brand-wordmark" aria-hidden="true">
            <LogoWordmark />
          </span>
        </button>

        <button
          type="button"
          class="global-search"
          onclick={() => commandPaletteOpen.set(true)}
        >
          <Icon name="search" size={15} />
          <span class="global-search-text">{$t('search.trigger')}</span>
          <kbd class="kbd">Ctrl K</kbd>
        </button>

        <div class="topbar-meta">
          <div class="credits-group">
            <HelpTip text={creditsTooltip} trigger="span">
              <button
                type="button"
                class={{ 'credits-pill': true, 'credits-warn': creditsErrorCode === 'management_key_missing' }}
                onclick={onCreditsClick}
              >
                <span class="credits-label">{$t('credits.label')}</span>
                {#if creditsLoading && !credits}
                  <span class="credits-value">…</span>
                {:else if credits}
                  <span class="credits-value">{formatUsd(credits.balance)}</span>
                {:else if creditsErrorCode === 'management_key_missing'}
                  <span class="credits-value">{$t('credits.connect')}</span>
                {:else}
                  <span class="credits-value">—</span>
                {/if}
              </button>
            </HelpTip>
            <HelpTip text={$t('credits.refreshTitle', { minutes: $creditsRefreshMinutes })} trigger="span">
              <button
                type="button"
                class={{ 'icon-btn credits-refresh-btn': true, refreshing: creditsLoading }}
                aria-label={$t('credits.refreshAria')}
                disabled={creditsLoading || creditsErrorCode === 'management_key_missing'}
                onclick={() => void loadCredits(true)}
              >
                <span class={{ spin: creditsLoading }}><Icon name="refresh" size={14} /></span>
              </button>
            </HelpTip>
          </div>

          <HelpTip
            text={$t('language.buttonTitle', { language: currentLocale.nativeLabel })}
            trigger="span"
          >
            <button
              type="button"
              class="language-trigger"
              aria-label={$t('language.buttonTitle', { language: currentLocale.nativeLabel })}
              onclick={() => languageModalOpen.set(true)}
            >
              <span class="language-trigger-flag" aria-hidden="true">{currentLocale.flag}</span>
              <span class="language-trigger-code mono">{currentLocale.short}</span>
              <Icon name="chevron-down" size={12} />
            </button>
          </HelpTip>

          <HelpTip text={$t('nav.settings')} trigger="span">
            <button
              type="button"
              class="icon-btn"
              aria-label={$t('nav.settings')}
              onclick={() => navigate('settings')}
            >
              <Icon name="sliders" size={17} />
            </button>
          </HelpTip>
        </div>
      </div>
    </header>

    <nav class="subnav" aria-label={$t('nav.aria')}>
      <div class="subnav-inner">
        {#each VIEWS as item (item)}
          <button
            type="button"
            class={{ 'nav-item': true, active: view === item }}
            aria-current={view === item ? 'page' : undefined}
            onclick={() => navigate(item)}
          >
            {$t(`nav.${item}`)}
          </button>
        {/each}
      </div>
    </nav>
  </div>

  <main class="main">
    {#key view}
      <div class="view-stage">
        {#if view === 'analyze'}
          <AnalyzeView />
        {:else if view === 'keys'}
          <KeysView />
        {:else}
          <SettingsView {version} />
        {/if}
      </div>
    {/key}
  </main>

  <footer class="footer">
    <span>{$t('footer.unofficial')}</span>
    <span class="footer-meta">
      <HelpTip text={healthLabel} trigger="span">
        <span
          class={{
            'health-dot': true,
            online: health === 'online',
            offline: health === 'offline',
          }}
          role="status"
          aria-label={healthLabel}
        ></span>
      </HelpTip>
      {#if version}
        <span class="mono">v{version}</span>
      {/if}
    </span>
  </footer>
</div>

<CommandPalette />
<LanguageModal open={$languageModalOpen} onclose={() => languageModalOpen.set(false)} />
<ToastHost />
