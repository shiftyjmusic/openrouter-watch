<script lang="ts">
  import { slide } from 'svelte/transition';

  import HelpTip from './HelpTip.svelte';
  import Icon from './Icon.svelte';
  import { t } from '../i18n';
  import type { ProviderRow } from '../lib/api';
  import { formatPercentRatio, formatPrice, formatThroughput } from '../lib/format';
  import {
    buildWorkloadPoints,
    clampRatio,
    providerTone,
    workloadProfile,
    type WorkloadAssumptions,
    type WorkloadPoint,
    type WorkloadProfileId,
  } from '../lib/workload';

  const STORAGE_KEY = 'orwatch.chartOpen';
  const PROFILE_IDS: WorkloadProfileId[] = ['agentic', 'inputHeavy', 'outputHeavy', 'custom'];
  const VIEW_W = 920;
  const VIEW_H = 320;
  const MARGIN = { top: 22, right: 20, bottom: 44, left: 54 };
  const PLOT_W = VIEW_W - MARGIN.left - MARGIN.right;
  const PLOT_H = VIEW_H - MARGIN.top - MARGIN.bottom;

  let {
    rows,
    onSelect,
  }: { rows: ProviderRow[]; onSelect?: (row: ProviderRow) => void } = $props();

  const reduceMotion =
    typeof window !== 'undefined' &&
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

  function initialOpen(): boolean {
    if (typeof window === 'undefined') return false;
    return window.localStorage.getItem(STORAGE_KEY) === '1';
  }

  let open = $state(initialOpen());
  let profileId = $state<WorkloadProfileId>('agentic');
  let customInputPct = $state(80);
  let customCacheHitPct = $state(70);
  let activeIndex = $state<number | null>(null);
  let chartSvg = $state<SVGSVGElement | null>(null);

  let customAssumptions = $derived.by((): WorkloadAssumptions => {
    const inputShare = clampRatio(customInputPct / 100, 0.8);
    return {
      inputShare,
      outputShare: 1 - inputShare,
      cacheHitRate: clampRatio(customCacheHitPct / 100, 0.7),
    };
  });
  let profile = $derived(workloadProfile(profileId, customAssumptions));
  let points = $derived(buildWorkloadPoints(rows, profile));

  function toggleOpen(): void {
    open = !open;
    activeIndex = null;
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(STORAGE_KEY, open ? '1' : '0');
    }
  }

  function setProfile(id: WorkloadProfileId): void {
    profileId = id;
    activeIndex = null;
  }

  function setCustomInput(event: Event): void {
    const value = Number((event.currentTarget as HTMLInputElement).value);
    if (Number.isFinite(value)) customInputPct = Math.min(100, Math.max(0, value));
  }

  function setCustomCacheHit(event: Event): void {
    const value = Number((event.currentTarget as HTMLInputElement).value);
    if (Number.isFinite(value)) customCacheHitPct = Math.min(100, Math.max(0, value));
  }

  function niceStep(value: number): number {
    if (value <= 0) return 1;
    const exponent = Math.floor(Math.log10(value));
    const fraction = value / 10 ** exponent;
    const nice =
      fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10;
    return nice * 10 ** exponent;
  }

  function yAxisMax(value: number): number {
    if (value <= 0) return 1;
    const step = niceStep(value / 4);
    return Math.ceil(value / step) * step;
  }

  function linearTicks(max: number): number[] {
    const step = niceStep(max / 4);
    const ticks: number[] = [];
    for (let value = 0; value <= max + step / 2; value += step) {
      ticks.push(value);
    }
    return ticks;
  }

  function logTicks(min: number, max: number): number[] {
    const ticks: number[] = [];
    const startExponent = Math.floor(min);
    const endExponent = Math.ceil(max);
    for (let exponent = startExponent; exponent <= endExponent; exponent += 1) {
      for (const multiplier of [1, 2, 5]) {
        const value = multiplier * 10 ** exponent;
        if (value >= 10 ** min && value <= 10 ** max) ticks.push(value);
      }
    }
    if (ticks.length < 2) return [10 ** min, 10 ** max];
    if (ticks.length > 6) {
      const step = Math.ceil(ticks.length / 6);
      return ticks.filter((_, index) => index % step === 0);
    }
    return ticks;
  }

  function axisPrice(value: number): string {
    if (value >= 1) return `$${value.toFixed(value >= 10 ? 0 : 2)}`;
    if (value >= 0.01) return `$${value.toFixed(3)}`;
    if (value >= 0.001) return `$${value.toFixed(4)}`;
    return `$${value.toExponential(1)}`;
  }

  interface PlottedPoint extends WorkloadPoint {
    index: number;
    cx: number;
    cy: number;
    tone: number;
  }

  let chart = $derived.by(() => {
    if (points.length === 0) return null;
    const logValues = points.map((point) =>
      Math.log10(Math.max(point.estimate.totalCost, 1e-6)),
    );
    let minX = Math.min(...logValues);
    let maxX = Math.max(...logValues);
    if (maxX - minX < 0.25) {
      const middle = (minX + maxX) / 2;
      minX = middle - 0.15;
      maxX = middle + 0.15;
    } else {
      const pad = (maxX - minX) * 0.06;
      minX -= pad;
      maxX += pad;
    }
    const maxThroughput = Math.max(...points.map((point) => point.throughput));
    const yMax = yAxisMax(maxThroughput * 1.08);
    const xOf = (cost: number): number =>
      MARGIN.left +
      ((Math.log10(Math.max(cost, 1e-6)) - minX) / (maxX - minX)) * PLOT_W;
    const yOf = (throughput: number): number =>
      MARGIN.top + PLOT_H - (throughput / yMax) * PLOT_H;
    const plotted: PlottedPoint[] = points.map((point, index) => ({
      ...point,
      index,
      cx: xOf(point.estimate.totalCost),
      cy: yOf(point.throughput),
      tone: providerTone(point.row.provider_slug),
    }));
    return {
      plotted,
      xTicks: logTicks(minX, maxX).map((value) => ({
        value,
        x: xOf(value),
        label: axisPrice(value),
      })),
      yTicks: linearTicks(yMax).map((value) => ({
        value,
        y: yOf(value),
        label: String(Math.round(value)),
      })),
    };
  });

  let activePoint = $derived.by(() => {
    if (!chart || activeIndex === null) return null;
    return chart.plotted.find((point) => point.index === activeIndex) ?? null;
  });

  function tooltipLeft(point: PlottedPoint): string {
    const pct = Math.min(86, Math.max(14, (point.cx / VIEW_W) * 100));
    return `${pct}%`;
  }

  function tooltipTop(point: PlottedPoint): string {
    return `${(point.cy / VIEW_H) * 100}%`;
  }

  function pointLabel(point: PlottedPoint): string {
    return point.row.endpoint_tag || point.row.provider_slug;
  }

  function nearestPointAt(svg: SVGSVGElement, event: MouseEvent): PlottedPoint | null {
    if (!chart) return null;
    const rect = svg.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    const x = ((event.clientX - rect.left) / rect.width) * VIEW_W;
    const y = ((event.clientY - rect.top) / rect.height) * VIEW_H;
    let nearest: PlottedPoint | null = null;
    let nearestDistance = Infinity;
    for (const point of chart.plotted) {
      const distance = Math.hypot(point.cx - x, point.cy - y);
      if (distance < nearestDistance) {
        nearest = point;
        nearestDistance = distance;
      }
    }
    return nearest && nearestDistance <= 22 ? nearest : null;
  }

  function attachChartEvents(node: SVGSVGElement): () => void {
    const onMove = (event: MouseEvent): void => {
      activeIndex = nearestPointAt(node, event)?.index ?? null;
    };
    const onLeave = (): void => {
      activeIndex = null;
    };
    const onClick = (event: MouseEvent): void => {
      const point = nearestPointAt(node, event);
      if (point) onSelect?.(point.row);
    };
    node.addEventListener('mousemove', onMove);
    node.addEventListener('mouseleave', onLeave);
    node.addEventListener('click', onClick);
    return () => {
      node.removeEventListener('mousemove', onMove);
      node.removeEventListener('mouseleave', onLeave);
      node.removeEventListener('click', onClick);
    };
  }

  $effect(() => {
    const node = chartSvg;
    if (!node) return;
    return attachChartEvents(node);
  });

  function handlePointKeydown(event: KeyboardEvent, point: PlottedPoint): void {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      onSelect?.(point.row);
    }
  }
</script>

<section class="chart-panel">
  <div class="chart-head">
    <div class="chart-title-row">
      <button
        type="button"
        class="chart-toggle"
        aria-expanded={open}
        onclick={toggleOpen}
      >
        <Icon name={open ? 'chevron-down' : 'chevron-right'} size={15} />
        <span>{$t('chart.title')}</span>
      </button>
      <HelpTip text={$t('chart.help')} />
    </div>
    {#if open}
      <div class="chart-profiles" role="group" aria-label={$t('chart.profileLabel')}>
        {#each PROFILE_IDS as id (id)}
          <button
            type="button"
            class={{ 'chart-profile-btn': true, active: profileId === id }}
            aria-pressed={profileId === id}
            onclick={() => setProfile(id)}
          >
            {$t(`chart.profile.${id}`)}
          </button>
        {/each}
      </div>
    {/if}
  </div>

  {#if open}
    <div class="chart-body" transition:slide={{ duration: reduceMotion ? 0 : 220 }}>
    <div class="chart-subhead">
      {#if profileId === 'custom'}
        <div class="chart-custom-row">
          <label class="chart-custom-field">
            <span>{$t('chart.customInput')}</span>
            <span class="chart-number-wrap">
              <input
                class="input input-sm chart-number"
                type="number"
                min="0"
                max="100"
                step="5"
                value={customInputPct}
                oninput={setCustomInput}
              />
              %
            </span>
          </label>
          <span class="chart-custom-derived">
            {$t('chart.customOutput')} {Math.round(customAssumptions.outputShare * 100)}%
          </span>
          <label class="chart-custom-field">
            <span>{$t('chart.customCache')}</span>
            <span class="chart-number-wrap">
              <input
                class="input input-sm chart-number"
                type="number"
                min="0"
                max="100"
                step="5"
                value={customCacheHitPct}
                oninput={setCustomCacheHit}
              />
              %
            </span>
          </label>
        </div>
      {:else}
        <span class="muted small">
          {$t('chart.assumptionSummary', {
            input: Math.round(profile.inputShare * 100),
            output: Math.round(profile.outputShare * 100),
            cache: Math.round(profile.cacheHitRate * 100),
          })}
        </span>
      {/if}
      <span class="muted small">{$t('chart.estimateNote')}</span>
    </div>

    {#if chart}
      <div class="chart-plot">
        <svg
          viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
          class="workload-svg"
          role="img"
          aria-label={$t('chart.aria')}
          bind:this={chartSvg}
        >
          <g class="chart-grid">
            {#each chart.yTicks as tick}
              <line
                x1={MARGIN.left}
                x2={VIEW_W - MARGIN.right}
                y1={tick.y}
                y2={tick.y}
              />
              <text x={MARGIN.left - 9} y={tick.y + 4} text-anchor="end">{tick.label}</text>
            {/each}
            {#each chart.xTicks as tick}
              <line
                class="chart-grid-v"
                x1={tick.x}
                x2={tick.x}
                y1={MARGIN.top}
                y2={VIEW_H - MARGIN.bottom}
              />
              <text
                x={tick.x}
                y={VIEW_H - MARGIN.bottom + 17}
                text-anchor="middle">{tick.label}</text
              >
            {/each}
          </g>
          <line
            class="chart-axis"
            x1={MARGIN.left}
            x2={MARGIN.left}
            y1={MARGIN.top}
            y2={VIEW_H - MARGIN.bottom}
          />
          <line
            class="chart-axis"
            x1={MARGIN.left}
            x2={VIEW_W - MARGIN.right}
            y1={VIEW_H - MARGIN.bottom}
            y2={VIEW_H - MARGIN.bottom}
          />
          <text
            class="chart-axis-label"
            x={MARGIN.left + PLOT_W / 2}
            y={VIEW_H - 7}
            text-anchor="middle">{$t('chart.xAxis')}</text
          >
          <text
            class="chart-axis-label"
            transform={`translate(14 ${MARGIN.top + PLOT_H / 2}) rotate(-90)`}
            text-anchor="middle">{$t('chart.yAxis')}</text
          >
          {#each chart.plotted as point (point.row.endpoint_id ?? `${point.row.endpoint_tag}-${point.index}`)}
            <g
              class={{ 'chart-point': true, active: activeIndex === point.index }}
              tabindex="0"
              role="button"
              aria-label={$t('chart.pointAria', {
                provider: point.row.provider_name,
                endpoint: pointLabel(point),
                cost: formatPrice(point.estimate.totalCost, '/M tokens'),
                throughput: formatThroughput(point.throughput),
              })}
              onfocus={() => (activeIndex = point.index)}
              onblur={() => {
                if (activeIndex === point.index) activeIndex = null;
              }}
              onkeydown={(event) => handlePointKeydown(event, point)}
            >
              <circle class="chart-hit" cx={point.cx} cy={point.cy} r="12" />
              <circle
                class="chart-dot"
                cx={point.cx}
                cy={point.cy}
                r={activeIndex === point.index ? 6.5 : 4.5}
                style={`--dot-color: var(--quick-tone-${point.tone})`}
              />
            </g>
          {/each}
          {#if activePoint}
            <g class="chart-active-point" aria-hidden="true" pointer-events="none">
              <circle
                class="chart-dot"
                cx={activePoint.cx}
                cy={activePoint.cy}
                r="6.5"
                style={`--dot-color: var(--quick-tone-${activePoint.tone})`}
              />
            </g>
          {/if}
        </svg>

        {#if activePoint}
          <div
            class={{ 'chart-tooltip': true, below: activePoint.cy < 126 }}
            style={`left: ${tooltipLeft(activePoint)}; top: ${tooltipTop(activePoint)};`}
            role="status"
          >
            <div class="chart-tooltip-head">
              <strong>{activePoint.row.provider_name}</strong>
              <span class="mono small muted">{pointLabel(activePoint)}</span>
            </div>
            <div class="chart-tooltip-grid">
              <span>{$t('chart.tooltipCost')}</span>
              <strong>{formatPrice(activePoint.estimate.totalCost, '/M tokens')}</strong>
              <span>{$t('chart.tooltipThroughput')}</span>
              <strong>{formatThroughput(activePoint.throughput)}</strong>
              <span>{$t('chart.tooltipInput')}</span>
              <strong>{formatPrice(activePoint.estimate.inputCost, '/M tokens')}</strong>
              <span>{$t('chart.tooltipOutput')}</span>
              <strong>{formatPrice(activePoint.estimate.outputCost, '/M tokens')}</strong>
              <span>{$t('chart.tooltipCacheRead')}</span>
              <strong>
                {formatPrice(activePoint.row.pricing.cache_read, activePoint.row.pricing.unit)}
              </strong>
              <span>{$t('chart.tooltipCacheHit')}</span>
              <strong>{formatPercentRatio(activePoint.estimate.cacheHitRate)}</strong>
              <span>{$t('chart.tooltipCacheSavings')}</span>
              <strong>{formatPercentRatio(activePoint.estimate.cacheSavings)}</strong>
            </div>
          </div>
        {/if}
      </div>
      <p class="muted small chart-footnote">{$t('chart.legend')}</p>
    {:else}
      <div class="empty-inline">{$t('chart.noData')}</div>
    {/if}
    </div>
  {/if}
</section>
