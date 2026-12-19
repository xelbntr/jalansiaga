<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { ApiError, getReportStats, listReports, uploadUrl } from '../lib/api';
  import MapOverview from '../lib/components/MapOverview.svelte';
  import OfficerSubnav from '../lib/components/OfficerSubnav.svelte';
  import PriorityBadge from '../lib/components/PriorityBadge.svelte';
  import { router } from '../lib/router.svelte';
  import {
    DAMAGE_CLASS_INFO,
    SEVERITY_INFO,
    STATUS_INFO,
    TRAFFIC_INFO,
    type DamageClass,
    type PriorityTier,
    type ReportStatsOut,
    type ReportStatus,
    type ReportSummaryOut,
    type SeverityLevel,
    type TrafficLevel,
  } from '../lib/types';

  type SortOption = 'priority_desc' | 'priority_asc' | 'newest' | 'oldest';
  type ViewMode = 'split' | 'table' | 'map';

  let stats = $state<ReportStatsOut | null>(null);
  let reports = $state<ReportSummaryOut[]>([]);
  let loading = $state(true);
  let errorMsg = $state<string | null>(null);

  let search = $state('');
  let statusFilter = $state<string>('');
  let damageClassFilter = $state<'' | DamageClass>('');
  let trafficFilter = $state<'' | TrafficLevel>('');
  let tierFilter = $state<'' | PriorityTier>('');
  let sortOption = $state<SortOption>('priority_desc');
  let viewMode = $state<ViewMode>('split');
  let selectedReportId = $state<number | null>(null);

  let searchTimer: number | null = null;
  let initialized = false;

  function sortParams(opt: SortOption): {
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

  async function fetchReportsOnly() {
    loading = true;
    errorMsg = null;
    try {
      const { sort_by, order } = sortParams(sortOption);
      const data = await listReports({
        status: statusFilter || undefined,
        damage_class: damageClassFilter || undefined,
        traffic_level: trafficFilter || undefined,
        priority_tier: tierFilter || undefined,
        search: search.trim() || undefined,
        sort_by,
        order,
      });
      reports = data;
      if (selectedReportId !== null && !data.some((r) => r.id === selectedReportId)) {
        selectedReportId = null;
      }
    } catch (err) {
      errorMsg =
        err instanceof ApiError
          ? err.detail
          : 'Gagal memuat daftar laporan dari backend.';
    } finally {
      loading = false;
    }
  }

  async function loadAll() {
    loading = true;
    errorMsg = null;
    try {
      const { sort_by, order } = sortParams(sortOption);
      const [statsRes, reportsRes] = await Promise.all([
        getReportStats(),
        listReports({
          status: statusFilter || undefined,
          damage_class: damageClassFilter || undefined,
          traffic_level: trafficFilter || undefined,
          priority_tier: tierFilter || undefined,
          search: search.trim() || undefined,
          sort_by,
          order,
        }),
      ]);
      stats = statsRes;
      reports = reportsRes;
    } catch (err) {
      errorMsg =
        err instanceof ApiError
          ? err.detail
          : 'Gagal memuat data dashboard dari backend.';
    } finally {
      loading = false;
    }
  }

  onMount(async () => {
    await loadAll();
    initialized = true;
  });

  onDestroy(() => {
    if (searchTimer !== null) {
      window.clearTimeout(searchTimer);
    }
  });

  function handleDropdownFilterChange() {
    if (!initialized) return;
    fetchReportsOnly();
  }

  function handleSearchInput() {
    if (!initialized) return;
    if (searchTimer !== null) {
      window.clearTimeout(searchTimer);
    }
    searchTimer = window.setTimeout(() => {
      fetchReportsOnly();
    }, 250);
  }

  function resetFilters() {
    search = '';
    statusFilter = '';
    damageClassFilter = '';
    trafficFilter = '';
    tierFilter = '';
    sortOption = 'priority_desc';
    fetchReportsOnly();
  }

  function applyKpiActive() {
    search = '';
    statusFilter = 'active';
    damageClassFilter = '';
    trafficFilter = '';
    tierFilter = '';
    sortOption = 'priority_desc';
    fetchReportsOnly();
  }

  function applyKpiCritical() {
    search = '';
    statusFilter = 'active';
    damageClassFilter = '';
    trafficFilter = '';
    tierFilter = 'kritis';
    sortOption = 'priority_desc';
    fetchReportsOnly();
  }

  function applyKpiPending() {
    search = '';
    statusFilter = 'pending_verification';
    damageClassFilter = '';
    trafficFilter = '';
    tierFilter = '';
    sortOption = 'priority_desc';
    fetchReportsOnly();
  }

  const hasActiveFilter = $derived(
    Boolean(
      search.trim() ||
        statusFilter ||
        damageClassFilter ||
        trafficFilter ||
        tierFilter ||
        sortOption !== 'priority_desc',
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
  <OfficerSubnav />

  <!-- Header & Quick Refresh -->
  <div class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
    <div>
      <h1 class="text-2xl font-bold tracking-tight text-slate-900">
        Dashboard Prioritas Petugas
      </h1>
      <p class="mt-1 text-sm text-slate-600">
        Pantau antrean kerusakan jalan terurut skor prioritas, sebaran koordinat di peta, dan lakukan verifikasi Human-in-the-Loop.
      </p>
    </div>
    <button
      type="button"
      onclick={loadAll}
      disabled={loading}
      class="inline-flex shrink-0 items-center justify-center rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 shadow-xs transition hover:bg-slate-50 disabled:opacity-60"
    >
      {loading ? 'Memuat...' : 'Muat Ulang Data'}
    </button>
  </div>

  {#if errorMsg}
    <div class="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      {errorMsg}
    </div>
  {/if}

  <!-- KPI Summary Cards -->
  {#if stats}
    <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <button
        type="button"
        onclick={applyKpiActive}
        class="rounded-2xl border p-5 text-left shadow-xs transition hover:border-slate-400 {statusFilter === 'active' && !tierFilter
          ? 'border-slate-900 bg-slate-900 text-white'
          : 'border-slate-200 bg-white text-slate-900'}"
      >
        <div class="text-xs font-medium {statusFilter === 'active' && !tierFilter ? 'text-slate-300' : 'text-slate-500'}">
          Laporan Aktif
        </div>
        <div class="mt-1 text-3xl font-bold">{stats.active_reports}</div>
        <div class="mt-1 text-xs {statusFilter === 'active' && !tierFilter ? 'text-slate-300' : 'text-slate-500'}">
          Dari total {stats.total_reports} laporan · Klik filter
        </div>
      </button>

      <button
        type="button"
        onclick={applyKpiCritical}
        class="rounded-2xl border p-5 text-left shadow-xs transition hover:border-red-400 {tierFilter === 'kritis'
          ? 'border-red-600 bg-red-50 ring-2 ring-red-200'
          : 'border-red-200 bg-white'}"
      >
        <div class="text-xs font-medium text-red-600">Prioritas Kritis</div>
        <div class="mt-1 text-3xl font-bold text-red-700">{stats.critical_count}</div>
        <div class="mt-1 text-xs text-slate-500">Skor prioritas &ge; 75 · Klik filter</div>
      </button>

      <button
        type="button"
        onclick={applyKpiPending}
        class="rounded-2xl border p-5 text-left shadow-xs transition hover:border-amber-400 {statusFilter === 'pending_verification'
          ? 'border-amber-500 bg-amber-50 ring-2 ring-amber-200'
          : 'border-amber-200 bg-white'}"
      >
        <div class="text-xs font-medium text-amber-700">Menunggu Verifikasi</div>
        <div class="mt-1 text-3xl font-bold text-amber-800">{stats.pending_verification_count}</div>
        <div class="mt-1 text-xs text-slate-500">Perlu tinjauan petugas · Klik filter</div>
      </button>

      <button
        type="button"
        onclick={() => router.navigate('/dashboard/inspeksi?filter=overdue')}
        class="rounded-2xl border border-indigo-200 bg-white p-5 text-left shadow-xs transition hover:border-indigo-400 hover:bg-indigo-50/40"
      >
        <div class="text-xs font-medium text-indigo-700">Inspeksi Jatuh Tempo</div>
        <div class="mt-1 text-3xl font-bold text-indigo-800">{stats.overdue_inspections_count}</div>
        <div class="mt-1 text-xs text-indigo-600">Buka jadwal inspeksi &rarr;</div>
      </button>
    </div>
  {/if}

  <!-- Filter Bar & View Mode Switcher -->
  <div class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs space-y-3">
    <div class="grid gap-3 md:grid-cols-2 lg:grid-cols-6">
      <div class="lg:col-span-2">
        <label class="block">
          <span class="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Cari Kode / Alamat
          </span>
          <input
            type="text"
            bind:value={search}
            oninput={handleSearchInput}
            placeholder="Mis. JS-2026 atau Sudirman..."
            class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
          />
        </label>
      </div>

      <label class="block">
        <span class="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500">
          Status
        </span>
        <select
          bind:value={statusFilter}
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
          bind:value={damageClassFilter}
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
          bind:value={trafficFilter}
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
          bind:value={tierFilter}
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

    <div class="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
      <div class="flex flex-wrap items-center gap-2.5">
        <label class="inline-flex items-center gap-2 text-xs font-medium text-slate-600">
          <span>Urutkan:</span>
          <select
            bind:value={sortOption}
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
          Menampilkan <strong class="text-slate-800">{reports.length}</strong> laporan
        </span>
      </div>

      <div class="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-1 text-xs font-semibold">
        <button
          type="button"
          onclick={() => (viewMode = 'split')}
          class="rounded-lg px-3 py-1.5 transition {viewMode === 'split'
            ? 'bg-white text-slate-900 shadow-xs'
            : 'text-slate-600 hover:text-slate-900'}"
        >
          Tabel + Peta
        </button>
        <button
          type="button"
          onclick={() => (viewMode = 'table')}
          class="rounded-lg px-3 py-1.5 transition {viewMode === 'table'
            ? 'bg-white text-slate-900 shadow-xs'
            : 'text-slate-600 hover:text-slate-900'}"
        >
          Tabel
        </button>
        <button
          type="button"
          onclick={() => (viewMode = 'map')}
          class="rounded-lg px-3 py-1.5 transition {viewMode === 'map'
            ? 'bg-white text-slate-900 shadow-xs'
            : 'text-slate-600 hover:text-slate-900'}"
        >
          Peta
        </button>
      </div>
    </div>
  </div>

  <!-- Main Queue + Map Content -->
  <div class={viewMode === 'split' ? 'grid gap-6 lg:grid-cols-12' : 'space-y-6'}>
    {#if viewMode === 'split' || viewMode === 'table'}
      <div
        class="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs {viewMode === 'split'
          ? 'lg:col-span-7'
          : ''}"
      >
        <div class="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <h2 class="text-base font-bold text-slate-900">
            Antrean Prioritas Pemeliharaan ({reports.length})
          </h2>
          {#if viewMode === 'split'}
            <span class="text-[11px] text-slate-500">Klik baris untuk sorot pin peta</span>
          {/if}
        </div>

        {#if loading}
          <div class="p-6 text-sm text-slate-500">Memuat daftar laporan...</div>
        {:else if reports.length === 0}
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
                {#each reports as row}
                  {@const sMeta = STATUS_INFO[row.status as ReportStatus] ?? STATUS_INFO.pending_verification}
                  {@const sev = effectiveSeverity(row)}
                  {@const isSelected = selectedReportId === row.id}
                  <tr
                    onclick={() => (selectedReportId = row.id)}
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
                      {row.days_elapsed} hari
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
                      <button
                        type="button"
                        onclick={(e) => {
                          e.stopPropagation();
                          router.navigate(`/dashboard/laporan/${row.id}`);
                        }}
                        class="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-800"
                      >
                        Verifikasi
                      </button>
                    </td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {/if}
      </div>
    {/if}

    {#if viewMode === 'split' || viewMode === 'map'}
      <div
        class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs {viewMode === 'split'
          ? 'lg:col-span-5'
          : ''}"
      >
        <div class="mb-3 flex items-center justify-between gap-2">
          <h2 class="text-base font-bold text-slate-900">
            Peta Sebaran Kerusakan
          </h2>
          <span class="text-xs text-slate-500">Klik pin untuk verifikasi</span>
        </div>

        <MapOverview
          {reports}
          {selectedReportId}
          onSelectReport={(id) => (selectedReportId = id)}
          onOpenReport={(id) => router.navigate(`/dashboard/laporan/${id}`)}
          heightClass={viewMode === 'map' ? 'h-[580px]' : 'h-[520px]'}
        />
      </div>
    {/if}
  </div>
</section>
