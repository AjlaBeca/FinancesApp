<script lang="ts">
  import type { Snippet } from 'svelte';
  import Icon from './Icon.svelte';
  import { dateLabel, money, type Row } from './api';

  let { rows, range, archived = $bindable(false), actions }: {
    rows: Row[];
    range: string;
    archived?: boolean;
    actions: Snippet<[Row]>;
  } = $props();

  let expanded = $state<number | null>(null);
  const ordered = $derived(rows.toSorted((a, b) => b.date.localeCompare(a.date) || b.id - a.id));
  const totals = $derived(rows.reduce((sum, meal) => ({
    cost: sum.cost + meal.cost_cents,
    ajla: sum.ajla + meal.ajla_cost_cents,
    faris: sum.faris + meal.faris_cost_cents
  }), { cost: 0, ajla: 0, faris: 0 }));
  const sources: Record<string, string> = {
    'home-cooked': 'Home-cooked', restaurant: 'Restaurant', takeaway: 'Takeaway', other: 'Other'
  };
</script>

<section class="card meal-log" aria-labelledby="meal-log-title">
  <header class="log-header">
    <div>
      <h2 id="meal-log-title">Meal log</h2>
      <p>{rows.length} {rows.length === 1 ? 'meal' : 'meals'} · {range}</p>
    </div>
    <label class="checkbox-label"><input type="checkbox" bind:checked={archived}/>Archived</label>
  </header>

  {#if ordered.length}
    <dl class="metrics" aria-label={archived ? 'Archived meal costs' : 'Meal costs for this period'}>
      <div><dt>Estimated total</dt><dd>{money(totals.cost)}</dd></div>
      <div><dt>Average per meal</dt><dd>{money(Math.round(totals.cost / rows.length))}</dd></div>
      <div><dt><i class="person-dot ajla-dot"></i>Ajla’s share</dt><dd>{money(totals.ajla)}</dd></div>
      <div><dt><i class="person-dot faris-dot"></i>Faris’s share</dt><dd>{money(totals.faris)}</dd></div>
    </dl>

    <div class="log-columns" aria-hidden="true">
      <span>Date</span><span>Meal</span><span>Servings</span><span class="column-cost">Estimated cost</span><span></span>
    </div>

    {#each ordered as meal (meal.id)}
      <article class="meal-record" aria-labelledby={`meal-name-${meal.id}`}>
        <div class="meal-row">
          <time class="meal-date" datetime={meal.date}>{dateLabel(meal.date, true)}</time>
          <div class="meal-main">
            <h3 id={`meal-name-${meal.id}`}>
              <button class="meal-name" class:expanded={expanded === meal.id} aria-expanded={expanded === meal.id}
                aria-controls={`meal-details-${meal.id}`} onclick={() => expanded = expanded === meal.id ? null : meal.id}>
                <span>{meal.name}</span><Icon name="down" size={14}/>
              </button>
            </h3>
            <div class="meal-meta">
              <span class="meal-type">{meal.meal_type}</span>
              <span>{sources[meal.source] || meal.source}</span>
            </div>
          </div>
          <div class="portions" role="group" aria-label="Servings">
            <span class="portions-label" aria-hidden="true">Servings</span>
            <span><i class="person-dot ajla-dot"></i>Ajla <strong>{meal.ajla_servings}</strong></span>
            <span><i class="person-dot faris-dot"></i>Faris <strong>{meal.servings - meal.ajla_servings}</strong></span>
          </div>
          <div class="meal-price">
            <strong>{money(meal.cost_cents)}</strong>
            <small>{money(meal.per_serving_cents)} / serving</small>
            {#if meal.unpriced_ingredients}<small class="partial">Partial estimate</small>{/if}
          </div>
          <div class="controls" role="group" aria-label={`${meal.name} actions`}>{@render actions(meal)}</div>
        </div>

        <div class="meal-detail" id={`meal-details-${meal.id}`} hidden={expanded !== meal.id}>
          {#if expanded === meal.id}
            <div>
              <h4>Ingredients</h4>
              {#if meal.ingredients.length}
                <ul>
                  {#each meal.ingredients as ingredient}
                    <li><span>{ingredient.name}</span><small>{Number(ingredient.quantity)} {ingredient.unit}</small></li>
                  {/each}
                </ul>
              {:else}
                <p>No ingredients logged.</p>
              {/if}
              {#if meal.unpriced_ingredients}
                <p class="partial">{meal.unpriced_ingredients} {meal.unpriced_ingredients === 1 ? 'ingredient still needs' : 'ingredients still need'} a price.</p>
              {/if}
            </div>
            <div class="portion-costs">
              <h4>Estimated cost by person</h4>
              <dl>
                <div><dt><i class="person-dot ajla-dot"></i>Ajla</dt><dd>{money(meal.ajla_cost_cents)}</dd></div>
                <div><dt><i class="person-dot faris-dot"></i>Faris</dt><dd>{money(meal.faris_cost_cents)}</dd></div>
              </dl>
            </div>
          {/if}
        </div>
      </article>
    {/each}
  {:else}
    <div class="empty-state">
      <Icon name="food" size={24}/>
      <h3>{archived ? 'No archived meals' : 'No meals logged'}</h3>
    </div>
  {/if}
</section>

<style>
  .meal-log { --meal-columns: 104px minmax(0, 1fr) minmax(130px, .55fr) 112px 94px; }
  .log-header, .metrics, .log-columns, .meal-row, .meal-detail { padding-inline: 20px; }
  .log-header { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-block: 16px; }
  .log-header h2 { font-size: 17px; line-height: 1.3; }
  .log-header p, .metrics dt { margin-top: 4px; color: var(--muted); font-size: 12px; }
  .metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); margin: 0; padding-block: 11px; gap: 12px; border-top: 1px solid var(--line); background: var(--bg); }
  .metrics > div + div { border-left: 1px solid var(--line); padding-left: 12px; }
  .metrics dt, .portion-costs dt { display: flex; align-items: center; gap: 6px; margin: 0; }
  .metrics dd, .portion-costs dd { margin: 4px 0 0; font-weight: 600; font-variant-numeric: tabular-nums; }
  .log-columns, .meal-row { display: grid; grid-template-columns: var(--meal-columns); align-items: center; gap: 12px; }
  .log-columns { border-top: 1px solid var(--line); padding-block: 8px; font-size: 11px; color: var(--muted); }
  .column-cost { text-align: right; }
  .meal-record { border-top: 1px solid var(--line); }
  .meal-row { grid-template-areas: 'date meal servings price actions'; padding-block: 10px; }
  .meal-row:focus-within { background: var(--hover); }
  .meal-date { grid-area: date; white-space: nowrap; font-size: 12px; color: var(--muted); }
  .meal-main { grid-area: meal; min-width: 0; }
  .meal-name { display: inline-flex; gap: 6px; align-items: center; padding: 0; text-align: left; font-size: 14px; font-weight: 600; line-height: 1.3; }
  .meal-name span { overflow-wrap: anywhere; }
  .meal-name:hover, .meal-name.expanded { color: var(--green); }
  .meal-name :global(svg) { flex-shrink: 0; color: var(--muted); }
  .meal-name.expanded :global(svg) { transform: rotate(180deg); }
  .meal-meta, .portions { display: flex; align-items: center; flex-wrap: wrap; gap: 5px 10px; color: var(--muted); font-size: 11px; }
  .meal-meta { margin-top: 4px; }
  .meal-type { padding: 2px 6px; border-radius: 4px; background: var(--bg); color: var(--text); }
  .portions { grid-area: servings; font-size: 12px; }
  .portions > span { display: inline-flex; align-items: center; gap: 4px; white-space: nowrap; }
  .portions > .portions-label { display: none; }
  .portions strong { color: var(--text); font-variant-numeric: tabular-nums; }
  .person-dot { display: inline-block; flex: 0 0 7px; width: 7px; height: 7px; border-radius: 50%; }
  .ajla-dot { background: var(--person-1); }
  .faris-dot { background: var(--person-2); }
  .meal-price { grid-area: price; text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
  .meal-price strong { display: block; font-size: 15px; }
  .meal-price small { display: block; margin-top: 3px; font-size: 11px; color: var(--muted); }
  .partial, .meal-price .partial { color: #9a4c08; }
  :global([data-theme=dark]) .partial { color: #fbbf24; }
  .controls { grid-area: actions; }
  .meal-detail:not([hidden]) { display: grid; grid-template-columns: minmax(0, 1fr) minmax(164px, .42fr); gap: 18px 24px; padding-block: 14px; background: var(--bg); border-top: 1px solid var(--line); }
  .meal-detail h4 { margin: 0 0 8px; font-size: 12px; }
  .meal-detail p { margin: 6px 0 0; font-size: 12px; }
  .meal-detail ul { display: flex; flex-wrap: wrap; list-style: none; gap: 6px; padding: 0; margin: 0; }
  .meal-detail li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 3px 7px; padding: 4px 7px; border: 1px solid var(--line); border-radius: 5px; background: var(--surface); font-size: 12px; overflow-wrap: anywhere; }
  .meal-detail li small { color: var(--muted); font-size: 11px; }
  .portion-costs dl { display: flex; flex-wrap: wrap; gap: 8px 18px; margin: 0; font-size: 12px; }
  .meal-log .empty-state { border-top: 1px solid var(--line); padding: 22px 16px; }

  @media (max-width: 940px) {
    .log-columns { display: none; }
    .portions > .portions-label { display: inline; font-size: 11px; }
    .meal-row {
      grid-template-columns: minmax(0, 1fr) max-content;
      grid-template-areas: 'meal price' 'date actions' 'servings actions';
      gap: 4px 12px;
    }
  }
  @media (max-width: 500px) {
    .log-header, .metrics, .meal-row, .meal-detail { padding-inline: 14px; }
    .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .metrics > div:nth-child(odd) { border: 0; padding-left: 0; }
    .meal-detail:not([hidden]) { grid-template-columns: 1fr; }
  }
</style>
