<script lang="ts">
  import { onMount } from 'svelte';
  import { getHealth } from '../api';
  import { isOfficerPage, router } from '../router.svelte';
  import type { HealthResponse } from '../types';

  let health = $state<HealthResponse | null>(null);
  let healthError = $state(false);
  let mobileOpen = $state(false);

  async function refreshHealth() {
    try {
      health = await getHealth();
      healthError = false;
    } catch {
      healthError = true;
    }
  }

  onMount(() => {
    refreshHealth();
    const timer = window.setInterval(refreshHealth, 15000);
    return () => window.clearInterval(timer);
  });

  function go(path: string, e: MouseEvent) {
    e.preventDefault();
    mobileOpen = false;
    router.navigate(path);
  }

  const navItems: Array<{ path: string; label: string; page: 'report' | 'track' | 'dashboard' | 'testlab' }> = [
    { path: '/', label: 'Lapor Jalan', page: 'report' },
    { path: '/lacak', label: 'Lacak Laporan', page: 'track' },
    { path: '/dashboard', label: 'Dashboard Petugas', page: 'dashboard' },
    { path: '/uji', label: 'Lab Uji API', page: 'testlab' },
  ];
</script>

<header class="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
  <div class="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
    <a
      href="/"
      onclick={(e) => go('/', e)}
      class="flex items-center gap-2.5 text-slate-900 transition hover:opacity-85"
    >
      <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-500 font-bold text-slate-950 shadow-sm">
        JS
      </div>
      <div>
        <div class="text-base font-bold leading-tight tracking-tight">JalanSiaga</div>
        <div class="text-[11px] font-medium text-slate-500">Deteksi &amp; Prioritas Jalan</div>
      </div>
    </a>

    <nav class="hidden items-center gap-1 md:flex" aria-label="Navigasi utama">
      {#each navItems as item}
        {@const active =
          item.page === 'dashboard'
            ? isOfficerPage(router.current.page)
            : router.current.page === item.page}
        <a
          href={item.path}
          onclick={(e) => go(item.path, e)}
          class="rounded-lg px-3.5 py-2 text-sm font-medium transition {active
            ? 'bg-slate-900 text-white shadow-xs'
            : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'}"
        >
          {item.label}
        </a>
      {/each}
    </nav>

    <div class="flex items-center gap-2.5">
      <button
        type="button"
        onclick={refreshHealth}
        title="Klik untuk memuat ulang status backend"
        class="hidden items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium transition sm:inline-flex {healthError
          ? 'border-red-200 bg-red-50 text-red-700'
          : health
            ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
            : 'border-slate-200 bg-slate-100 text-slate-600'}"
      >
        <span
          class="h-2 w-2 rounded-full {healthError
            ? 'bg-red-500'
            : health
              ? 'bg-emerald-500'
              : 'bg-slate-400'}"
        ></span>
        {#if healthError}
          Backend Offline
        {:else if health}
          Engine: {health.active_engine} · {health.report_count} laporan
        {:else}
          Menghubungkan...
        {/if}
      </button>

      <button
        type="button"
        class="inline-flex items-center justify-center rounded-lg border border-slate-200 p-2 text-slate-700 hover:bg-slate-100 md:hidden"
        aria-label="Buka menu navigasi"
        onclick={() => (mobileOpen = !mobileOpen)}
      >
        <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          {#if mobileOpen}
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
          {:else}
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16" />
          {/if}
        </svg>
      </button>
    </div>
  </div>

  {#if mobileOpen}
    <div class="border-t border-slate-200 bg-white px-4 py-3 md:hidden">
      <div class="flex flex-col gap-1">
        {#each navItems as item}
          {@const active =
            item.page === 'dashboard'
              ? isOfficerPage(router.current.page)
              : router.current.page === item.page}
          <a
            href={item.path}
            onclick={(e) => go(item.path, e)}
            class="rounded-lg px-3 py-2 text-sm font-medium {active
              ? 'bg-slate-900 text-white'
              : 'text-slate-700 hover:bg-slate-100'}"
          >
            {item.label}
          </a>
        {/each}
      </div>
    </div>
  {/if}
</header>
