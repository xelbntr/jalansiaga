<script lang="ts">
  import { router } from '../router.svelte';

  interface Props {
    breadcrumbLabel?: string;
    backPath?: string;
    backLabel?: string;
  }

  let {
    breadcrumbLabel = undefined,
    backPath = '/dashboard',
    backLabel = 'Kembali ke Antrean',
  }: Props = $props();
</script>

<div class="flex flex-wrap items-center gap-2.5 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-xs">
  <span class="inline-flex items-center gap-1.5 rounded-lg bg-amber-100 px-2.5 py-1 text-xs font-bold text-amber-950">
    Area Petugas
  </span>

  <button
    type="button"
    onclick={() => router.navigate(backPath)}
    class="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
  >
    <span aria-hidden="true">&larr;</span>
    <span>{backLabel}</span>
  </button>

  {#if breadcrumbLabel}
    <span class="text-xs font-semibold text-slate-500">/ {breadcrumbLabel}</span>
  {/if}
</div>
