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

  function go(path: string, e: MouseEvent) {
    e.preventDefault();
    router.navigate(path);
  }

  const tabs = [
    {
      label: 'Antrean & Peta',
      path: '/dashboard',
      match: () =>
        router.current.page === 'dashboard' || router.current.page === 'report_detail',
    },
    {
      label: 'Jadwal Inspeksi',
      path: '/dashboard/inspeksi',
      match: () => router.current.page === 'inspections',
    },
    {
      label: 'Kalibrasi Bobot',
      path: '/dashboard/pengaturan',
      match: () => router.current.page === 'settings',
    },
  ];
</script>

<div class="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-xs sm:flex-row sm:items-center sm:justify-between">
  <div class="flex flex-wrap items-center gap-2.5">
    <span class="inline-flex items-center gap-1.5 rounded-lg bg-amber-100 px-2.5 py-1 text-xs font-bold text-amber-950">
      Area Petugas
    </span>

    {#if breadcrumbLabel}
      <button
        type="button"
        onclick={() => router.navigate(backPath)}
        class="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
      >
        <span aria-hidden="true">&larr;</span>
        <span>{backLabel}</span>
      </button>
      <span class="text-xs font-semibold text-slate-500">/ {breadcrumbLabel}</span>
    {:else}
      <span class="text-xs text-slate-500">
        Verifikasi Human-in-the-Loop, Penjadwalan Inspeksi &amp; Kalibrasi Prioritas
      </span>
    {/if}
  </div>

  <nav class="flex flex-wrap items-center gap-1.5" aria-label="Navigasi area petugas">
    {#each tabs as tab}
      {@const active = tab.match()}
      <a
        href={tab.path}
        onclick={(e) => go(tab.path, e)}
        class="rounded-lg px-3 py-1.5 text-xs font-semibold transition {active
          ? 'bg-slate-900 text-white shadow-xs'
          : 'border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'}"
      >
        {tab.label}
      </a>
    {/each}
  </nav>
</div>
