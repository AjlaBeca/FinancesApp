<script lang="ts">
  import { onMount, type Snippet } from 'svelte';
  import Icon from './Icon.svelte';
  let { title, subtitle = '', close, children, wide = false, roomy = false }: { title: string; subtitle?: string; close: () => void; children: Snippet; wide?: boolean; roomy?: boolean } = $props();
  let dialog: HTMLDialogElement;
  onMount(() => { dialog.showModal(); return () => dialog.close(); });
</script>
<dialog bind:this={dialog!} class:wide class:roomy oncancel={(e) => { e.preventDefault(); close(); }}>
  <div class="modal-heading"><div><h2>{title}</h2>{#if subtitle}<p>{subtitle}</p>{/if}</div><button class="icon-button" aria-label="Close dialog" onclick={close}><Icon name="close" /></button></div>
  {@render children()}
</dialog>

<style>
  dialog.roomy { width: 880px; }
</style>
