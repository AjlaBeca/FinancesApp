<script lang="ts">
  import Icon from './Icon.svelte';
  import type { Row } from './api';
  let { category, size = 32 }: { category?: Row; size?: number } = $props();
</script>
<span class="category-mark" class:custom-logo={!!category?.image_data} style={`--category-color:${category?.color || '#10b981'};width:${size}px;height:${size}px`} aria-hidden="true">
  {#if category?.image_data}
    <img src={category.image_data} alt="" width={size} height={size}/>
  {:else}
    <Icon name={category?.icon || 'tag'} size={Math.round(size * .58)}/>
  {/if}
</span>
<style>
  .category-mark { display:inline-flex; align-items:center; justify-content:center; flex-shrink:0; border-radius:7px; color:var(--category-color); background:color-mix(in srgb,var(--category-color) 13%,var(--surface)); }
  .custom-logo { background:#fff; border:1px solid var(--line); }
  img { width:100%; height:100%; object-fit:contain; padding:3px; border-radius:inherit; }
</style>
