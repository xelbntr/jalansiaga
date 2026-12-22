<script lang="ts">
  import { getHealth } from '../api';
  import { isOfficerPage, router } from '../router.svelte';
  import { workerAuth } from '../stores/auth.svelte';
  import type { HealthResponse } from '../types';

  let health = $state<HealthResponse | null>(null);
  let healthLoading = $state(false);
  let healthError = $state(false);
  let infoOpen = $state(false);
  let mobileOpen = $state(false);
  let infoContainerEl = $state<HTMLDivElement | null>(null);

  async function refreshHealth() {
    healthLoading = true;
    try {
      health = await getHealth();
      healthError = false;
    } catch {
      health = null;
      healthError = true;
    } finally {
      healthLoading = false;
    }
  }

  function toggleInfo() {
    infoOpen = !infoOpen;
    if (infoOpen) {
      refreshHealth();
    }
  }

  function handleWindowClick(event: MouseEvent) {
    if (!infoOpen || !infoContainerEl) return;
    const target = event.target as Node | null;
    if (target && !infoContainerEl.contains(target)) {
      infoOpen = false;
    }
  }

  function handleWindowKeydown(event: KeyboardEvent) {
    if (event.key === 'Escape' && infoOpen) {
      infoOpen = false;
    }
  }

  function go(path: string, e: MouseEvent) {
    e.preventDefault();
    mobileOpen = false;
    infoOpen = false;
    router.navigate(path);
  }

  function handleLogout() {
    mobileOpen = false;
    infoOpen = false;
    workerAuth.logout();
    if (isOfficerPage(router.current.page)) {
      router.navigate('/');
    }
  }

  const navItems: Array<{ path: string; label: string; page: 'report' | 'track' | 'dashboard' }> = [
    { path: '/', label: 'Lapor Jalan', page: 'report' },
    { path: '/lacak', label: 'Lacak Laporan', page: 'track' },
    { path: '/dashboard', label: 'Dashboard Petugas', page: 'dashboard' },
  ];
</script>

<svelte:window onclick={handleWindowClick} onkeydown={handleWindowKeydown} />

<header class="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
  <div class="flex w-full items-center justify-between gap-4 px-4 py-3 sm:px-6 md:grid md:grid-cols-[1fr_auto_1fr] lg:px-8">
    <a
      href="/"
      onclick={(e) => go('/', e)}
      class="flex items-center gap-2.5 justify-self-start text-slate-900 transition hover:opacity-85"
    >
      <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-500 font-bold text-slate-950 shadow-sm">
        JS
      </div>
      <div class="text-base font-bold leading-tight tracking-tight">JalanSiaga</div>
    </a>

    <nav class="hidden items-center justify-self-center gap-7 md:flex" aria-label="Navigasi utama">
      {#each navItems as item}
        {@const locked = item.page === 'dashboard' && !workerAuth.isAuthenticated}
        {@const active =
          item.page === 'dashboard'
            ? isOfficerPage(router.current.page)
            : router.current.page === item.page}
        {#if locked}
          <span
            aria-disabled="true"
            title="Login petugas untuk mengakses dashboard"
            class="inline-flex cursor-not-allowed select-none items-center gap-1.5 px-1 py-2 text-sm font-medium text-slate-400"
          >
            <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path
                stroke-linecap="round"
                stroke-linejoin="round"
                d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
              />
            </svg>
            {item.label}
          </span>
        {:else}
          <a
            href={item.path}
            onclick={(e) => go(item.path, e)}
            class="relative px-1 py-2 text-sm transition after:absolute after:inset-x-0 after:bottom-0 after:h-0.5 after:rounded-full after:transition-colors {active
              ? 'font-semibold text-slate-900 after:bg-amber-500'
              : 'font-medium text-slate-600 hover:text-slate-900 after:bg-transparent hover:after:bg-slate-300'}"
          >
            {item.label}
          </a>
        {/if}
      {/each}
    </nav>

    <div class="flex items-center gap-2 justify-self-end">
      {#if !workerAuth.isAuthenticated}
        <button
          type="button"
          onclick={() => {
            mobileOpen = false;
            infoOpen = false;
            workerAuth.openLogin('/dashboard');
          }}
          class="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-800"
        >
          Login
        </button>
      {:else}
        <button
          type="button"
          onclick={handleLogout}
          class="inline-flex items-center rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
        >
          Keluar
        </button>
      {/if}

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

      <!-- Hidden System Info Popup Trigger (Rightmost) -->
      <div class="relative" bind:this={infoContainerEl}>
        <button
          type="button"
          onclick={toggleInfo}
          aria-label="Info sistem"
          aria-expanded={infoOpen}
          title="Info sistem"
          class="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 {infoOpen
            ? 'bg-slate-100 text-slate-800'
            : ''}"
        >
          <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <circle cx="12" cy="12" r="9" />
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 16v-4m0-4h.01" />
          </svg>
        </button>

        {#if infoOpen}
          <div
            role="dialog"
            aria-label="Informasi status sistem"
            class="absolute right-0 mt-2 w-72 rounded-xl border border-slate-200 bg-white p-3.5 text-xs shadow-lg"
          >
            <div class="flex items-center justify-between border-b border-slate-100 pb-2">
              <span class="font-bold text-slate-900">Info Sistem</span>
              <button
                type="button"
                onclick={refreshHealth}
                disabled={healthLoading}
                aria-label="Muat ulang info sistem"
                title="Muat ulang"
                class="inline-flex h-6 w-6 items-center justify-center rounded-md text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 disabled:opacity-50"
              >
                <svg
                  class="h-3.5 w-3.5 {healthLoading ? 'animate-spin' : ''}"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  viewBox="0 0 24 24"
                >
                  <path
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
                  />
                </svg>
              </button>
            </div>

            {#if healthLoading && !health && !healthError}
              <p class="py-3 text-slate-500">Memuat status sistem...</p>
            {:else if healthError}
              <div class="mt-2.5 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-2.5 py-2 text-red-700">
                <span class="h-2 w-2 shrink-0 rounded-full bg-red-500"></span>
                <span class="font-medium">Backend Offline</span>
              </div>
            {:else if health}
              <dl class="mt-2.5 space-y-1.5 text-[11px]">
                <div class="flex items-center justify-between gap-2">
                  <dt class="text-slate-500">Status</dt>
                  <dd class="inline-flex items-center gap-1.5 font-semibold text-slate-900">
                    <span
                      class="h-2 w-2 rounded-full {health.status === 'ok'
                        ? 'bg-emerald-500'
                        : 'bg-amber-500'}"
                    ></span>
                    <span class="uppercase">{health.status}</span>
                  </dd>
                </div>
                <div class="flex items-center justify-between gap-2">
                  <dt class="text-slate-500">Active Engine</dt>
                  <dd class="font-mono font-semibold text-slate-800">{health.active_engine}</dd>
                </div>
                <div class="flex items-center justify-between gap-2">
                  <dt class="text-slate-500">Configured Mode</dt>
                  <dd class="font-mono text-slate-700">{health.configured_mode}</dd>
                </div>
                <div class="flex items-center justify-between gap-2">
                  <dt class="text-slate-500">Model</dt>
                  <dd class="truncate font-mono text-slate-700" title={health.model_path}>
                    {health.model_exists ? 'Tersedia' : 'Tidak ada'}
                  </dd>
                </div>
                <div class="rounded-md bg-slate-50 px-2 py-1 font-mono text-[10px] text-slate-600 break-all">
                  {health.model_path}
                </div>
                {#if health.fallback_reason}
                  <div class="rounded-md border border-amber-200 bg-amber-50 px-2 py-1 text-[10px] text-amber-800">
                    Fallback: {health.fallback_reason}
                  </div>
                {/if}
                <div class="flex items-center justify-between gap-2">
                  <dt class="text-slate-500">Database</dt>
                  <dd class="font-semibold {health.database_ok ? 'text-emerald-700' : 'text-red-700'}">
                    {health.database_ok ? 'Terhubung' : 'Bermasalah'}
                  </dd>
                </div>
                <div class="flex items-center justify-between gap-2">
                  <dt class="text-slate-500">Total Laporan</dt>
                  <dd class="font-mono font-semibold text-slate-900">{health.report_count}</dd>
                </div>
              </dl>
            {/if}
          </div>
        {/if}
      </div>
    </div>
  </div>

  {#if mobileOpen}
    <div class="border-t border-slate-200 bg-white px-4 py-3 md:hidden">
      <div class="flex flex-col gap-1">
        {#each navItems as item}
          {@const locked = item.page === 'dashboard' && !workerAuth.isAuthenticated}
          {@const active =
            item.page === 'dashboard'
              ? isOfficerPage(router.current.page)
              : router.current.page === item.page}
          {#if locked}
            <span
              aria-disabled="true"
              title="Login petugas untuk mengakses dashboard"
              class="inline-flex cursor-not-allowed select-none items-center gap-1.5 border-b-2 border-transparent px-1 py-2 text-sm font-medium text-slate-400"
            >
              <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
                />
              </svg>
              {item.label}
            </span>
          {:else}
            <a
              href={item.path}
              onclick={(e) => go(item.path, e)}
              class="border-b-2 px-1 py-2 text-sm transition {active
                ? 'border-amber-500 font-semibold text-slate-900'
                : 'border-transparent font-medium text-slate-600 hover:text-slate-900'}"
            >
              {item.label}
            </a>
          {/if}
        {/each}
      </div>
    </div>
  {/if}
</header>
