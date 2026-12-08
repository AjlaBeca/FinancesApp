<script lang="ts">
  import { untrack } from 'svelte';
  import Icon from './Icon.svelte';
  import CategoryMark from './CategoryMark.svelte';
  import { categoryIcons } from './category-icons';
  import { api, amount, toCents, today, categoryPath, type Row } from './api';
  let { kind, initial = null, categories = [], balance, saved, cancel }: { kind: string; initial?: Row | null; categories?: Row[]; balance?: Row; saved: () => void; cancel: () => void } = $props();
  const defaults = untrack(() => initial);
  const initialBalance = untrack(() => balance);
  let name = $state(defaults?.name || '');
  let category = $state(defaults?.parent_id || defaults?.category_id || '');
  let color = $state(defaults?.color || '#10b981');
  let icon = $state(defaults?.icon || 'tag');
  let imageData: string | null = $state(defaults?.image_data || null);
  let uploading = $state(false);
  let foodGroup = $state(defaults?.food_group || '');
  let location = $state(defaults?.location || '');
  let active = $state(defaults?.active ?? true);
  let date = $state(defaults?.date || today());
  let from = $state(defaults?.from_user_id || initialBalance?.from_user_id || 2);
  let total = $state(amount(defaults?.amount_cents || initialBalance?.amount_cents || 0));
  let error = $state('');
  let busy = $state(false);
  async function chooseLogo(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    error = '';
    if (!['image/png','image/jpeg','image/webp'].includes(file.type) || file.size > 2 * 1024 * 1024) {
      error = 'Choose a PNG, JPG, or WebP logo smaller than 2 MB.';
      input.value = '';
      return;
    }
    uploading = true;
    try {
      imageData = await new Promise<string>((resolve,reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = () => reject(new Error('Could not read the selected image.'));
        reader.readAsDataURL(file);
      });
    } catch (e) { error = (e as Error).message; }
    finally { uploading = false; input.value = ''; }
  }
  async function submit(e: SubmitEvent) {
    e.preventDefault(); busy = true; error = '';
    try {
      const body = kind === 'settlements' ? {date,from_user_id:Number(from),to_user_id:from === 1 ? 2 : 1,amount_cents:toCents(total),archived:initial?.archived || false} : kind === 'categories' ? {name,parent_id:category ? Number(category) : null,color,active,food_group:foodGroup || null,icon,image_data:imageData} : {name,category_id:category ? Number(category) : null,location:location || null,active};
      await api(`/${kind}${initial ? '/' + initial.id : ''}`,initial ? 'PUT' : 'POST',body);
      saved();
    } catch (e) {error = (e as Error).message;} finally {busy = false;}
  }
</script>
<form class="entry-form" onsubmit={submit}>
  {#if error}<div class="form-error" role="alert">{error}</div>{/if}
  {#if kind === 'settlements'}
    <label>Date<input type="date" bind:value={date} required /></label><label>Who made the payment?<select bind:value={from}><option value={2}>Faris paid Ajla</option><option value={1}>Ajla paid Faris</option></select></label><label>Amount paid (EUR)<input bind:value={total} inputmode="decimal" required /></label><p class="helper">Record money you have already transferred. Your spending history stays intact and the shared balance updates immediately.</p>
  {:else}
    <label>Name<input bind:value={name} required maxlength="100" /></label><label>{kind === 'categories' ? 'Parent category' : 'Category suggestion'}<select bind:value={category}><option value="">{kind === 'categories' ? 'Top-level category' : 'Use transaction history'}</option>{#each categories.filter(c => c.id !== (kind === 'categories' ? initial?.id : -1)) as c}<option value={c.id}>{categoryPath(c.id,categories)}</option>{/each}</select></label>
    {#if kind === 'categories'}
      <fieldset class="category-artwork">
        <legend>Category icon or logo</legend>
        <div class="artwork-preview"><CategoryMark category={{icon,color,image_data:imageData}} size={48}/><div><strong>{name || 'Your category'}</strong><p>{imageData ? 'Custom logo' : categoryIcons.find(([id]) => id === icon)?.[1] || 'Category icon'}</p></div><label class="color-choice">Color<input type="color" bind:value={color}/></label></div>
        <div class="icon-picker" role="group" aria-label="Choose a category icon">
          {#each categoryIcons as [id,label]}<button type="button" class:selected={icon === id && !imageData} aria-label={label} aria-pressed={icon === id && !imageData} title={label} onclick={() => {icon=id;imageData=null;}}><Icon name={id} size={20}/></button>{/each}
        </div>
        <div class="logo-actions"><label class="button upload-logo"><Icon name="plus" size={16}/>{imageData ? 'Replace logo' : 'Upload your logo'}<input type="file" accept="image/png,image/jpeg,image/webp" aria-label="Upload category logo" onchange={chooseLogo} disabled={uploading}/></label>{#if imageData}<button type="button" class="text-button" onclick={() => imageData=null}>Remove logo</button>{/if}</div>
        <p class="helper">PNG, JPG or WebP, up to 2 MB. Great for a provider logo, like Drei. Saved with your category and included in backups.</p>
      </fieldset>
    {:else}<label>Location <span class="label-hint">optional</span><input bind:value={location} /></label>{/if}
    {#if kind === 'categories'}<label>Food analysis group<select bind:value={foodGroup}><option value="">Inherit from parent / not food</option><option value="groceries">Groceries</option><option value="eating-out">Eating out</option><option value="coffee-snacks">Coffee & snacks</option></select></label>{/if}
    <label class="checkbox-label"><input type="checkbox" bind:checked={active} />Active</label>
  {/if}
  <div class="modal-actions"><button type="button" class="button" onclick={cancel}>Cancel</button><button class="button primary" disabled={busy || uploading}>{busy ? 'Saving…' : 'Save ' + (kind === 'settlements' ? 'settlement' : kind === 'categories' ? 'category' : 'merchant')}</button></div>
</form>

<style>
  .category-artwork{border:1px solid var(--line);border-radius:8px;padding:15px;margin:0 0 20px;min-width:0}
  legend{padding:0 6px;font-size:13px;font-weight:500}
  .artwork-preview{display:flex;align-items:center;gap:12px;margin-bottom:16px}
  .artwork-preview strong{font-size:14px;overflow-wrap:anywhere}
  .artwork-preview p{color:var(--muted);font-size:12px;margin-top:5px}
  .color-choice{margin-left:auto;flex-shrink:0;font-size:11px;gap:5px}
  .color-choice input{height:30px;width:48px;padding:3px}
  .icon-picker{display:grid;grid-template-columns:repeat(auto-fit,minmax(36px,1fr));gap:6px}
  .icon-picker button{height:38px;display:grid;place-items:center;border:1px solid var(--line);border-radius:6px;color:var(--muted)}
  .icon-picker button:hover{color:var(--green);background:var(--hover)}
  .icon-picker button.selected{background:var(--green-light);color:var(--green);border-color:var(--green)}
  .logo-actions{display:flex;align-items:center;gap:14px;margin:16px 0 10px;flex-wrap:wrap}
  .upload-logo{position:relative;flex-direction:row;cursor:pointer;overflow:hidden}
  .upload-logo:focus-within{outline:2px solid var(--green);outline-offset:3px}
  .upload-logo input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer}
</style>
