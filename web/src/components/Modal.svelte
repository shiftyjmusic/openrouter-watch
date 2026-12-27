<script lang="ts">
  import type { Snippet } from 'svelte';
  import { fade, scale } from 'svelte/transition';

  import { t } from '../i18n';
  import Icon from './Icon.svelte';

  const reduceMotion =
    typeof window !== 'undefined' &&
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

  let {
    open = false,
    title,
    onclose,
    size = 'md',
    children,
    footer,
  }: {
    open?: boolean;
    title: string;
    onclose: () => void;
    size?: 'sm' | 'md' | 'lg' | 'xl';
    children: Snippet;
    footer?: Snippet;
  } = $props();

  let dialog = $state<HTMLDivElement | null>(null);
  let previouslyFocused: HTMLElement | null = null;

  $effect(() => {
    if (!open || typeof document === 'undefined') return;
    previouslyFocused =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const originalOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = originalOverflow;
      previouslyFocused?.focus();
    };
  });

  $effect(() => {
    if (!open || !dialog) return;
    const target =
      dialog.querySelector<HTMLElement>('[data-autofocus]') ??
      dialog.querySelector<HTMLElement>(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      );
    target?.focus();
  });

  function handleKeydown(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      event.preventDefault();
      onclose();
      return;
    }
    if (event.key !== 'Tab' || !dialog) return;
    const focusables = Array.from(
      dialog.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      ),
    ).filter((element) => element.offsetParent !== null);
    if (focusables.length === 0) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }
</script>

{#if open}
  <div class="modal-layer" transition:fade={{ duration: reduceMotion ? 0 : 140 }}>
    <button
      type="button"
      class="modal-backdrop"
      aria-label={$t('common.close')}
      onclick={onclose}
    ></button>
    <div
      class="modal modal-{size}"
      bind:this={dialog}
      role="dialog"
      aria-modal="true"
      aria-label={title}
      tabindex="-1"
      transition:scale={{ duration: reduceMotion ? 0 : 170, start: 0.97 }}
      onkeydown={handleKeydown}
    >
      <header class="modal-header">
        <h2>{title}</h2>
        <button
          type="button"
          class="icon-btn"
          aria-label={$t('common.close')}
          onclick={onclose}
        >
          <Icon name="x" size={16} />
        </button>
      </header>
      <div class="modal-body">{@render children()}</div>
      {#if footer}
        <footer class="modal-footer">{@render footer()}</footer>
      {/if}
    </div>
  </div>
{/if}
