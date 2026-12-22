<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { ApiError, listReports, uploadUrl } from '../lib/api';
  import MapOverview from '../lib/components/MapOverview.svelte';
  import PriorityBadge from '../lib/components/PriorityBadge.svelte';
  import { router } from '../lib/router.svelte';
  import {
    dashboardPageState,
    type DashboardSortOption,
  } from '../lib/stores/pageState.svelte';
  import {
    DAMAGE_CLASS_INFO,
    SEVERITY_INFO,
    STATUS_INFO,
    TRAFFIC_INFO,
    formatDateTimeId,
    type DamageClass,
    type ReportStatus,
    type ReportSummaryOut,
    type SeverityLevel,
  } from '../lib/types';

  let searchTimer: number | null = null;
  let initialized = false;

  function sortParams(opt: DashboardSortOption): {
    sort_by: 'priority_score' | 'created_at';
    order: 'asc' | 'desc';
  } {
    switch (opt) {
      case 'priority_asc':
        return { sort_by: 'priority_score', order: 'asc' };
      case 'newest':
        return { sort_by: 'created_at', order: 'desc' };
      case 'oldest':
        return { sort_by: 'created_at', order: 'asc' };
      default:
        return { sort_by: 'priority_score', order: 'desc' };
    }
  }

  async function fetchReports() {
    dashboardPageState.loading = true;
    dashboardPageState.errorMsg = null;
    try {
      const { sort_by, order } = sortParams(dashboardPageState.sortOption);
      const data = await listReports({
        status: dashboardPageState.statusFilter || undefined,
        damage_class: dashboardPageState.damageClassFilter || undefined,
        traffic_level: dashboardPageState.trafficFilter || undefined,
        priority_tier: dashboardPageState.tierFilter || undefined,
        search: dashboardPageState.search.trim() || undefined,
        sort_by,
        order,
      });
      dashboardPageState.reports = data;
      dashboardPageState.hasLoaded = true;
      dashboardPageState.dirty = false;
      if (
        dashboardPageState.selectedReportId !== null &&
        !data.some((r) => r.id === dashboardPageState.selectedReportId)
      ) {
        dashboardPageState.selectedReportId = null;
      }
    } catch (err) {
      dashboardPageState.errorMsg =
        err instanceof ApiError
          ? err.detail
          : 'Gagal memuat daftar laporan dari backend.';
    } finally {
      dashboardPageState.loading = false;
    }
  }

  onMount(async () => {
    if (!dashboardPageState.hasLoaded || dashboardPageState.dirty) {
      await fetchReports();
    }
    initialized = true;
  });

  onDestroy(() => {
    if (searchTimer !== null) {
      window.clearTimeout(searchTimer);
    }
  });

  function handleDropdownFilterChange() {
    if (!initialized) return;
    fetchReports();
  }

  function handleSearchInput() {
    if (!initialized) return;
    if (searchTimer !== null) {
      window.clearTimeout(searchTimer);
    }
    searchTimer = window.setTimeout(() => {
      fetchReports();
    }, 250);
  }

  function resetFilters() {
    dashboardPageState.search = '';
    dashboardPageState.statusFilter = '';
    dashboardPageState.damageClassFilter = '';
    dashboardPageState.trafficFilter = '';
    dashboardPageState.tierFilter = '';
    dashboardPageState.sortOption = 'priority_desc';
    fetchReports();
  }

  const activeFilterCount = $derived(
    [
      dashboardPageState.statusFilter,
      dashboardPageState.damageClassFilter,
      dashboardPageState.trafficFilter,
      dashboardPageState.tierFilter,
    ].filter(Boolean).length,
  );

  const hasActiveFilter = $derived(
    Boolean(
      dashboardPageState.search.trim() ||
        activeFilterCount > 0 ||
        dashboardPageState.sortOption !== 'priority_desc',
    ),
  );

  function effectiveSeverity(row: ReportSummaryOut): {
    level: SeverityLevel;
    isVerified: boolean;
  } {
    if (row.verified_severity) {
      return { level: row.verified_severity, isVerified: true };
    }
    return { level: row.ai_severity, isVerified: false };
  }

  const statusOptions: Array<{ value: string; label: string }> = [
    { value: '', label: 'Semua Status' },
    { value: 'active', label: 'Semua Aktif (Belum Selesai)' },
    { value: 'pending_verification', label: 'Menunggu Verifikasi' },
    { value: 'verified', label: 'Terverifikasi' },
    { value: 'scheduled', label: 'Dijadwalkan' },
    { value: 'in_progress', label: 'Dalam Perbaikan' },
    { value: 'resolved', label: 'Selesai' },
    { value: 'rejected', label: 'Ditolak' },
  ];

  const damageOptions: Array<{ value: '' | DamageClass; label: string }> = [
    { value: '', label: 'Semua Kelas Kerusakan' },
    { value: 'D40', label: 'D40 — Lubang Jalan' },
    { value: 'D20', label: 'D20 — Retak Kulit Buaya' },
    { value: 'D10', label: 'D10 — Retak Melintang' },
    { value: 'D00', label: 'D00 — Retak Memanjang' },
  ];
</script>

<section class="space-y-6">
  <!-- Header & Icon Reload -->
  <div class="flex items-center justify-between gap-3">
    <h1 class="text-2xl font-bold tracking-tight text-slate-900">
      Dashboard Prioritas Petugas
    </h1>
    <button
      type="button"
      onclick={fetchReports}
      disabled={dashboardPageState.loading}
      aria-label="Muat ulang data"
      title="Muat ulang data"
      class="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-slate-300 bg-white text-slate-700 shadow-xs transition hover:bg-slate-50 hover:text-slate-900 disabled:opacity-60"
    >
      <svg
        class="h-4 w-4 {dashboardPageState.loading ? 'animate-spin' : ''}"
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

  {#if dashboardPageState.errorMsg}
    <div class="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      {dashboardPageState.errorMsg}
    </div>
  {/if}

  <!-- Full-Width Search, Compacted Filter Drawer & View Mode Switcher -->
  <div class="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
    <div class="relative w-full">
      <svg
        class="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        viewBox="0 0 24 24"
      >
        <path
          stroke-linecap="round"
          stroke-linejoin="round"
          d="M21 21l-4.35-4.35m0 0A7.5 7.5 0 1010.5 18a7.5 7.5 0 006.15-3.35z"
        />
      </svg>
      <input
        type="text"
        bind:value={dashboardPageState.search}
        oninput={handleSearchInput}
        aria-label="Cari kode laporan atau alamat"
        placeholder="Cari kode laporan atau alamat jalan (mis. JS-2026 atau Sudirman)..."
        class="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-4 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
      />
    </div>

    <div class="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
      <div class="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          onclick={() => (dashboardPageState.filtersOpen = !dashboardPageState.filtersOpen)}
          aria-expanded={dashboardPageState.filtersOpen}
          class="inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-semibold transition {dashboardPageState.filtersOpen || activeFilterCount > 0
            ? 'border-slate-900 bg-slate-900 text-white shadow-xs'
            : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'}"
        >
          <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              d="M3 4a1 1 0 011-1h16a1 1 0 011 1v2.586a1 1 0 01-.293.707l-6.414 6.414a1 1 0 00-.293.707V17l-4 4v-6.586a1 1 0 00-.293-.707L3.293 7.293A1 1 0 013 6.586V4z"
            />
          </svg>
          <span>Filter</span>
          {#if activeFilterCount > 0}
            <span class="inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-amber-400 px-1 text-[10px] font-bold text-slate-950">
              {activeFilterCount}
            </span>
          {/if}
        </button>

        <label class="inline-flex items-center gap-2 text-xs font-medium text-slate-600">
          <span>Urutkan:</span>
          <select
            bind:value={dashboardPageState.sortOption}
            onchange={handleDropdownFilterChange}
            class="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-800 focus:border-amber-500 focus:outline-none"
          >
            <option value="priority_desc">Prioritas Tertinggi</option>
            <option value="priority_asc">Prioritas Terendah</option>
            <option value="newest">Terbaru</option>
            <option value="oldest">Terlama</option>
          </select>
        </label>

        {#if hasActiveFilter}
          <button
            type="button"
            onclick={resetFilters}
            class="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            Reset Filter
          </button>
        {/if}

        <span class="text-xs text-slate-500">
          Menampilkan <strong class="text-slate-800">{dashboardPageState.reports.length}</strong> laporan
        </span>
      </div>

      <div class="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-1 text-xs font-semibold">
        <button
          type="button"
          onclick={() => (dashboardPageState.viewMode = 'table')}
          class="rounded-lg px-3 py-1.5 transition {dashboardPageState.viewMode === 'table'
            ? 'bg-white text-slate-900 shadow-xs'
            : 'text-slate-600 hover:text-slate-900'}"
        >
          Tabel
        </button>
        <button
          type="button"
          onclick={() => (dashboardPageState.viewMode = 'map')}
          class="rounded-lg px-3 py-1.5 transition {dashboardPageState.viewMode === 'map'
            ? 'bg-white text-slate-900 shadow-xs'
            : 'text-slate-600 hover:text-slate-900'}"
        >
          Peta
        </button>
      </div>
    </div>

    {#if dashboardPageState.filtersOpen}
      <div class="grid gap-3 border-t border-slate-100 pt-3 sm:grid-cols-2 lg:grid-cols-4">
        <label class="block">
          <span class="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Status
          </span>
          <select
            bind:value={dashboardPageState.statusFilter}
            onchange={handleDropdownFilterChange}
            class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
          >
            {#each statusOptions as opt}
              <option value={opt.value}>{opt.label}</option>
            {/each}
          </select>
        </label>

        <label class="block">
          <span class="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Kelas Kerusakan
          </span>
          <select
            bind:value={dashboardPageState.damageClassFilter}
            onchange={handleDropdownFilterChange}
            class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
          >
            {#each damageOptions as opt}
              <option value={opt.value}>{opt.label}</option>
            {/each}
          </select>
        </label>

        <label class="block">
          <span class="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Lalu Lintas
          </span>
          <select
            bind:value={dashboardPageState.trafficFilter}
            onchange={handleDropdownFilterChange}
            class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
          >
            <option value="">Semua Lalu Lintas</option>
            <option value="tinggi">Tinggi (Arteri)</option>
            <option value="sedang">Sedang (Kolektor)</option>
            <option value="rendah">Rendah (Lingkungan)</option>
          </select>
        </label>

        <label class="block">
          <span class="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Tier Prioritas
          </span>
          <select
            bind:value={dashboardPageState.tierFilter}
            onchange={handleDropdownFilterChange}
            class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
          >
            <option value="">Semua Tier</option>
            <option value="kritis">Kritis (&ge; 75)</option>
            <option value="tinggi">Tinggi (55–74.9)</option>
            <option value="sedang">Sedang (35–54.9)</option>
            <option value="rendah">Rendah (&lt; 35)</option>
          </select>
        </label>
      </div>
    {/if}
  </div>

  <!-- Main Queue or Map Content -->
  {#if dashboardPageState.viewMode === 'table'}
    <div class="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
      <div class="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
        <h2 class="text-base font-bold text-slate-900">
          Antrean Prioritas Pemeliharaan ({dashboardPageState.reports.length})
        </h2>
      </div>

      {#if dashboardPageState.loading}
        <div class="p-6 text-sm text-slate-500">Memuat daftar laporan...</div>
      {:else if dashboardPageState.reports.length === 0}
        <div class="p-8 text-center text-sm text-slate-500">
          Tidak ada laporan yang cocok dengan filter saat ini.
        </div>
      {:else}
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead class="bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
              <tr>
                <th class="px-4 py-3">Laporan</th>
                <th class="px-4 py-3">Lokasi Jalan</th>
                <th class="px-4 py-3">Kerusakan</th>
                <th class="px-4 py-3">Keparahan</th>
                <th class="px-4 py-3">Umur</th>
                <th class="px-4 py-3">Status</th>
                <th class="px-4 py-3">Prioritas</th>
                <th class="px-4 py-3 text-right">Aksi</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              {#each dashboardPageState.reports as row}
                {@const sMeta = STATUS_INFO[row.status as ReportStatus] ?? STATUS_INFO.pending_verification}
                {@const sev = effectiveSeverity(row)}
                {@const isSelected = dashboardPageState.selectedReportId === row.id}
                <tr
                  onclick={() => (dashboardPageState.selectedReportId = row.id)}
                  class="cursor-pointer transition {isSelected
                    ? 'bg-amber-50/80'
                    : 'hover:bg-slate-50/80'}"
                >
                  <td class="whitespace-nowrap px-4 py-3">
                    <div class="flex items-center gap-2.5">
                      <img
                        src={uploadUrl(row.image_path)}
                        alt={row.tracking_code}
                        class="h-10 w-12 shrink-0 rounded-lg border border-slate-200 object-cover bg-slate-100"
                      />
                      <div>
                        <div class="font-mono text-xs font-bold text-slate-900">
                          {row.tracking_code}
                        </div>
                        <div class="text-[11px] text-slate-500">
                          {row.reporter_name || 'Anonim'} · {TRAFFIC_INFO[row.traffic_level]?.labelId ?? row.traffic_level}
                        </div>
                      </div>
                    </div>
                  </td>

                  <td class="max-w-[200px] px-4 py-3 text-xs text-slate-800">
                    <div class="truncate font-medium" title={row.address}>{row.address}</div>
                  </td>

                  <td class="px-4 py-3">
                    <div class="flex flex-wrap items-center gap-1">
                      {#each row.damage_classes as cls}
                        {@const dMeta = DAMAGE_CLASS_INFO[cls]}
                        <span class="rounded border px-1.5 py-0.5 text-[11px] font-semibold {dMeta.bgClass} {dMeta.textClass} {dMeta.borderClass}">
                          {cls}
                        </span>
                      {/each}
                      <span class="text-[11px] text-slate-500">({row.detection_count})</span>
                    </div>
                  </td>

                  <td class="whitespace-nowrap px-4 py-3">
                    <div class="flex items-center gap-1">
                      <span class="rounded-full border px-2 py-0.5 text-[11px] font-semibold {SEVERITY_INFO[sev.level].badgeClass}">
                        {SEVERITY_INFO[sev.level].labelId}
                      </span>
                      <span class="text-[10px] font-medium text-slate-500">
                        {sev.isVerified ? 'Petugas' : 'AI'}
                      </span>
                    </div>
                  </td>

                  <td class="whitespace-nowrap px-4 py-3 text-xs text-slate-600">
                    <div>{row.days_elapsed} hari</div>
                    {#if row.updated_at}
                      <div class="mt-0.5 text-[10px] text-slate-400">
                        Diperbarui {formatDateTimeId(row.updated_at)}
                      </div>
                    {/if}
                  </td>

                  <td class="whitespace-nowrap px-4 py-3">
                    <span class="rounded-full border px-2.5 py-0.5 text-[11px] font-semibold {sMeta.badgeClass}">
                      {sMeta.labelId}
                    </span>
                  </td>

                  <td class="whitespace-nowrap px-4 py-3">
                    <PriorityBadge tier={row.priority_tier} score={row.priority_score} size="sm" />
                  </td>

                  <td class="whitespace-nowrap px-4 py-3 text-right">
                    {#if row.is_sample}
                      <button
                        type="button"
                        disabled
                        aria-label="Laporan terkunci"
                        title="Laporan terkunci"
                        onclick={(e) => e.stopPropagation()}
                        class="inline-flex h-8 w-8 cursor-not-allowed items-center justify-center rounded-lg border border-slate-200 bg-slate-100 text-slate-400"
                      >
                        <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                          <path
                            stroke-linecap="round"
                            stroke-linejoin="round"
                            d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
                          />
                        </svg>
                      </button>
                    {:else}
                      <button
                        type="button"
                        onclick={(e) => {
                          e.stopPropagation();
                          router.navigate(`/dashboard/laporan/${row.id}`);
                        }}
                        aria-label="Buka detail laporan"
                        title="Buka detail laporan"
                        class="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white transition hover:bg-slate-800"
                      >
                        <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                          <path stroke-linecap="round" stroke-linejoin="round" d="M7 17L17 7M9 7h8v8" />
                        </svg>
                      </button>
                    {/if}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    </div>
  {:else}
    <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
      <div class="mb-3 flex items-center justify-between gap-2">
        <h2 class="text-base font-bold text-slate-900">
          Peta Sebaran Kerusakan
        </h2>
        <span class="text-xs text-slate-500">Klik pin untuk verifikasi</span>
      </div>

      <MapOverview
        reports={dashboardPageState.reports}
        selectedReportId={dashboardPageState.selectedReportId}
        onSelectReport={(id) => (dashboardPageState.selectedReportId = id)}
        onOpenReport={(id) => {
          const target = dashboardPageState.reports.find((r) => r.id === id);
          if (target && !target.is_sample) {
            router.navigate(`/dashboard/laporan/${id}`);
          }
        }}
        heightClass="h-[580px]"
      />
    </div>
  {/if}
</section>
