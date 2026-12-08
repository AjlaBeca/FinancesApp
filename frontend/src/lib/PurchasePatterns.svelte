<script lang="ts">
  import Icon from './Icon.svelte';
  import { formatMonth, type Row } from './api';

  let { rows, period, loading, unavailable, onPeriodChange }: {
    rows: Row[];
    period: number;
    loading: boolean;
    unavailable: boolean;
    onPeriodChange: (period: number) => void;
  } = $props();

  const pageSizes = [10, 25, 50];
  const number = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 4 });
  const currency = new Intl.NumberFormat('en-IE', { style: 'currency', currency: 'EUR' });
  const date = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
  let query = $state('');
  let order = $state('frequency');
  let pageSize = $state(pageSizes[0]);
  let page = $state(1);
  let expanded = $state<string | null>(null);
  const products = $derived(rows.map(row => ({
    row,
    searchText: `${row.name} ${row.key}`.toLocaleLowerCase().replace(/\s+/g, ' ')
  })));
  const results = $derived.by(() => {
    const search = query.toLocaleLowerCase().trim().replace(/\s+/g, ' ');
    const matches = products.filter(product => product.searchText.includes(search)).map(product => product.row);
    if (order === 'spending') matches.sort((a, b) => b.total_cents - a.total_cents);
    if (order === 'recent') matches.sort((a, b) => b.last_purchased.localeCompare(a.last_purchased));
    return matches;
  });
  const pageCount = $derived(Math.max(1, Math.ceil(results.length / pageSize)));
  const currentPage = $derived(Math.min(page, pageCount));
  const offset = $derived((currentPage - 1) * pageSize);
  const visibleProducts = $derived(results.slice(offset, offset + pageSize));
  $effect(() => { if (page > pageCount) page = pageCount; });

  function quantityLabel(quantities: Row[]) {
    return quantities.map(({ unit, quantity }) => {
      const value = Number(quantity);
      if (value >= 1000 && (unit === 'g' || unit === 'ml')) {
        return `${number.format(value / 1000)} ${unit === 'g' ? 'kg' : 'L'}`;
      }
      return `${number.format(value)} ${unit}`;
    }).join(' + ');
  }

  function changePage(next: number) {
    expanded = null;
    page = next;
  }

  function resetList() {
    changePage(1);
  }
</script>

<section class="card" aria-labelledby="pattern-heading" aria-busy={loading}>
  <div class="card-heading">
    <div>
      <h2 id="pattern-heading">Purchase patterns</h2>
      <p>Compare products from your itemized receipts.</p>
    </div>
  </div>
  <div class="pattern-controls">
    <label>Product
      <span class="product-search">
        <span class="search-icon"><Icon name="search" size={16}/></span>
        <input type="search" placeholder="Search products…" bind:value={query} oninput={resetList}/>
      </span>
    </label>
    <label>Period<select value={period} onchange={(event) => { resetList(); onPeriodChange(Number(event.currentTarget.value)); }}>
      <option value={0}>All time</option>
      <option value={12}>Last 12 months</option>
      <option value={3}>Last 3 months</option>
    </select></label>
    <label>Sort by<select bind:value={order} onchange={resetList}>
      <option value="frequency">Most often</option>
      <option value="spending">Most spent</option>
      <option value="recent">Recently bought</option>
    </select></label>
  </div>
  {#if loading}
    <p class="empty-state" role="status">Loading purchase patterns…</p>
  {:else if unavailable}
    <p class="empty-state">Purchase patterns are unavailable.</p>
  {:else if results.length}
    <div class="table-scroll">
      <table>
        <colgroup><col/><col/><col/><col/><col/></colgroup>
        <thead><tr>
          <th scope="col">Product</th><th scope="col" class="amount">Receipts</th><th scope="col">Quantity bought</th>
          <th scope="col" class="amount">Spent</th><th scope="col">Last bought</th>
        </tr></thead>
        {#each visibleProducts as product (product.key)}
          <tbody>
            <tr class="product-row">
              <td><button class="text-button product-name" aria-expanded={expanded === product.key}
                aria-controls={expanded === product.key ? 'purchase-patterns-months' : undefined}
                onclick={() => expanded = expanded === product.key ? null : product.key}>
                <span>{product.name}</span><span class="product-chevron"><Icon name="down" size={14}/></span>
              </button></td>
              <td class="amount">{product.receipt_count}</td>
              <td>{quantityLabel(product.quantities)}</td>
              <td class="amount spent">{currency.format(product.total_cents / 100)}</td>
              <td class="last-bought">{date.format(new Date(product.last_purchased + 'T12:00:00'))}</td>
            </tr>
          </tbody>
          {#if expanded === product.key}
            <tbody class="history" id="purchase-patterns-months" aria-labelledby="purchase-patterns-months-title">
              <tr class="history-heading">
                <td colspan="5">
                  <h3 id="purchase-patterns-months-title">Monthly breakdown</h3>
                  <p class="mobile-last-bought">Last bought <time datetime={product.last_purchased}>{date.format(new Date(product.last_purchased + 'T12:00:00'))}</time></p>
                </td>
              </tr>
              {#each product.months as month (month.month)}
                <tr class="month-row">
                  <th scope="row"><time datetime={month.month}>{formatMonth(month.month)}</time></th>
                  <td class="amount">{month.receipt_count}</td>
                  <td>{quantityLabel(month.quantities)}</td>
                  <td class="amount">{currency.format(month.total_cents / 100)}</td>
                  <td class="last-bought"></td>
                </tr>
              {/each}
            </tbody>
          {/if}
        {/each}
      </table>
    </div>
    <div class="price-pagination">
      <span class="muted" aria-live="polite">
        {#if results.length === 1}1 product{:else}{offset + 1}–{offset + visibleProducts.length} of {results.length} products{/if}
      </span>
      <label>Rows per page<select aria-label="Purchase patterns rows per page" bind:value={pageSize} onchange={resetList}>
        {#each pageSizes as size}<option value={size}>{size}</option>{/each}
      </select></label>
      <div class="price-page-controls" role="group" aria-label="Purchase patterns pagination">
        <button class="button small" aria-label="Previous purchase patterns page" disabled={currentPage === 1} onclick={() => changePage(currentPage - 1)}>
          <span class="previous-price-icon"><Icon name="chevron" size={14}/></span>Previous
        </button>
        <span>Page {currentPage} of {pageCount}</span>
        <button class="button small" aria-label="Next purchase patterns page" disabled={currentPage === pageCount} onclick={() => changePage(currentPage + 1)}>
          Next<Icon name="chevron" size={14}/>
        </button>
      </div>
    </div>
  {:else}
    <div class="empty-state">
      <h3>{query.trim() ? 'No matching products' : 'No itemized purchases in this period'}</h3>
      <p>{query.trim() ? 'Try another product name.' : 'Add items when logging spending to see what you buy over time.'}</p>
    </div>
  {/if}
</section>

<style>
  .card-heading { padding-bottom: 14px; }
  .pattern-controls { display: grid; grid-template-columns: minmax(0, 1fr) repeat(2, minmax(125px, 160px)); gap: 12px; padding: 0 23px 16px; }
  .product-search { display: block; position: relative; }
  .product-search input { padding-inline-start: 34px; }
  .search-icon { position: absolute; inset-inline-start: 11px; top: 50%; transform: translateY(-50%); color: var(--muted); pointer-events: none; display: flex; }
  th, td { text-align: start; }
  .product-name { display: inline-flex; gap: 8px; align-items: center; text-align: start; white-space: normal; overflow-wrap: anywhere; min-height: 28px; padding-inline: 6px; margin-inline-start: -6px; border-radius: 6px; }
  .product-name:focus-visible { outline-offset: 1px; }
  .product-chevron { color: var(--muted); display: flex; flex-shrink: 0; }
  .product-name[aria-expanded='true'] .product-chevron { transform: rotate(180deg); }
  .product-row td { padding-block: 8px; border-bottom: 1px solid var(--line); }
  .product-row:hover { background: var(--bg); }
  .amount { white-space: nowrap; font-variant-numeric: tabular-nums; }
  .spent { font-weight: 600; }
  .last-bought { color: var(--muted); }
  .history, .history tr:hover { background: var(--bg); }
  .history-heading td { padding-block: 12px 4px; border-bottom: 0; }
  .history-heading h3 { font-size: 12px; font-weight: 600; }
  .month-row th, .month-row td { padding-block: 10px; border-top: 0; border-bottom: 0; }
  .month-row th { font-size: inherit; white-space: normal; }
  .month-row:last-child th, .month-row:last-child td { padding-bottom: 14px; border-bottom: 1px solid var(--line); }
  tbody:last-child tr:last-child th, tbody:last-child tr:last-child td { border-bottom: 0; }
  .mobile-last-bought { display: none; }
  @media (min-width: 1024px) {
    table { table-layout: fixed; }
    col:nth-child(1) { width: 28%; }
    col:nth-child(2) { width: 15%; }
    col:nth-child(3) { width: 23%; }
    col:nth-child(4) { width: 15%; }
    col:nth-child(5) { width: 19%; }
  }
  @media (max-width: 600px) {
    .pattern-controls { grid-template-columns: repeat(2, minmax(0, 1fr)); padding-inline: 18px; }
    .pattern-controls label:first-child { grid-column: 1 / -1; }
    th, td { padding-inline: 8px; }
    table th:first-child, table td:first-child { padding-left: 12px; }
    thead th:last-child, .last-bought { display: none; }
    .mobile-last-bought { display: block; margin-top: 4px; font-size: 11px; color: var(--muted); }
  }
</style>
