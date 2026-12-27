<script lang="ts">
  import { onMount } from 'svelte';
  import { get } from 'svelte/store';

  import HelpTip from '../components/HelpTip.svelte';
  import Icon from '../components/Icon.svelte';
  import { locale, localeInfo, t } from '../i18n';
  import {
    getPermissions,
    getSettings,
    updateSettings,
    type PermissionsResponse,
    type SettingsResponse,
    type StorageKind,
  } from '../lib/api';
  import { errorMessageKey } from '../lib/errors';
  import {
    accent,
    autoRefresh,
    creditsRefreshMinutes,
    customAccent,
    customBackground,
    languageModalOpen,
    notifyKeyChanged,
    pushToast,
    setCreditsRefreshMinutes,
    setCustomAccent,
    setCustomBackground,
    theme,
    type Accent,
    type Theme,
  } from '../lib/stores';

  let { version = '' }: { version?: string } = $props();

  const CLI_GUIDE = String.raw`# OpenRouter Watch CLI - local, JSON-friendly, no running server required.

# Account and models
openrouter-watch auth status --json
openrouter-watch credits --json
openrouter-watch models search "deepseek" --json
openrouter-watch providers deepseek/deepseek-v4.1-flash-1214 --sort effective-input --json

# Guardrails: preview first, then apply with --yes
openrouter-watch policies apply \
  --policy "My Provider Lock" \
  --providers modelrun,fireworks \
  --keys "Production Key" \
  --dry-run --json

openrouter-watch policies apply \
  --policy "My Provider Lock" \
  --providers modelrun,fireworks \
  --keys "Production Key" \
  --yes --json

# API key credit limits
openrouter-watch keys set-limit "Production Key" --limit 25 --reset monthly --yes --json

# Every command supports --json and returns {"ok": true, "data": ...}
# or {"ok": false, "error": {"code": ..., "message": ...}}.
`;

  const MIT_LICENSE = `MIT License

Copyright (c) 2026 OpenRouter Watch contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.`;

  let settings = $state<SettingsResponse | null>(null);
  let permissions = $state<PermissionsResponse | null>(null);
  let loading = $state(true);
  let errorKey = $state('');

  let newKey = $state('');
  let savingKey = $state(false);
  let removingKey = $state(false);
  let keyErrorKey = $state('');

  let permissionsLoading = $state(false);
  let permissionsErrorKey = $state('');
  let currentThemeBackground = $state('#1e232b');
  let currentLocale = $derived(localeInfo($locale));

  $effect(() => {
    $theme;
    $customBackground;
    if (typeof document === 'undefined') return;
    currentThemeBackground =
      getComputedStyle(document.documentElement).getPropertyValue('--bg').trim() || '#1e232b';
  });

  const THEMES: { value: Theme; icon: string; labelKey: string }[] = [
    { value: 'system', icon: 'monitor', labelKey: 'settings.themeSystem' },
    { value: 'light', icon: 'sun', labelKey: 'settings.themeLight' },
    { value: 'muted', icon: 'cloud', labelKey: 'settings.themeMuted' },
    { value: 'dark', icon: 'moon', labelKey: 'settings.themeDark' },
  ];

  const ACCENTS: {
    value: Accent;
    labelKey: string;
    colors: [string, string, string];
  }[] = [
    { value: 'purple', labelKey: 'settings.accentPurple', colors: ['#6d28d9', '#0e7490', '#be185d'] },
    { value: 'emerald', labelKey: 'settings.accentEmerald', colors: ['#047857', '#1d4ed8', '#b45309'] },
    { value: 'blue', labelKey: 'settings.accentBlue', colors: ['#1d4ed8', '#0f766e', '#be185d'] },
    { value: 'orange', labelKey: 'settings.accentOrange', colors: ['#c2410c', '#0e7490', '#6d28d9'] },
    { value: 'amber', labelKey: 'settings.accentAmber', colors: ['#a16207', '#1d4ed8', '#6d28d9'] },
    { value: 'rose', labelKey: 'settings.accentRose', colors: ['#be123c', '#0f766e', '#4338ca'] },
  ];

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

  async function copyCliGuide(): Promise<void> {
    try {
      await writeClipboard(CLI_GUIDE);
      pushToast(get(t)('settings.cliCopied'), 'success');
    } catch {
      pushToast(get(t)('analyze.copyFailed'), 'error');
    }
  }

  async function loadPermissions(): Promise<void> {
    permissionsLoading = true;
    permissionsErrorKey = '';
    try {
      permissions = await getPermissions();
    } catch (err) {
      permissionsErrorKey = errorMessageKey(err);
    } finally {
      permissionsLoading = false;
    }
  }

  async function load(): Promise<void> {
    loading = true;
    errorKey = '';
    try {
      const [settingsResult, permissionsResult] = await Promise.all([
        getSettings(),
        getPermissions(),
      ]);
      settings = settingsResult;
      permissions = permissionsResult;
    } catch (err) {
      errorKey = errorMessageKey(err);
    } finally {
      loading = false;
    }
  }

  onMount(() => {
    void load();
    const onKeyChanged = (): void => {
      void load();
    };
    window.addEventListener('orwatch:key-changed', onKeyChanged);
    return () => window.removeEventListener('orwatch:key-changed', onKeyChanged);
  });

  async function saveKey(): Promise<void> {
    const value = newKey.trim();
    if (!value) return;
    savingKey = true;
    keyErrorKey = '';
    try {
      settings = await updateSettings({ management_key: value });
      newKey = '';
      pushToast(get(t)('settings.keySaved'), 'success');
      notifyKeyChanged();
      await loadPermissions();
    } catch (err) {
      keyErrorKey = errorMessageKey(err);
    } finally {
      savingKey = false;
    }
  }

  async function removeKey(): Promise<void> {
    removingKey = true;
    keyErrorKey = '';
    try {
      settings = await updateSettings({ management_key: null });
      pushToast(get(t)('settings.keyRemoved'), 'success');
      notifyKeyChanged();
      await loadPermissions();
    } catch (err) {
      keyErrorKey = errorMessageKey(err);
    } finally {
      removingKey = false;
    }
  }

  function storageLabel(value: StorageKind): string {
    if (value === 'keyring') return get(t)('settings.storageKeyring');
    if (value === 'env') return get(t)('settings.storageEnv');
    if (value === 'file') return get(t)('settings.storageFile');
    return get(t)('settings.storageNone');
  }

  function permissionError(code: string | null): string {
    if (!code) return '';
    const key = `errors.${code}`;
    const translated = get(t)(key);
    return translated === key ? code : translated;
  }

  function updateCreditsMinutes(event: Event): void {
    const raw = (event.currentTarget as HTMLInputElement).value;
    if (raw.trim() === '') return;
    const value = Number(raw);
    if (Number.isFinite(value)) {
      setCreditsRefreshMinutes(value);
      (event.currentTarget as HTMLInputElement).value = String(
        Math.min(1440, Math.max(1, Math.round(value))),
      );
    }
  }
</script>

<section class="view stack">
  <header class="view-header">
    <div>
      <h1>{$t('view.settings.title')}</h1>
      <p class="lead">{$t('view.settings.description')}</p>
    </div>
    <a
      class="btn btn-secondary btn-sm"
      href="https://openrouter.ai/workspaces/default/keys"
      target="_blank"
      rel="noopener noreferrer"
    >
      {$t('settings.openRouterKeys')}
      <Icon name="external" size={14} />
    </a>
  </header>

  {#if loading && !settings}
    <div class="panel skeleton-panel" aria-busy="true">
      <div class="skeleton skeleton-line wide"></div>
      <div class="skeleton skeleton-line"></div>
    </div>
  {:else if errorKey}
    <div class="panel stack-sm">
      <div class="alert alert-error" role="alert">{$t(errorKey)}</div>
      <div>
        <button type="button" class="btn btn-secondary btn-sm" onclick={() => void load()}>
          {$t('common.retry')}
        </button>
      </div>
    </div>
  {:else if settings}
    <section class="panel stack">
      <div class="panel-header">
        <div class="row-tight">
          <h2>{$t('settings.keySection')}</h2>
          <HelpTip text={$t('settings.securityNote')} />
          <a
            class="link small"
            href="https://openrouter.ai/settings/management-keys"
            target="_blank"
            rel="noopener noreferrer"
          >
            {$t('settings.managementKeysLink')}
            <Icon name="external" size={13} />
          </a>
        </div>
        <span
          class={{
            badge: true,
            'badge-success': settings.management_key.configured,
            'badge-neutral': !settings.management_key.configured,
          }}
        >
          {settings.management_key.configured ? $t('settings.configured') : $t('settings.notConfigured')}
        </span>
      </div>

      {#if settings.management_key.configured}
        <dl class="meta-grid">
          <div>
            <dt>{$t('settings.maskedKey')}</dt>
            <dd class="mono">{settings.management_key.masked ?? '—'}</dd>
          </div>
          <div>
            <dt>{$t('settings.storageLabel')}</dt>
            <dd>{storageLabel(settings.management_key.storage)}</dd>
          </div>
        </dl>
      {:else}
        <p class="muted small">{$t('settings.noKeyNote')}</p>
      {/if}

      {#if settings.management_key.storage === 'file'}
        <div class="alert alert-warning">
          <Icon name="warning" size={15} />
          <span>{$t('settings.fileFallbackWarning')}</span>
        </div>
      {:else if settings.management_key.storage === 'env'}
        <div class="alert alert-info">
          <Icon name="info" size={15} />
          <span>{$t('settings.envOverrideNote')}</span>
        </div>
      {/if}

      {#if keyErrorKey}
        <div class="alert alert-error" role="alert">{$t(keyErrorKey)}</div>
      {/if}

      <form
        class="stack-sm"
        onsubmit={(event) => {
          event.preventDefault();
          void saveKey();
        }}
      >
        <label class="field">
          <span class="field-label">
            {$t('settings.keyInputLabel')}
            <HelpTip text={$t('settings.keyInputHelp')} />
          </span>
          <input
            class="input"
            type="password"
            bind:value={newKey}
            placeholder={$t('settings.keyInputPlaceholder')}
            autocomplete="off"
            spellcheck="false"
          />
        </label>
        <div class="row-tight">
          <button type="submit" class="btn btn-primary" disabled={savingKey || !newKey.trim()}>
            {savingKey ? $t('common.saving') : $t('settings.saveKey')}
          </button>
          {#if settings.management_key.configured && settings.management_key.storage !== 'env'}
            <button
              type="button"
              class="btn btn-danger-ghost"
              disabled={removingKey || savingKey}
              onclick={() => void removeKey()}
            >
              {$t('settings.removeKey')}
            </button>
          {/if}
        </div>
      </form>
    </section>

    <section class="panel stack-sm">
      <div class="panel-header">
        <div class="row-tight">
          <h2>{$t('settings.permissionsSection')}</h2>
          <HelpTip text={$t('settings.permissionsHelp')} />
        </div>
        <button
          type="button"
          class="btn btn-secondary btn-sm"
          disabled={permissionsLoading}
          onclick={() => void loadPermissions()}
        >
          <span class={{ spin: permissionsLoading }}><Icon name="refresh" size={14} /></span>
          {$t('common.refresh')}
        </button>
      </div>
      <p class="muted small">{$t('settings.permissionsDescription')}</p>
      {#if permissionsErrorKey}
        <div class="alert alert-error" role="alert">{$t(permissionsErrorKey)}</div>
      {:else if permissions}
        <ul class="perm-list">
          {#each [
            { key: 'credits_read', label: $t('settings.permCredits'), check: permissions.checks.credits_read },
            { key: 'keys_read', label: $t('settings.permKeysRead'), check: permissions.checks.keys_read },
            { key: 'policies_read', label: $t('settings.permPoliciesRead'), check: permissions.checks.policies_read },
          ] as row (row.key)}
            <li class="perm-row">
              <span class="perm-name">{$t('settings.permLabel')} {row.label}</span>
              {#if row.check.ok}
                <span class="perm-status ok"><Icon name="check" size={14} /> {$t('settings.permAllowed')}</span>
              {:else}
                <span class="perm-status denied">
                  <Icon name="x" size={14} />
                  {$t('settings.permDenied')}
                  {#if row.check.error}
                    <span class="muted small">· {permissionError(row.check.error)}</span>
                  {/if}
                </span>
              {/if}
            </li>
          {/each}
          <li class="perm-row">
            <span class="perm-name">{$t('settings.permKeysWrite')}</span>
            <span class="perm-status neutral"><Icon name="info" size={14} /> {$t('settings.permOnDemand')}</span>
          </li>
          <li class="perm-row">
            <span class="perm-name">{$t('settings.permPoliciesWrite')}</span>
            <span class="perm-status neutral"><Icon name="info" size={14} /> {$t('settings.permOnDemand')}</span>
          </li>
        </ul>
        <p class="muted small">{$t('settings.permOnDemandHelp')}</p>
      {/if}
    </section>

    <section class="panel stack">
      <h2>{$t('settings.preferencesSection')}</h2>

      <div class="setting-row">
        <div class="setting-label stack-xs">
          <span class="row-tight">
            <span>{$t('settings.languageLabel')}</span>
            <HelpTip text={$t('settings.languageHelp')} />
          </span>
          <span class="muted small">{$t('settings.languageDescription')}</span>
        </div>
        <button
          type="button"
          class="btn btn-secondary btn-sm language-setting-btn"
          onclick={() => languageModalOpen.set(true)}
        >
          <span class="language-trigger-flag" aria-hidden="true">{currentLocale.flag}</span>
          <span>{currentLocale.nativeLabel}</span>
          <span class="mono muted">{currentLocale.short}</span>
          <Icon name="chevron-down" size={12} />
        </button>
      </div>

      <div class="setting-row">
        <div class="setting-label">
          <span>{$t('settings.themeLabel')}</span>
          <HelpTip text={$t('settings.themeHelp')} />
        </div>
        <div class="segmented" role="group" aria-label={$t('settings.themeLabel')}>
          {#each THEMES as item (item.value)}
            <button
              type="button"
              class={{ 'segment segment-icon': true, active: $theme === item.value }}
              aria-pressed={$theme === item.value}
              onclick={() => {
                theme.set(item.value);
                setCustomBackground(null);
              }}
            >
              <Icon name={item.icon} size={14} />
              {$t(item.labelKey)}
            </button>
          {/each}
        </div>
      </div>

      <div class="setting-row">
        <div class="setting-label stack-xs">
          <span class="row-tight">
            <span>{$t('settings.customBackgroundLabel')}</span>
            <HelpTip text={$t('settings.customBackgroundHelp')} />
          </span>
          <span class="muted small">{$t('settings.customBackgroundDescription')}</span>
        </div>
        <div class="row-tight">
          <input
            class="color-picker"
            type="color"
            value={$customBackground ?? currentThemeBackground}
            aria-label={$t('settings.customBackgroundLabel')}
            oninput={(event) => setCustomBackground(event.currentTarget.value)}
          />
          <button
            type="button"
            class="btn btn-secondary btn-sm"
            disabled={!$customBackground}
            onclick={() => setCustomBackground(null)}
          >
            {$t('settings.customBackgroundReset')}
          </button>
        </div>
      </div>

      <div class="setting-row setting-row-accent">
        <div class="setting-label stack-xs">
          <span class="row-tight">
            <span>{$t('settings.accentLabel')}</span>
            <HelpTip text={$t('settings.accentHelp')} />
          </span>
          <span class="muted small">{$t('settings.accentDescription')}</span>
        </div>
        <div class="accent-grid" role="group" aria-label={$t('settings.accentLabel')}>
          {#each ACCENTS as item (item.value)}
            <button
              type="button"
              class={{ 'accent-option': true, active: $accent === item.value }}
              aria-pressed={$accent === item.value}
              onclick={() => accent.set(item.value)}
            >
              <span class="accent-swatches" aria-hidden="true">
                {#each item.colors as color (color)}
                  <span class="accent-swatch" style={`background: ${color}`}></span>
                {/each}
              </span>
              <span class="accent-option-label">{$t(item.labelKey)}</span>
            </button>
          {/each}
          <label
            class={{ 'accent-option accent-option-custom': true, active: $accent === 'custom' }}
          >
            <input
              class="color-picker color-picker-sm"
              type="color"
              value={$customAccent}
              aria-label={$t('settings.accentCustomLabel')}
              oninput={(event) => setCustomAccent(event.currentTarget.value)}
            />
            <span class="accent-option-label">{$t('settings.accentCustom')}</span>
          </label>
        </div>
      </div>

      <div class="setting-row">
        <div class="setting-label stack-xs">
          <span class="row-tight">
            <span>{$t('settings.autoRefreshLabel')}</span>
            <HelpTip text={$t('settings.autoRefreshHelp')} />
          </span>
          <span class="muted small">{$t('settings.autoRefreshDescription')}</span>
        </div>
        <label class="switch">
          <input
            type="checkbox"
            checked={$autoRefresh}
            onchange={(event) => autoRefresh.set(event.currentTarget.checked)}
          />
          <span class="switch-track" aria-hidden="true"></span>
          <span class="sr-only">{$t('settings.autoRefreshLabel')}</span>
        </label>
      </div>

      <div class="setting-row">
        <div class="setting-label stack-xs">
          <span class="row-tight">
            <span>{$t('settings.creditsRefreshLabel')}</span>
            <HelpTip text={$t('settings.creditsRefreshHelp')} />
          </span>
          <span class="muted small">{$t('settings.creditsRefreshDescription')}</span>
        </div>
        <label class="setting-number">
          <input
            class="input input-sm credits-interval-input"
            type="number"
            min="1"
            max="1440"
            step="1"
            value={$creditsRefreshMinutes}
            aria-label={$t('settings.creditsRefreshLabel')}
            onchange={updateCreditsMinutes}
          />
          <span class="muted small">{$t('settings.minutesShort')}</span>
        </label>
      </div>
    </section>
  {/if}

  <section class="panel stack-sm">
    <div class="panel-header">
      <div class="row-tight">
        <h2>{$t('settings.cliSection')}</h2>
        <HelpTip text={$t('settings.cliHelp')} />
      </div>
    </div>
    <p class="muted small">{$t('settings.cliDescription')}</p>
    <div class="cli-block">
      <div class="cli-block-bar">
        <span class="mono small">bash</span>
        <button type="button" class="btn btn-secondary btn-sm" onclick={() => void copyCliGuide()}>
          <Icon name="copy" size={13} />
          {$t('settings.copyCliGuide')}
        </button>
      </div>
      <pre class="cli-code"><code>{CLI_GUIDE}</code></pre>
    </div>
  </section>

  <section class="panel stack-sm">
    <div class="panel-header">
      <div class="row-tight">
        <h2>{$t('settings.licenseSection')}</h2>
        <HelpTip text={$t('settings.licenseHelp')} />
      </div>
      <span class="badge badge-neutral">MIT</span>
    </div>
    <dl class="meta-grid">
      <div>
        <dt>{$t('settings.versionLabel')}</dt>
        <dd class="mono">{version ? `v${version}` : '—'}</dd>
      </div>
      <div>
        <dt>{$t('settings.licenseLabel')}</dt>
        <dd>{$t('settings.licenseValue')}</dd>
      </div>
      <div>
        <dt>{$t('settings.copyrightLabel')}</dt>
        <dd>{$t('settings.copyrightValue')}</dd>
      </div>
    </dl>
    <p class="muted small">{$t('settings.licenseSummary')}</p>
    <details class="license-details">
      <summary>{$t('settings.licenseShow')}</summary>
      <pre class="cli-code license-text"><code>{MIT_LICENSE}</code></pre>
    </details>
  </section>
</section>
