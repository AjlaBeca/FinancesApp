<script lang="ts">
  import { untrack } from 'svelte';
  import { api, amount, toCents, today, money, quantityStepMinimum, type Row } from './api';
  import Icon from './Icon.svelte';
  let { initial = null, transactions = [], prices = [], saved, cancel }: { initial?: Row | null; transactions?: Row[]; prices?: Row[]; saved: () => void | Promise<void>; cancel: () => void } = $props();
  const defaults = untrack(() => initial);
  let name = $state(defaults?.name || '');
  let date = $state(defaults?.date || today());
  let servings = $state(defaults?.servings || 2);
  let ajla = $state(defaults?.ajla_servings ?? 1);
  let mealType = $state(defaults?.meal_type || 'Dinner');
  let source = $state(defaults?.source || 'home-cooked');
  let manual = $state(defaults?.manual_cost_cents != null ? amount(defaults.manual_cost_cents) : '');
  let transaction = $state(defaults?.transaction_id || '');
  let ingredients: Row[] = $state(defaults?.ingredients?.map((i: Row) => ({purchase_item_id:i.purchase_item_id || null,name:i.name,product_key:i.product_key,quantity:String(i.quantity),unit:i.unit,fallback:amount(i.fallback_cents)})) || []);
  const unitFactors: Record<string,[string,number]> = {kg:['g',1000],g:['g',1],L:['ml',1000],l:['ml',1000],ml:['ml',1],pcs:['pcs',1],dozen:['pcs',12]};
  let productSearch = $state('');
  const purchasedProducts = $derived.by(() => {
    const products = new Map<string, Row>();
    for (const item of prices) {
      const key = JSON.stringify([item.product_key, item.base_unit]);
      if (item.date <= date && !products.has(key)) products.set(key, item);
    }
    return [...products.values()];
  });
  const matchingProducts = $derived(purchasedProducts.filter(item =>
    `${item.name} ${item.product_key}`.toLocaleLowerCase().includes(productSearch.trim().toLocaleLowerCase())));
  function alreadyAdded(item: Row) {
    return ingredients.some(i => i.product_key === item.product_key && (unitFactors[i.unit]?.[0] || i.unit) === item.base_unit);
  }
  function addPurchasedProduct(item: Row) {
    if (alreadyAdded(item)) return;
    const unit = item.base_unit;
    const quantity = unit === 'g' || unit === 'ml' ? '100' : '1';
    ingredients = [...ingredients, {name:item.name, product_key:item.product_key, quantity, unit, fallback:'', purchase_item_id:null}];
    productSearch = '';
  }
  const linkedPurchase = $derived(transactions.find(t => t.id === Number(transaction)));
  function selectPurchaseItem(item: Row, checked: boolean) {
    if (checked) ingredients = [...ingredients, {purchase_item_id:item.id,name:item.name,product_key:item.product_key,quantity:String(item.quantity),unit:item.unit,fallback:amount(item.total_cents)}];
    else ingredients = ingredients.filter(i => i.purchase_item_id !== item.id);
  }
  function usedCost(item: Row) {
    const used = ingredients.find(i => i.purchase_item_id === item.id);
    if (!used) return 0;
    const [base, factor] = unitFactors[used.unit] || [used.unit,1];
    const [purchasedBase, purchasedFactor] = unitFactors[item.unit] || [item.unit,1];
    return base === purchasedBase ? Math.round(Number(used.quantity || 0)*factor/(Number(item.quantity)*purchasedFactor)*item.total_cents) : item.total_cents;
  }
  let busy = $state(false);
  let error = $state('');
  async function submit(event: SubmitEvent) {
    event.preventDefault(); error = ''; busy = true;
    try {
      const body = {
        name, date, meal_type: mealType, source, archived: initial?.archived || false,
        servings: Number(servings), ajla_servings: Number(ajla),
        manual_cost_cents: manual ? toCents(manual) : null,
        transaction_id: transaction ? Number(transaction) : null,
        recipe_id: initial?.recipe_id || null,
        ingredients: ingredients.map(ingredient => ({
          purchase_item_id: ingredient.purchase_item_id || null,
          name: ingredient.name, product_key: ingredient.product_key || '',
          quantity: String(ingredient.quantity), unit: ingredient.unit,
          fallback_cents: toCents(ingredient.fallback || '0')
        }))
      };
      const path = initial?.id ? '/meals/' + initial.id : '/meals';
      await api(path, initial?.id ? 'PUT' : 'POST', body);
      await saved();
    } catch (e) { error = (e as Error).message; } finally {busy = false;}
  }
</script>
<form onsubmit={submit} class="entry-form">
  {#if error}<div class="form-error" role="alert">{error}</div>{/if}
  <label>Meal name<input bind:value={name} placeholder="e.g. Chicken & rice bowls" required maxlength="120" /></label>
  <div class="form-row"><label>Date<input type="date" bind:value={date} required /></label><label>Meal type<select aria-label="Meal type" bind:value={mealType}>{#each ['Breakfast','Lunch','Dinner','Snack','Other'] as t}<option>{t}</option>{/each}</select></label></div>
  <div class="form-row"><label>Total servings<input type="number" min="1" max="100" bind:value={servings} required /></label><label>Ajla's servings<input type="number" min="0" max={servings} bind:value={ajla} required /><span class="helper">Faris: {Math.max(0,servings-ajla)} servings</span></label></div>
  <label>Source<select bind:value={source}><option value="home-cooked">Home-cooked</option><option value="restaurant">Restaurant</option><option value="takeaway">Takeaway</option><option value="other">Other</option></select></label>
  {#if !transaction}
    <section class="product-picker" aria-label="Choose ingredients from purchase history">
      <label>Search purchased products<input type="search" bind:value={productSearch} placeholder="Search eggs, milk, chicken…" onkeydown={(event) => { if (event.key === 'Enter') event.preventDefault(); }}/></label>
      <p class="helper">Choose a product and enter the amount you used. Costs use the latest purchase price on or before the meal date.</p>
      <div class="product-results">
        {#each matchingProducts.slice(0,8) as item}
          <button type="button" class="product-result" aria-label={`Add ${item.name} (${item.base_unit})`} disabled={alreadyAdded(item)} onclick={() => addPurchasedProduct(item)}>
            <span><strong>{item.name}</strong><small>{money(item.price_per_unit_cents)} / {item.price_unit}</small></span>
            <span class="product-action">{alreadyAdded(item) ? 'Added' : 'Add'}<Icon name={alreadyAdded(item) ? 'check' : 'plus'} size={15}/></span>
          </button>
        {:else}<p class="helper">{purchasedProducts.length ? 'No matching products. Try another name or add an ingredient manually.' : 'Itemized purchases on or before the meal date appear here.'}</p>{/each}
      </div>
      {#if matchingProducts.length > 8}<p class="helper">Showing 8 of {matchingProducts.length} products. Search to narrow the list.</p>{/if}
    </section>
  {/if}
  <div class="form-section-heading"><span class="field-label">Ingredients</span><span class="label-hint">Latest known purchase prices</span></div>
  <div class="item-editor"><div class="item-labels"><span>Ingredient</span><span>Qty</span><span>Unit</span><span>Fallback €</span><span></span></div>{#each ingredients as ingredient,i}<div class="item-row"><input aria-label={`Ingredient ${i+1} name`} bind:value={ingredient.name} placeholder="Product name" required /><input aria-label={`Ingredient ${i+1} quantity`} type="number" step="1" min={quantityStepMinimum(ingredient.quantity)} bind:value={ingredient.quantity} required /><select aria-label={`Ingredient ${i+1} unit`} bind:value={ingredient.unit}>{#each ['g','kg','ml','L','pcs','pack','bottle','can','dozen'] as u}<option>{u}</option>{/each}</select><input aria-label={`Ingredient ${i+1} fallback cost`} bind:value={ingredient.fallback} inputmode="decimal" /><button type="button" class="icon-button" aria-label="Remove ingredient" onclick={() => ingredients = ingredients.filter((_,n) => n !== i)}><Icon name="close" size={15}/></button></div>{/each}<button type="button" class="text-button" onclick={() => ingredients = [...ingredients,{name:'',quantity:'100',unit:'g',fallback:''}]}><Icon name="plus" size={16}/>Add ingredient</button></div>
  <p class="helper">Match ingredient names to purchase items. Fallback is the total cost of this ingredient quantity when no purchase price is available. Meals use the latest price on or before their date.</p>
  <details class="optional-details" open={!!manual || !!transaction}><summary>Use a known meal cost or link spending</summary><label>Known total cost <span class="label-hint">optional, EUR</span><input bind:value={manual} inputmode="decimal" placeholder="Calculated from ingredients if left empty" /></label><label>Link a purchase <span class="label-hint">optional</span><select bind:value={transaction} onchange={() => ingredients = ingredients.filter(i => !i.purchase_item_id)}><option value="">No linked purchase</option>{#each transactions as t}<option value={t.id}>{t.date} · {t.merchant} · {money(t.total_cents)}</option>{/each}</select></label>{#if linkedPurchase?.items?.length}
    <div class="purchase-items"><p class="helper">Select only the items used in this meal. Adjust quantities in the ingredients above.</p>
    {#each linkedPurchase.items as item}
      <label class="purchase-choice"><input type="checkbox" checked={ingredients.some(i => i.purchase_item_id === item.id)} onchange={(event) => selectPurchaseItem(item,event.currentTarget.checked)}/><span>{item.name}<small>{Number(item.quantity)} {item.unit} purchased</small></span><strong>{money(ingredients.some(i => i.purchase_item_id === item.id) ? usedCost(item) : item.total_cents)}</strong></label>
    {/each}
    <div class="selected-cost"><span>Selected items</span><strong>{money(linkedPurchase.items.reduce((sum: number, item: Row) => sum + usedCost(item), 0))}</strong></div></div>
    <p class="helper">Selected item costs take priority over a manual meal cost. The purchase total stays unchanged.</p>
    {:else}<p class="helper">A purchase without items can represent a whole meal bill. With ingredients, only their costs are used. This never changes spending.</p>{/if}</details>
  <div class="modal-actions"><button type="button" class="button" onclick={cancel}>Cancel</button><button class="button primary" disabled={busy}>{busy ? 'Saving…' : 'Save meal'}<Icon name="check" size={16}/></button></div>
</form>

<style>
  .product-picker { margin: 20px 0; padding: 16px; border: 1px solid var(--line); border-radius: 10px; }
  .product-picker > .helper { margin: 8px 0 12px; }
  .product-results { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 8px; }
  .product-result { display: flex; align-items: center; justify-content: space-between; gap: 12px; border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; text-align: left; background: var(--surface); }
  .product-result:not(:disabled):hover { border-color: var(--green); background: var(--hover); }
  .product-result strong { font-size: 13px; font-weight: 500; overflow-wrap: anywhere; }
  .product-result small { display: block; color: var(--muted); font-size: 12px; margin-top: 4px; }
  .product-action { display: flex; align-items: center; gap: 5px; color: var(--green); font-size: 12px; flex-shrink: 0; }
  @media(max-width:600px) { .product-results { grid-template-columns: 1fr; } }

  .purchase-items { margin-top: 16px; }
  .entry-form .purchase-choice { display: flex; flex-direction: row; align-items: center; gap: 12px; padding: 12px 0; border-bottom: 1px solid var(--line); cursor: pointer; }
  .purchase-choice input { width: 16px; height: 16px; flex-shrink: 0; accent-color: var(--green); }
  .purchase-choice span { flex: 1; }
  .purchase-choice small { display: block; font-size: 12px; color: var(--muted); font-weight: 400; margin-top: 4px; }
  .selected-cost { display: flex; justify-content: space-between; padding-top: 16px; }

</style>
