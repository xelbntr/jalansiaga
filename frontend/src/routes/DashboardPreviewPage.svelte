<script lang="ts">
  import { onMount } from 'svelte';
  import { ApiError, getReportStats, listReports } from '../lib/api';
  import PriorityBadge from '../lib/components/PriorityBadge.svelte';
  import { router } from '../lib/router.svelte';
  import {
    DAMAGE_CLASS_INFO,
    STATUS_INFO,
    TRAFFIC_INFO,
    type ReportStatsOut,
    type ReportSummaryOut,
  } from '../lib/types';

  let stats = $state<ReportStatsOut | null>(null);
  let reports = $state<ReportSummaryOut[]>([]);
  let loading = $state(true);
  let errorMsg = $state<string | null>(null);

  async function loadData() {
    loading = true;
    errorMsg = null;
    try {
      const [statsRes, reportsRes] = await Promise.all([
        getReportStats(),
        listReports({ sort_by: 'priority_score', order: 'desc' }),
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

  onMount(loadData);
</script>

<section class="space-y-6">
  <div class="rounded-2xl border border-amber-200 bg-amber-50 p-5">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <span class="inline-flex rounded-full bg-amber-200 px-2.5 py-0.5 text-xs font-bold text-amber-950">
          Pratinjau Phase 2 · Data Live Backend
        </span>
        <h1 class="mt-1.5 text-xl font-bold text-slate-900">
          Preview Antrean Prioritas Petugas
        </h1>
        <p class="mt-0.5 text-sm text-slate-700">
          Menampilkan statistik dan urutan prioritas langsung dari SQLite. Fitur peta sebaran interaktif, editor kotak verifikasi HITL, penjadwalan inspeksi ulang, dan kalibrasi bobot akan dibangun penuh pada Phase 3.
        </p>
      </div>
      <button
        type="button"
        onclick={loadData}
        class="shrink-0 rounded-xl border border-amber-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-amber-100"
      >
        Muat Ulang Data
      </button>
    </div>
  </div>

  {#if errorMsg}
    <div class="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      {errorMsg}
    </div>
  {/if}

  {#if stats}
    <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div class="text-xs font-medium text-slate-500">Laporan Aktif</div>
        <div class="mt-1 text-3xl font-bold text-slate-900">{stats.active_reports}</div>
        <div class="mt-1 text-xs text-slate-500">Dari total {stats.total_reports} laporan</div>
      </div>
      <div class="rounded-2xl border border-red-200 bg-white p-5 shadow-xs">
        <div class="text-xs font-medium text-red-600">Prioritas Kritis</div>
        <div class="mt-1 text-3xl font-bold text-red-700">{stats.critical_count}</div>
        <div class="mt-1 text-xs text-slate-500">Skor prioritas &ge; 75</div>
      </div>
      <div class="rounded-2xl border border-amber-200 bg-white p-5 shadow-xs">
        <div class="text-xs font-medium text-amber-700">Menunggu Verifikasi</div>
        <div class="mt-1 text-3xl font-bold text-amber-800">{stats.pending_verification_count}</div>
        <div class="mt-1 text-xs text-slate-500">Perlu tinjauan petugas</div>
      </div>
      <div class="rounded-2xl border border-indigo-200 bg-white p-5 shadow-xs">
        <div class="text-xs font-medium text-indigo-700">Inspeksi Jatuh Tempo</div>
        <div class="mt-1 text-3xl font-bold text-indigo-800">{stats.overdue_inspections_count}</div>
        <div class="mt-1 text-xs text-slate-500">Melewati tanggal target</div>
      </div>
    </div>
  {/if}

  <div class="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
    <div class="border-b border-slate-200 px-5 py-4">
      <h2 class="text-base font-bold text-slate-900">
        Daftar Laporan Terurut Prioritas ({reports.length})
      </h2>
    </div>

    {#if loading}
      <div class="p-6 text-sm text-slate-500">Memuat daftar laporan...</div>
    {:else if reports.length === 0}
      <div class="p-6 text-sm text-slate-500">Belum ada laporan di database.</div>
    {:else}
      <div class="overflow-x-auto">
        <table class="min-w-full divide-y divide-slate-200 text-left text-sm">
          <thead class="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th class="px-4 py-3">Kode</th>
              <th class="px-4 py-3">Lokasi Jalan</th>
              <th class="px-4 py-3">Kerusakan</th>
              <th class="px-4 py-3">Lalu Lintas</th>
              <th class="px-4 py-3">Umur</th>
              <th class="px-4 py-3">Status</th>
              <th class="px-4 py-3">Prioritas</th>
              <th class="px-4 py-3 text-right">Aksi</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            {#each reports as row}
              {@const sMeta = STATUS_INFO[row.status] ?? STATUS_INFO.pending_verification}
              <tr class="hover:bg-slate-50/80">
                <td class="whitespace-nowrap px-4 py-3 font-mono text-xs font-bold text-slate-900">
                  {row.tracking_code}
                </td>
                <td class="max-w-xs px-4 py-3 text-slate-800">
                  <div class="truncate font-medium" title={row.address}>{row.address}</div>
                </td>
                <td class="px-4 py-3">
                  <div class="flex flex-wrap gap-1">
                    {#each row.damage_classes as cls}
                      {@const dMeta = DAMAGE_CLASS_INFO[cls]}
                      <span class="rounded border px-1.5 py-0.5 text-[11px] font-semibold {dMeta.bgClass} {dMeta.textClass} {dMeta.borderClass}">
                        {cls}
                      </span>
                    {/each}
                  </div>
                </td>
                <td class="whitespace-nowrap px-4 py-3 text-xs text-slate-700">
                  {TRAFFIC_INFO[row.traffic_level]?.labelId ?? row.traffic_level}
                </td>
                <td class="whitespace-nowrap px-4 py-3 text-xs text-slate-600">
                  {row.days_elapsed} hari
                </td>
                <td class="whitespace-nowrap px-4 py-3">
                  <span class="rounded-full border px-2.5 py-0.5 text-xs font-semibold {sMeta.badgeClass}">
                    {sMeta.labelId}
                  </span>
                </td>
                <td class="whitespace-nowrap px-4 py-3">
                  <PriorityBadge tier={row.priority_tier} score={row.priority_score} size="sm" />
                </td>
                <td class="whitespace-nowrap px-4 py-3 text-right">
                  <button
                    type="button"
                    onclick={() => router.navigate(`/lacak/${row.tracking_code}`)}
                    class="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    Detail
                  </button>
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>
</section>
