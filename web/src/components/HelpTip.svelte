<script lang="ts">
  import type { Snippet } from 'svelte';

  import { t } from '../i18n';

  let {
    text,
    label,
    side = 'right',
    children,
    trigger = 'button',
  }: {
    text: string;
    label?: string;
    side?: 'left' | 'right';
    children?: Snippet;
    trigger?: 'button' | 'span';
  } = $props();

  let open = $state(false);
  let triggerEl: HTMLElement | undefined = $state();
  let popoverEl: HTMLSpanElement | undefined = $state();
  let position = $state({ top: 0, left: 0, ready: false });

  function onKeydown(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      open = false;
      event.stopPropagation();
    }
  }

  function onFocusOut(event: FocusEvent): void {
    const next = event.relatedTarget as Node | null;
    if (!next || !(event.currentTarget as HTMLElement).contains(next)) {
      open = false;
    }
  }

  function portal(node: HTMLElement) {
    document.body.appendChild(node);
    return () => {
      node.remove();
    };
  }

  $effect(() => {
    if (!open) {
      position = { top: 0, left: 0, ready: false };
      return;
    }
    const updatePosition = (): void => {
      if (!triggerEl || !popoverEl) return;
      const trigger = triggerEl.getBoundingClientRect();
      const popover = popoverEl.getBoundingClientRect();
      const margin = 8;
      const preferredLeft = side === 'left' ? trigger.right - popover.width : trigger.left;
      const maxLeft = Math.max(margin, window.innerWidth - popover.width - margin);
      const left = Math.min(Math.max(margin, preferredLeft), maxLeft);
      let top = trigger.bottom + 6;
      if (top + popover.height > window.innerHeight - margin) {
        top = trigger.top - popover.height - 6;
      }
      if (top < margin) top = margin;
      position = { top, left, ready: true };
    };
    updatePosition();
    window.addEventListener('resize', updatePosition);
    window.addEventListener('scroll', updatePosition, true);
    return () => {
      window.removeEventListener('resize', updatePosition);
      window.removeEventListener('scroll', updatePosition, true);
    };
  });
</script>

{#if children && trigger === 'span'}
  <span
    class="help-wrap help-span-trigger"
    role="group"
    bind:this={triggerEl}
    aria-label={label}
    aria-describedby={open ? 'help-popover' : undefined}
    onmouseenter={() => (open = true)}
    onmouseleave={() => (open = false)}
    onfocusin={() => (open = true)}
    onfocusout={onFocusOut}
  >
    {@render children()}
    {#if open}
      <span
        id="help-popover"
        class="help-popover"
        {@attach portal}
        bind:this={popoverEl}
        role="tooltip"
        style={`top: ${position.top}px; left: ${position.left}px; opacity: ${position.ready ? 1 : 0};`}
      >
        {text}
      </span>
    {/if}
  </span>
{:else}
  <span class="help-wrap">
    {#if children}
      <button
        type="button"
        class="help-trigger"
        bind:this={triggerEl}
        aria-label={label ?? text}
        aria-expanded={open}
        aria-describedby={open ? 'help-popover' : undefined}
        onmouseenter={() => (open = true)}
        onmouseleave={() => (open = false)}
        onfocus={() => (open = true)}
        onblur={() => (open = false)}
        onclick={() => (open = true)}
        onkeydown={onKeydown}
      >
        {@render children()}
      </button>
    {:else}
      <button
        type="button"
        class="help-btn"
        bind:this={triggerEl}
        aria-label={label ?? $t('common.help')}
        aria-expanded={open}
        aria-describedby={open ? 'help-popover' : undefined}
        onmouseenter={() => (open = true)}
        onmouseleave={() => (open = false)}
        onfocus={() => (open = true)}
        onblur={() => (open = false)}
        onclick={() => (open = true)}
        onkeydown={onKeydown}
      >
        ?
      </button>
    {/if}
    {#if open}
      <span
        id="help-popover"
        class="help-popover"
        {@attach portal}
        bind:this={popoverEl}
        role="tooltip"
        style={`top: ${position.top}px; left: ${position.left}px; opacity: ${position.ready ? 1 : 0};`}
      >
        {text}
      </span>
    {/if}
  </span>
{/if}
