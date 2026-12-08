<script lang="ts">
  import { untrack } from 'svelte';
  import { api, amount, toCents, today, money, categoryPath, quantityStepMinimum, type Row } from './api';
  import Icon from './Icon.svelte';
  import CategoryMark from './CategoryMark.svelte';
  let { initial = null, categories, merchants, saved, cancel, nextOddCentUserId = 1 }: { initial?: Row | null; categories: Row[]; merchants: Row[]; saved: () => void | Promise<void>; cancel: () => void; nextOddCentUserId?: number } = $props();
  // Dialogs mount for each edit; capture defaults once so refreshing data cannot overwrite a draft.
  const defaults = untrack(() => initial);
  let date = $state(defaults?.date || today());
  let merchantName = $state(untrack(() => merchants.find(m => m.id === defaults?.merchant_id)?.name || ''));
  let category = $state(untrack(() => defaults?.category_id || categories.find(c => c.name === 'Groceries')?.id || 1));
  const originalDiscount = defaults?.discount_cents ?? 0;
  let total = $state(defaults ? amount(defaults.total_cents + originalDiscount) : '');
  let discount = $state(originalDiscount ? amount(originalDiscount) : '');
  let payer = $state(defaults?.payer_id || 1);
  const initialShare = defaults?.allocations?.find((a: Row) => a.user_id === 1)?.amount_cents;
  let split = $state(!defaults || Math.abs(initialShare * 2 - defaults.total_cents) <= 1 ? 'equal' : initialShare === 0 ? 'faris' : initialShare === defaults.total_cents ? 'ajla' : 'fixed');
  const originalOddCentUser = defaults && defaults.total_cents % 2 === 1 && Math.abs(initialShare * 2 - defaults.total_cents) === 1 ? (initialShare > defaults.total_cents / 2 ? 1 : 2) : null;
  function equalShare(value: number) {
    const recipient = originalOddCentUser ?? nextOddCentUserId;
    return Math.floor(value / 2) + (recipient === 1 ? value % 2 : 0);
  }
  let ajla = $state(defaults ? amount(initialShare ?? 0) : '50');
  let items: Row[] = $state(defaults?.items?.map((i: Row) => ({ id: i.id, name: i.name, product_key: i.product_key, quantity: String(i.quantity), unit: i.unit, price: amount(i.total_cents), category_id: i.category_id, notes: i.notes || '' })) || []);
  let details = $state(!!defaults?.items?.length);
  let breakdown = $derived.by(() => {
    const amounts = new Map<number, number>();
    for (const item of items) {
      let value = 0; try { value = toCents(item.price || '0'); } catch {}
      amounts.set(Number(item.category_id), (amounts.get(Number(item.category_id)) || 0) + value);
    }
    return [...amounts].map(([id, value]) => ({id, value}));
  });
  let busy = $state(false);
  let error = $state('');
  const discountCents = $derived.by(() => {
    try { return toCents(discount.trim().replace(',', '.') || '0'); }
    catch { return null; }
  });
  const paidCents = $derived.by(() => {
    try {
      if (discountCents === null) return null;
      const subtotal = details
        ? items.reduce((sum, item) => sum + toCents(item.price || '0'), 0)
        : toCents(total || '0');
      const paid = subtotal - discountCents;
      return paid >= 0 ? paid : null;
    } catch { return null; }
  });
  let preview = $derived.by(() => {
    try {
      const value = paidCents ?? 0;
      const share = split === 'equal' ? equalShare(value) : split === 'ajla' ? value : split === 'faris' ? 0 : split === 'fixed' ? toCents(ajla || '0') : Number((BigInt(value) * BigInt(toCents(ajla || '0')) + 5000n) / 10000n);
      return [share, value - share];
    } catch { return [0,0]; }
  });
  function suggest() {
    const merchant = merchants.find(m => m.name.toLowerCase() === merchantName.toLowerCase());
    if (merchant?.suggested_category_id) category = merchant.suggested_category_id;
  }
  function itemTotal() { try { total = amount(items.reduce((sum, i) => sum + toCents(i.price || '0'), 0)); } catch { /* show validation on save */ } }
  async function submit(event: SubmitEvent) {
    event.preventDefault(); busy = true; error = '';
    try {
      if (discountCents === null) throw new Error('Enter a discount with at most two decimal places.');
      const receiptItems = details ? items.map(i => ({ id: i.id, name: i.name, product_key: i.product_key || '', quantity: String(i.quantity), unit: i.unit, total_cents: toCents(i.price), category_id: Number(i.category_id), notes: i.notes || null })) : [];
      const subtotal = receiptItems.length ? receiptItems.reduce((sum, item) => sum + item.total_cents, 0) : toCents(total);
      const value = subtotal - discountCents;
      if (discountCents && value <= 0) throw new Error('Discount must be less than the receipt subtotal.');
      if (value <= 0) throw new Error('Enter an amount greater than zero.');
      if (preview[0] < 0 || preview[1] < 0) throw new Error('Both shares must be within the total amount.');
      let merchant = merchants.find(m => m.name.toLowerCase() === merchantName.trim().toLowerCase());
      if (!merchant) merchant = await api('/merchants', 'POST', { name: merchantName.trim() });
      const base = { merchant_id: merchant!.id, category_id: receiptItems.length ? null : Number(category), total_cents: value, payer_id: payer, split: { mode: split, ajla: split === 'percent' || split === 'fixed' ? ajla : '50' }, archived: initial?.archived || false };
      const body = {
        ...base, date,
        exclude_from_averages: defaults?.exclude_from_averages ?? false,
        time: defaults?.time ?? null, location: defaults?.location ?? null, notes: defaults?.notes ?? null,
        discount_cents: discountCents, items: receiptItems
      };
      await api(`/transactions${initial ? '/' + initial.id : ''}`, initial ? 'PUT' : 'POST', body);
      await saved();
    } catch (e) { error = (e as Error).message; } finally { busy = false; }
  }
</script>
<form onsubmit={submit} class="entry-form">
  {#if error}<div class="form-error" role="alert">{error}</div>{/if}
  <div class="form-row"><label>Date<input type="date" bind:value={date} required /></label><label>Merchant<input list="merchant-options" bind:value={merchantName} oninput={(event) => { merchantName = event.currentTarget.value; suggest(); }} placeholder="Where did you spend?" required maxlength="120" autocomplete="off" /><datalist id="merchant-options">{#each merchants.filter(m => m.active) as m}<option value={m.name}></option>{/each}</datalist></label></div>
  {#if !details}
  <div class="form-row"><label><span class="label-heading">Amount <span class="label-hint">EUR</span></span><div class="amount-input"><span>€</span><input aria-label="Amount" inputmode="decimal" bind:value={total} placeholder="0.00" required pattern={'[0-9]+([.][0-9]{1,2})?'} /></div></label><label>Category<div class="category-select"><span class="category-field-icon"><CategoryMark category={categories.find(c => c.id === Number(category))} size={26}/></span><select aria-label="Category" bind:value={category}>{#each categories.filter(c => c.active || c.id === initial?.category_id) as c}<option value={c.id}>{categoryPath(c.id, categories)}</option>{/each}</select></div></label></div>
  {/if}
  <div class="form-row">
    <label>
      <span class="label-heading">Discount <span class="label-hint">optional</span></span>
      <div class="amount-input"><span>€</span><input aria-label="Discount" inputmode="decimal" bind:value={discount} placeholder="0.00" /></div>
    </label>
    {#if !details && discount.trim()}
      <div class="discount-total" aria-live="polite"><span>Amount paid</span><strong>{paidCents === null ? '—' : money(paidCents)}</strong></div>
    {/if}
  </div>
  <div class="field-label">Paid by</div><div class="person-options"><button type="button" class:selected={payer === 1} onclick={() => payer = 1}><span class="avatar ajla">A</span>Ajla{#if payer === 1}<Icon name="check" size={16} />{/if}</button><button type="button" class:selected={payer === 2} onclick={() => payer = 2}><span class="avatar faris">F</span>Faris{#if payer === 2}<Icon name="check" size={16} />{/if}</button></div>
  <div class="field-label">Who is it for?</div><div class="segmented split-options">{#each [{id:'equal',name:'50 / 50'},{id:'ajla',name:'Just Ajla'},{id:'faris',name:'Just Faris'},{id:'percent',name:'Custom %'},{id:'fixed',name:'Custom €'}] as opt}<button type="button" class:active={split === opt.id} onclick={() => {split = opt.id; ajla = opt.id === 'percent' ? '50' : amount(Math.ceil((paidCents ?? 0) / 2));}}>{opt.name}</button>{/each}</div>
  {#if split === 'percent' || split === 'fixed'}<label>Ajla's share ({split === 'percent' ? '%' : 'EUR'})<input bind:value={ajla} inputmode="decimal" required /></label>{/if}
  <div class="split-preview"><span>Ajla <b>{money(preview[0])}</b></span><span>Faris <b>{money(preview[1])}</b></span></div>
  <button class="text-button detail-toggle" type="button" onclick={() => { details = !details; if (!details && items.length) category = items[0].category_id; if (details && !items.length) items = [{name:'',quantity:'1',unit:'pcs',price:total,category_id:category,notes:''}]; if (details) itemTotal(); }}><Icon name={details ? 'close' : 'plus'} size={16}/>{details ? 'Remove item details' : 'Add individual items'}<span>optional</span></button>
  {#if details}<div class="item-editor">{#each items as item,i}
    <div class="purchase-item">
      <div class="receipt-item-fields">
        <label class="item-name">Item<input aria-label={`Item ${i+1} name`} bind:value={item.name} placeholder="Product name" required /></label>
        <label class="item-category">Category<div class="category-select"><span class="category-field-icon"><CategoryMark category={categories.find(c => c.id === Number(item.category_id))} size={26}/></span><select aria-label={`Item ${i+1} category`} bind:value={item.category_id} required>{#each categories.filter(c => c.active || c.id === item.category_id) as c}<option value={c.id}>{categoryPath(c.id, categories)}</option>{/each}</select></div></label>
        <label>Qty<input aria-label={`Item ${i+1} quantity`} bind:value={item.quantity} type="number" step="1" min={quantityStepMinimum(item.quantity)} required /></label>
        <label>Unit<select aria-label={`Item ${i+1} unit`} bind:value={item.unit}>{#each ['g','kg','ml','L','pcs','pack','bottle','can','dozen'] as unit}<option>{unit}</option>{/each}</select></label>
        <label>Total EUR<input aria-label={`Item ${i+1} total price`} bind:value={item.price} oninput={(event) => { item.price = event.currentTarget.value; itemTotal(); }} inputmode="decimal" required /></label>
        <button type="button" class="icon-button remove-item" aria-label="Remove item" onclick={() => {category = item.category_id; items = items.filter((_,n) => i !== n); if (items.length) itemTotal(); else details = false;}}><Icon name="close" size={15}/></button>
      </div>
      <details class="item-note" open={!!item.notes}>
        <summary>{item.notes ? 'Note' : 'Add note'}</summary>
        <input aria-label={`Item ${i+1} notes`} bind:value={item.notes} maxlength="2000" placeholder="Anything to remember" />
      </details>
    </div>
  {/each}<button class="button add-item-button" type="button" onclick={() => items = [...items,{name:'',quantity:'1',unit:'pcs',price:'',category_id:category,notes:''}]}><Icon name="plus" size={14}/>Another item</button><p class="helper">Use the total price for each line, not the unit price.</p></div>
  <section class="receipt-summary" aria-label="Receipt summary">
    <h3>Receipt summary</h3>
    <div class="receipt-breakdown" aria-live="polite">
      {#each breakdown as part}<div><span>{categoryPath(part.id, categories)}</span><strong>{money(part.value)}</strong></div>{/each}
      {#if discountCents}<div><span>Discount</span><strong>{money(-discountCents)}</strong></div>{/if}
      <div class="breakdown-total"><span>Total</span><strong>{paidCents === null ? '—' : money(paidCents)}</strong></div>
    </div>
  </section>{/if}
  <div class="modal-actions"><button type="button" class="button" onclick={cancel}>Cancel</button><button class="button primary" disabled={busy} type="submit">{busy ? 'Saving…' : initial ? 'Save changes' : 'Save spending'}<Icon name="arrow" size={16}/></button></div>
</form>

<style>
  .entry-form { font-size: 14px; }
  .entry-form label, .entry-form .field-label {
    font-size: 13px; font-weight: 500; line-height: 20px; color: var(--text);
  }
  .entry-form input, .entry-form select,
  .entry-form .form-row > label > input {
    font-family: inherit; font-size: 15px; font-weight: 400; line-height: 22px;
    height: 44px; letter-spacing: normal; border-radius: 8px; padding-block: 10px; padding-inline-start: 12px;
  }
  .entry-form input { padding-inline-end: 12px; }
  .entry-form input::placeholder { font-size: inherit; font-weight: 400; color: var(--muted); opacity: .75; }
  .entry-form input::-webkit-datetime-edit { font: inherit; padding: 0; }
  .entry-form .label-hint { font-size: 12px; font-weight: 400; }
  .entry-form .amount-input > span { top: 50%; transform: translateY(-50%); font-size: 15px; font-weight: 400; line-height: 22px; }
  .entry-form .amount-input input { padding-left: 32px; font-variant-numeric: tabular-nums; }
  .discount-total { display: flex; flex-direction: column; gap: 8px; font-size: 13px; font-weight: 500; }
  .discount-total strong { display: flex; align-items: center; min-height: 44px; font-size: 15px; font-variant-numeric: tabular-nums; }
  .entry-form .category-select { position: relative; display: block; }
  .entry-form .category-select select { width: 100%; padding-inline-start: 48px; }
  .category-field-icon { position: absolute; left: 12px; top: 50%; transform: translateY(-50%); display: flex; pointer-events: none; }
  .entry-form input:focus-visible, .entry-form select:focus-visible { outline: 2px solid var(--green); outline-offset: 2px; }

  .entry-form .item-editor { background: transparent; border: 0; padding: 0; margin: 0; }
  .receipt-item-fields { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(0, 1.4fr) 62px 90px 90px 28px; align-items: end; gap: 10px; }
  .receipt-item-fields label { min-width: 0; }
  .entry-form .receipt-item-fields input, .entry-form .receipt-item-fields select { height: 40px; padding-top: 8px; padding-bottom: 8px; font-size: 14px; }
  .remove-item { height: 40px; padding: 4px; }
  .purchase-item { padding: 8px 0 12px; margin-bottom: 8px; border-bottom: 1px solid var(--line); }
  .item-note { margin-top: 8px; }
  .item-note summary { color: var(--muted); font-size: 12px; cursor: pointer; width: fit-content; }
  .item-note input { margin-top: 8px; }
  .entry-form .add-item-button { margin-top: 8px; font-size: 14px; }
  .entry-form .item-editor .helper { margin-top: 12px; font-size: 12px; }
  .receipt-summary { margin: 28px 0 24px; padding: 20px; background: var(--bg); border-radius: 10px; }
  .receipt-summary h3 { font-size: 13px; font-weight: 500; color: var(--muted); margin-bottom: 10px; }
  @media (max-width: 700px) {
    .receipt-item-fields { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1fr) 28px; gap: 10px 8px; }
    .item-name, .item-category { grid-column: span 2; }
    .receipt-summary { padding: 16px; }
  }
  .receipt-breakdown { font-size: 14px; }
  .receipt-breakdown > div { display: flex; justify-content: space-between; gap: 16px; padding: 6px 0; }
  .receipt-breakdown .breakdown-total { border-top: 1px solid var(--line); margin-top: 12px; padding-top: 16px; font-size: 16px; font-weight: 600; }
</style>
