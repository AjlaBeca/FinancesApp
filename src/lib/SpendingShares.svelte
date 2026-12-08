<script lang="ts">
  import { formatDateRange, formatMonth, money, type Row } from './api';

  let { people, periods, weekly = false, inspect }: {
    people: Row[];
    periods: Row[];
    weekly?: boolean;
    inspect?: (date: string) => void;
  } = $props();
</script>

<section class="card below" aria-labelledby="share-heading">
  <div class="card-heading">
    <h2 id="share-heading">Spending by person</h2>
  </div>

  {#if periods.length}
    <div class="table-scroll">
      <table>
        <thead><tr>
          <th scope="col">{weekly ? 'Week' : 'Month'}</th>
          {#each people as person}
            <th scope="col" class="numeric"><span class="person-label"><i style:background={`var(--person-${person.id})`}></i>{person.name}</span></th>
          {/each}
          <th scope="col" class="numeric">Total</th>
        </tr></thead>
        <tbody>
          {#each periods.toReversed() as period (period.date)}
            <tr>
              <th scope="row">
                {#if inspect}
                  <button class="text-button period-link" onclick={() => inspect(period.date)}>
                    {#if weekly}
                      <span>Week {period.week}</span>
                      <small>{formatDateRange(period.start, period.end, true)}</small>
                    {:else}
                      {formatMonth(period.date)}
                    {/if}
                  </button>
                {:else}
                  {formatMonth(period.date)}
                {/if}
              </th>
              {#each people as person}<td class="numeric">{money(period.allocations[person.id])}</td>{/each}
              <td class="numeric"><strong>{money(period.total_cents)}</strong></td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}

</section>

<style>
  .card-heading { padding-block: 13px; }
  .table-scroll { max-height: 300px; }
  thead th { position: sticky; top: 0; z-index: 1; padding-block: 8px; }
  tbody th, tbody td { padding-block: 5px; }
  th[scope='row'] { background: var(--surface); font-size: 13px; }
  .person-label { display: inline-flex; align-items: center; gap: 6px; }
  .person-label i { width: 8px; height: 8px; border-radius: 2px; }
  .period-link { display: inline-flex; align-items: baseline; gap: 10px; text-align: left; min-height: 24px; }
  .period-link small { color: var(--muted); font-size: 11px; font-weight: 400; }
  .numeric { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
  @media (max-width: 560px) {
    th, td { padding-inline: 10px; }
    .period-link { flex-direction: column; align-items: flex-start; gap: 2px; }
  }
</style>
