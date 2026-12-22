<script lang="ts">
  import { onMount } from 'svelte';
  import { ApiError, trackReport, uploadUrl } from '../lib/api';
  import BBoxCanvas from '../lib/components/BBoxCanvas.svelte';
  import PriorityBadge from '../lib/components/PriorityBadge.svelte';
  import { router } from '../lib/router.svelte';
  import { trackPageState } from '../lib/stores/pageState.svelte';
  import {
    CONDITION_INFO,
    DAMAGE_CLASS_INFO,
    SEVERITY_INFO,
    STATUS_INFO,
    TRAFFIC_INFO,
    formatDateTimeId,
    type ConditionStatus,
  } from '../lib/types';

  interface Props {
    initialCode?: string | null;
  }

  let { initialCode = null }: Props = $props();

  const lifecycleSteps = [
    { key: 'pending_verification', label: 'Menunggu Verifikasi' },
    { key: 'verified', label: 'Terverifikasi' },
    { key: 'scheduled', label: 'Dijadwalkan' },
    { key: 'in_progress', label: 'Dalam Perbaikan' },
    { key: 'resolved', label: 'Selesai' },
  ];

  async function lookupCode(rawCode: string, syncUrl = true) {
    const cleaned = rawCode.trim().toUpperCase();
    if (!cleaned) {
      trackPageState.errorMsg = 'Masukkan kode pelacakan laporan terlebih dahulu.';
      trackPageState.report = null;
      return;
    }

    trackPageState.codeInput = cleaned;
    trackPageState.lastRouteCode = cleaned;
    if (syncUrl) {
      router.navigate(`/lacak/${encodeURIComponent(cleaned)}`);
    }

    trackPageState.loading = true;
    trackPageState.errorMsg = null;
    trackPageState.dirty = false;
    try {
      trackPageState.report = await trackReport(cleaned);
      trackPageState.dirty = false;
    } catch (err) {
      trackPageState.report = null;
      trackPageState.errorMsg =
        err instanceof ApiError
          ? err.detail
          : 'Gagal mengambil data pelacakan dari server.';
    } finally {
      trackPageState.loading = false;
    }
  }

  $effect(() => {
    const routeCode = initialCode?.trim().toUpperCase() || null;
    if (routeCode && routeCode !== trackPageState.lastRouteCode) {
      trackPageState.lastRouteCode = routeCode;
      lookupCode(routeCode, false);
    }
  });

  onMount(() => {
    if (trackPageState.dirty && trackPageState.report) {
      void lookupCode(trackPageState.report.tracking_code, false);
    }
  });

  function formatDateTime(iso: string | null): string {
    return formatDateTimeId(iso);
  }

  function formatDateOnly(iso: string | null): string {
    if (!iso) return '-';
    return new Date(`${iso}T00:00:00`).toLocaleDateString('id-ID', {
      dateStyle: 'long',
    });
  }
</script>

<section class="space-y-6">
  <div class="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
    <h1 class="text-2xl font-bold tracking-tight text-slate-900">
      Lacak Status Laporan Jalan
    </h1>

    <form
      onsubmit={(e) => {
        e.preventDefault();
        lookupCode(trackPageState.codeInput);
      }}
      class="mt-4 flex flex-col gap-2.5 sm:flex-row"
    >
      <input
        type="text"
        bind:value={trackPageState.codeInput}
        placeholder="Masukkan Kode Pelacakan (mis. JS-2026-0001)"
        class="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 font-mono text-sm uppercase text-slate-900 focus:border-amber-500 focus:outline-none"
      />
      <button
        type="submit"
        disabled={trackPageState.loading}
        class="rounded-xl bg-slate-900 px-6 py-2.5 text-sm font-bold text-white transition hover:bg-slate-800 disabled:opacity-60"
      >
        {trackPageState.loading ? 'Mencari...' : 'Lacak Laporan'}
      </button>
    </form>
  </div>

  {#if trackPageState.errorMsg}
    <div class="rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-800">
      <div class="font-bold">Laporan Tidak Ditemukan</div>
      <div class="mt-1">{trackPageState.errorMsg}</div>
    </div>
  {/if}

  {#if trackPageState.report}
    {@const report = trackPageState.report}
    {@const statusMeta = STATUS_INFO[report.status] ?? STATUS_INFO.pending_verification}
    <div class="space-y-6">
      <!-- Status Stepper Card -->
      <div class="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-mono text-lg font-bold text-slate-900">{report.tracking_code}</span>
              <span class="rounded-full border px-3 py-0.5 text-xs font-semibold {statusMeta.badgeClass}">
                {statusMeta.labelId}
              </span>
            </div>
            <p class="mt-1 text-sm font-medium text-slate-700">{report.address}</p>
            <p class="mt-0.5 text-xs text-slate-500">
              Dilaporkan pada {formatDateTime(report.created_at)}
              {#if report.reporter_name}
                · oleh {report.reporter_name}
              {/if}
            </p>
            <p class="mt-0.5 text-xs text-slate-500">
              Terakhir diperbarui:
              <span class="font-medium text-slate-700">
                {report.updated_at ? formatDateTime(report.updated_at) : 'Belum ada pembaruan'}
              </span>
            </p>
          </div>
          <PriorityBadge tier={report.priority_tier} score={report.priority_score} />
        </div>

        {#if report.status === 'rejected'}
          <div class="mt-5 rounded-xl border border-slate-300 bg-slate-100 p-4 text-sm text-slate-700">
            Laporan ini berstatus <strong>Ditolak</strong> oleh petugas verifikasi.
          </div>
        {:else}
          <div class="mt-6 grid gap-3 sm:grid-cols-5">
            {#each lifecycleSteps as step, idx}
              {@const completed = idx <= statusMeta.stepIndex}
              {@const current = idx === statusMeta.stepIndex}
              <div class="flex items-center gap-2.5 rounded-xl border p-3 {current
                ? 'border-amber-500 bg-amber-50'
                : completed
                  ? 'border-emerald-200 bg-emerald-50/70'
                  : 'border-slate-200 bg-slate-50'}">
                <div class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold {current
                  ? 'bg-amber-500 text-slate-950'
                  : completed
                    ? 'bg-emerald-600 text-white'
                    : 'bg-slate-300 text-slate-700'}">
                  {idx + 1}
                </div>
                <span class="text-xs font-semibold text-slate-800">{step.label}</span>
              </div>
            {/each}
          </div>
        {/if}

        {#if report.next_inspection_date}
          <div class="mt-4 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm text-indigo-900">
            <strong>Jadwal Inspeksi Ulang Terdekat:</strong> {formatDateOnly(report.next_inspection_date)}
          </div>
        {/if}
      </div>

      <!-- Photo + Details Grid -->
      <div class="grid gap-6 lg:grid-cols-12">
        <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-7">
          <h2 class="mb-3 text-base font-bold text-slate-900">
            Foto Jalan &amp; Kerusakan Tervalidasi
          </h2>
          <BBoxCanvas
            imageSrc={uploadUrl(report.image_path)}
            detections={report.detections}
          />
        </div>

        <div class="space-y-5 lg:col-span-5">
          <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
            <h2 class="text-base font-bold text-slate-900">Ringkasan Penilaian</h2>
            <dl class="grid grid-cols-2 gap-3 text-sm">
              <div>
                <dt class="text-xs text-slate-500">Keparahan AI</dt>
                <dd class="mt-1">
                  <span class="inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold {SEVERITY_INFO[report.ai_severity].badgeClass}">
                    {SEVERITY_INFO[report.ai_severity].labelId}
                  </span>
                </dd>
              </div>
              <div>
                <dt class="text-xs text-slate-500">Keparahan Petugas</dt>
                <dd class="mt-1">
                  {#if report.verified_severity}
                    <span class="inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold {SEVERITY_INFO[report.verified_severity].badgeClass}">
                      {SEVERITY_INFO[report.verified_severity].labelId}
                    </span>
                  {:else}
                    <span class="text-xs text-slate-500">Belum diverifikasi</span>
                  {/if}
                </dd>
              </div>
              <div>
                <dt class="text-xs text-slate-500">Kepadatan Lalu Lintas</dt>
                <dd class="mt-0.5 font-semibold text-slate-800">
                  {TRAFFIC_INFO[report.traffic_level]?.labelId ?? report.traffic_level}
                </dd>
              </div>
              <div>
                <dt class="text-xs text-slate-500">Koordinat GPS</dt>
                <dd class="mt-0.5 font-mono text-xs text-slate-700">
                  {report.latitude.toFixed(5)}, {report.longitude.toFixed(5)}
                </dd>
              </div>
              <div class="col-span-2">
                <dt class="text-xs text-slate-500">Terakhir Diperbarui</dt>
                <dd class="mt-0.5 text-xs font-medium text-slate-800">
                  {report.updated_at ? formatDateTime(report.updated_at) : 'Belum ada pembaruan'}
                </dd>
              </div>
            </dl>

            {#if report.officer_notes}
              <div class="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                <div class="font-semibold text-slate-900">Catatan Petugas:</div>
                <p class="mt-1">{report.officer_notes}</p>
              </div>
            {/if}

            <div class="space-y-1.5 pt-1">
              <div class="text-xs font-semibold text-slate-600">
                Daftar Kerusakan Aktif ({report.detections.length})
              </div>
              {#each report.detections as det}
                {@const meta = DAMAGE_CLASS_INFO[det.damage_class]}
                <div class="flex items-center justify-between rounded-lg border px-3 py-1.5 text-xs {meta.bgClass} {meta.borderClass}">
                  <span class="font-semibold {meta.textClass}">
                    {det.damage_class} — {meta.labelId}
                  </span>
                  <span class="font-mono text-slate-600">
                    {det.source === 'officer' ? 'Petugas' : 'AI'} · {(det.confidence * 100).toFixed(0)}%
                  </span>
                </div>
              {/each}
            </div>
          </div>

          <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
            <h2 class="text-base font-bold text-slate-900">
              Riwayat Inspeksi Ulang ({report.inspections.length})
            </h2>
            {#if report.inspections.length === 0}
              <p class="text-xs text-slate-500">Belum ada jadwal inspeksi ulang untuk laporan ini.</p>
            {:else}
              <div class="space-y-3">
                {#each report.inspections as ins}
                  <div class="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                      <span class="font-semibold text-slate-900">
                        Jadwal: {formatDateOnly(ins.scheduled_date)}
                      </span>
                      {#if ins.condition_status}
                        {@const cMeta = CONDITION_INFO[ins.condition_status as ConditionStatus]}
                        <span class="rounded-full border px-2 py-0.5 font-semibold {cMeta?.badgeClass ?? 'bg-slate-100'}">
                          {cMeta?.labelId ?? ins.condition_status}
                        </span>
                      {:else if ins.is_overdue}
                        <span class="rounded-full border border-red-200 bg-red-100 px-2 py-0.5 font-semibold text-red-800">
                          Terlambat
                        </span>
                      {:else}
                        <span class="rounded-full border border-sky-200 bg-sky-100 px-2 py-0.5 font-semibold text-sky-800">
                          Terjadwal
                        </span>
                      {/if}
                    </div>
                    {#if ins.inspector_name}
                      <div class="mt-1 text-slate-600">Petugas: {ins.inspector_name}</div>
                    {/if}
                    {#if ins.notes}
                      <div class="mt-1 text-slate-700">{ins.notes}</div>
                    {/if}
                    {#if ins.followup_image_path}
                      <img
                        src={uploadUrl(ins.followup_image_path)}
                        alt="Foto tindak lanjut inspeksi"
                        class="mt-2 h-36 w-full rounded-lg border border-slate-200 object-cover"
                      />
                    {/if}
                  </div>
                {/each}
              </div>
            {/if}
          </div>
        </div>
      </div>
    </div>
  {/if}
</section>
