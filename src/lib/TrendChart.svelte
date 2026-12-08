<script lang="ts">
  import { money, dateLabel, formatDateRange, formatMonth, type Row } from './api';
  let { data = [], compact = false, people = [], stacked = false, selectedDate, onclick }: {
    data: Row[];
    compact?: boolean;
    people?: Row[];
    stacked?: boolean;
    selectedDate?: string;
    onclick?: (day: string) => void;
  } = $props();
  let hovered = $state<number | null>(null);
  const active = $derived(hovered === null ? null : data[hovered]);
  const max = $derived(Math.max(100, ...data.map(d => d.total_cents)));
  const ceiling = $derived(Math.ceil(max / (max > 10000 ? 10000 : 1000)) * (max > 10000 ? 10000 : 1000));
  const step = $derived(700 / Math.max(data.length, 1));
  const ticks = $derived.by(() => {
    const count = Math.min(data.length, data[0]?.week && data.length <= 12 ? 12 : 6);
    return Array.from({ length: count }, (_, i) => Math.round(i * (data.length - 1) / Math.max(count - 1, 1)));
  });
  function label(row: Row, axis = false) {
    if (row.week) return axis ? `W${row.week}` : `Week ${row.week} · ${formatDateRange(row.start, row.end)}`;
    return row.date.length === 7 ? formatMonth(row.date, 'short') : dateLabel(row.date);
  }
  function allocationBars(row: Row) {
    const height = Math.max(3, row.total_cents / ceiling * 150);
    let bottom = 165;
    return people.map(person => {
      const part = height * (row.allocations?.[person.id] ?? 0) / row.total_cents;
      bottom -= part;
      return { person, height: part, top: bottom };
    });
  }
  function accessibleLabel(row: Row) {
    const total = `${label(row)}: ${money(row.total_cents)}`;
    return people.length ? [total, ...people.map(p => `${p.name} ${money(row.allocations?.[p.id])}`)].join(', ') : total;
  }
</script>
{#if stacked && people.length}
  <div class="people-key" role="group" aria-label="Bar colors">
    {#each people as person (person.id)}
      <span><i style:background={`var(--person-${person.id})`}></i>{person.name}</span>
    {/each}
  </div>
{/if}
<div class:compact class="trend-chart">
  <div class="chart-y"><span>{money(ceiling)}</span><span>{money(ceiling / 2)}</span><span>€0</span></div>
  <div class="chart-plot">
    <div class="chart-grid"><i></i><i></i><i></i></div>
    <svg viewBox="0 0 700 175" preserveAspectRatio="none" role="img" aria-label="Spending over the selected period">
      {#each data as d, i}
        {#if stacked && people.length && d.total_cents > 0}
          <g class:active-bar={hovered === i}>
            {#each allocationBars(d) as part (part.person.id)}
              {#if part.height > 0}
                <rect class="allocation-bar" style:fill={`var(--person-${part.person.id})`} x={i * step + step * .2} y={part.top}
                  width={step * .6} height={part.height}/>
              {/if}
            {/each}
          </g>
        {:else}
          <rect x={i * step + step * .2} y={165 - d.total_cents / ceiling * 150} width={step * .6} height={Math.max(d.total_cents ? 3 : 1, d.total_cents / ceiling * 150)} rx="3"
            class:highlight={hovered === i} class:selected-bar={d.date === selectedDate} class:empty-stack={stacked && people.length > 0 && !d.total_cents}>
            <title>{label(d)}: {money(d.total_cents)}</title>
          </rect>
        {/if}
      {/each}
      {#if data.length > 2 && data[0].rolling_average_cents !== undefined}
        <polyline points={data.map((d, i) => `${i * step + step / 2},${165 - d.rolling_average_cents / ceiling * 150}`).join(' ')} fill="none" stroke="var(--chart-line)" stroke-width="2" stroke-dasharray="4 4" vector-effect="non-scaling-stroke" />
      {/if}
    </svg>
    <div class="chart-hitboxes">{#each data as d,i}<button aria-label={accessibleLabel(d)} aria-current={d.date === selectedDate ? 'true' : undefined} onmouseenter={() => hovered = i} onmouseleave={() => hovered = null} onfocus={() => hovered = i} onblur={() => hovered = null} onclick={() => onclick?.(d.date)}></button>{/each}</div>
    {#if active && hovered !== null}
      <div class="chart-tooltip" class:breakdown-tooltip={people.length > 0} class:weekly-tooltip={!!active.week}
        role="tooltip" style:left={people.length
          ? `clamp(106px, ${(hovered + .5) / data.length * 100}%, calc(100% - 106px))`
          : `${Math.max(12, Math.min(85, (hovered + .5) / data.length * 100))}%`}>
        {#if people.length}
          <strong>{label(active)}</strong>
          {#each people as person (person.id)}
            <div><span><i style:background={`var(--person-${person.id})`}></i>{person.name}</span><b>{money(active.allocations?.[person.id])}</b></div>
          {/each}
          <div class="tooltip-total"><span>Total</span><b>{money(active.total_cents)}</b></div>
          {#if active.typical_cents !== active.total_cents}
            <div><span>Used for averages</span><b>{money(active.typical_cents)}</b></div>
          {/if}
        {:else}
          {label(active)} <b>{money(active.total_cents)}</b>
        {/if}
      </div>
    {/if}
    <div class="chart-x" class:dense={ticks.length > 4}>
      {#each ticks as i, index}
        <span class:mobile-tick={index === 0 || index === Math.floor((ticks.length - 1) / 2) || index === ticks.length - 1}
          class:selected-tick={data[i].date === selectedDate}
          style:left={`clamp(23px, ${(i + .5) / data.length * 100}%, calc(100% - 23px))`}>{label(data[i], true)}</span>
      {/each}
    </div>
  </div>
</div>

<style>
  .trend-chart.compact { height: 146px; }
  .chart-plot rect.selected-bar { fill: var(--green); }
  .selected-tick { color: var(--text); font-weight: 600; }
  .people-key { display: flex; flex-wrap: wrap; gap: 14px; padding: 0 23px 8px; color: var(--muted); font-size: 12px; }
  .people-key span, .breakdown-tooltip span { display: inline-flex; align-items: center; gap: 6px; }
  .people-key i, .breakdown-tooltip i { width: 9px; height: 9px; border-radius: 2px; }
  .chart-plot rect.empty-stack { fill: var(--line); }
  .active-bar .allocation-bar { stroke: var(--text); stroke-width: 1px; vector-effect: non-scaling-stroke; }
  .breakdown-tooltip { width: max-content; min-width: 160px; max-width: 100%; }
  .breakdown-tooltip strong { display: block; margin-bottom: 5px; white-space: normal; }
  .breakdown-tooltip div { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding-block: 3px; }
  .breakdown-tooltip .tooltip-total { border-top: 1px solid currentColor; margin-top: 3px; padding-top: 6px; }
  .breakdown-tooltip b { margin-left: 0; }
  .chart-x { position: relative; display: block; }
  .chart-x span { position: absolute; transform: translateX(-50%); }
  @media (max-width: 520px) {
    .chart-x.dense span:not(.mobile-tick) { display: none; }
    .weekly-tooltip, .breakdown-tooltip { left: 50% !important; }
  }
</style>
