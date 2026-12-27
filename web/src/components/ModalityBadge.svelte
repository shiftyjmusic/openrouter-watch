<script lang="ts">
  let {
    input,
    output,
    label,
  }: { input: string[]; output: string[]; label?: string } = $props();

  const MODALITY_CLASSES: Record<string, string> = {
    text: 'modality-text',
    image: 'modality-image',
    audio: 'modality-audio',
    speech: 'modality-audio',
    video: 'modality-video',
    file: 'modality-file',
    pdf: 'modality-file',
    embedding: 'modality-embedding',
    rerank: 'modality-embedding',
    transcription: 'modality-transcription',
  };

  function modalityClass(modality: string): string {
    return `modality-pill ${MODALITY_CLASSES[modality] ?? 'modality-other'}`;
  }
</script>

<span
  class="modality-group"
  role="img"
  aria-label={label ?? `${input.join(', ') || 'unknown'} to ${output.join(', ') || 'unknown'}`}
>
  {#if input.length === 0}
    <span class="modality-pill modality-other">?</span>
  {:else}
    {#each input as modality (modality)}
      <span class={modalityClass(modality)}>{modality}</span>
    {/each}
  {/if}
  <span class="modality-arrow" aria-hidden="true">→</span>
  {#if output.length === 0}
    <span class="modality-pill modality-other">?</span>
  {:else}
    {#each output as modality (modality)}
      <span class={modalityClass(modality)}>{modality}</span>
    {/each}
  {/if}
</span>
