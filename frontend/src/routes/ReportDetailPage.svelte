<script lang="ts">
  import { ApiError, deleteReport, getReportDetail, uploadUrl, verifyReport } from '../lib/api';
  import BBoxCanvas from '../lib/components/BBoxCanvas.svelte';
  import IntensityDropdown, {
    type DropdownOption,
  } from '../lib/components/IntensityDropdown.svelte';
  import PriorityBadge from '../lib/components/PriorityBadge.svelte';
  import { router } from '../lib/router.svelte';
  import {
    dashboardPageState,
    reportDetailState,
    trackPageState,
    type ReportDetailEntry,
  } from '../lib/stores/pageState.svelte';
  import {
    CONDITION_INFO,
    SEVERITY_INFO,
    STATUS_INFO,
    TRAFFIC_INFO,
    formatDateTimeId,
    type ConditionStatus,
    type ReportStatus,
    type ReportVerifyRequest,
    type SeverityLevel,
    type TrafficLevel,
  } from '../lib/types';

  interface Props {
    reportId: number;
  }

  let { reportId }: Props = $props();

  const entry = $derived(reportDetailState.getOrCreate(reportId));

  let confirmDeleteOpen = $state(false);
  let deleting = $state(false);
  let deleteError = $state<string | null>(null);

  async function loadReport(id: number, target: ReportDetailEntry) {
    if (!Number.isFinite(id) || id <= 0) {
      target.errorMsg = 'ID laporan tidak valid.';
      target.loading = false;
      return;
    }
    target.loading = true;
    target.errorMsg = null;
    target.saveError = null;
    target.saveSuccess = null;
    try {
      const data = await getReportDetail(id);
      target.report = data;
      target.syncFromReport(data);
    } catch (err) {
      target.report = null;
      target.errorMsg =
        err instanceof ApiError
          ? err.detail
          : 'Gagal memuat detail laporan dari backend.';
    } finally {
      target.loading = false;
    }
  }

  $effect(() => {
    const id = reportId;
    const target = reportDetailState.getOrCreate(id);
    if (!target.report) {
      loadReport(id, target);
    }
  });

  const activeDetections = $derived(
    entry.report ? entry.report.detections.filter((d) => d.status === 'active') : [],
  );

  function severityDotClass(level: SeverityLevel): string {
    if (level === 'berat') return 'bg-red-500';
    if (level === 'sedang') return 'bg-amber-500';
    return 'bg-emerald-500';
  }

  function severityTextClass(level: SeverityLevel): string {
    if (level === 'berat') return 'text-red-600';
    if (level === 'sedang') return 'text-amber-600';
    return 'text-emerald-600';
  }

  function trafficBadgeClass(level: TrafficLevel): string {
    if (level === 'tinggi') return 'border-red-200 bg-red-50 text-red-700';
    if (level === 'sedang') return 'border-amber-200 bg-amber-50 text-amber-700';
    return 'border-emerald-200 bg-emerald-50 text-emerald-700';
  }

  function trafficTextClass(level: TrafficLevel): string {
    if (level === 'tinggi') return 'text-red-600';
    if (level === 'sedang') return 'text-amber-600';
    return 'text-emerald-600';
  }

  function ageBadgeClass(ageFactor: number): string {
    if (ageFactor >= 0.7) return 'border-red-200 bg-red-50 text-red-700';
    if (ageFactor >= 0.35) return 'border-amber-200 bg-amber-50 text-amber-700';
    return 'border-emerald-200 bg-emerald-50 text-emerald-700';
  }

  function ageTextClass(ageFactor: number): string {
    if (ageFactor >= 0.7) return 'text-red-600';
    if (ageFactor >= 0.35) return 'text-amber-600';
    return 'text-emerald-600';
  }

  const severityOptions = $derived.by((): DropdownOption[] => {
    const aiLevel = (entry.report?.ai_severity as SeverityLevel | undefined) ?? 'rendah';
    const aiLabel = SEVERITY_INFO[aiLevel]?.labelId ?? aiLevel;
    return [
      {
        value: 'auto',
        label: `Pilihan AI: ${aiLabel}`,
        description: 'Gunakan tingkat keparahan otomatis dari deteksi AI',
        triggerClass:
          'border-indigo-200 bg-gradient-to-r from-sky-50 via-indigo-50 to-purple-50 text-indigo-900 hover:from-sky-100 hover:via-indigo-100 hover:to-purple-100',
        optionClass:
          'border-indigo-200/80 bg-gradient-to-r from-sky-50 via-indigo-50 to-purple-50 text-indigo-900 hover:from-sky-100 hover:via-indigo-100 hover:to-purple-100',
        dotClass: severityDotClass(aiLevel),
      },
      {
        value: 'rendah',
        label: SEVERITY_INFO.rendah.labelId,
        triggerClass:
          'border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100',
        optionClass:
          'border-emerald-200/80 bg-emerald-50/70 text-emerald-900 hover:bg-emerald-100',
        dotClass: 'bg-emerald-500',
      },
      {
        value: 'sedang',
        label: SEVERITY_INFO.sedang.labelId,
        triggerClass:
          'border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100',
        optionClass:
          'border-amber-200/80 bg-amber-50/70 text-amber-900 hover:bg-amber-100',
        dotClass: 'bg-amber-500',
      },
      {
        value: 'berat',
        label: SEVERITY_INFO.berat.labelId,
        triggerClass:
          'border-red-200 bg-red-50 text-red-800 hover:bg-red-100',
        optionClass:
          'border-red-200/80 bg-red-50/70 text-red-900 hover:bg-red-100',
        dotClass: 'bg-red-500',
      },
    ];
  });

  const trafficOptions: DropdownOption[] = [
    {
      value: 'rendah',
      label: TRAFFIC_INFO.rendah.labelId,
      description: TRAFFIC_INFO.rendah.description,
      triggerClass:
        'border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100',
      optionClass:
        'border-emerald-200/80 bg-emerald-50/70 text-emerald-900 hover:bg-emerald-100',
      dotClass: 'bg-emerald-500',
    },
    {
      value: 'sedang',
      label: TRAFFIC_INFO.sedang.labelId,
      description: TRAFFIC_INFO.sedang.description,
      triggerClass:
        'border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100',
      optionClass:
        'border-amber-200/80 bg-amber-50/70 text-amber-900 hover:bg-amber-100',
      dotClass: 'bg-amber-500',
    },
    {
      value: 'tinggi',
      label: TRAFFIC_INFO.tinggi.labelId,
      description: TRAFFIC_INFO.tinggi.description,
      triggerClass:
        'border-red-200 bg-red-50 text-red-800 hover:bg-red-100',
      optionClass:
        'border-red-200/80 bg-red-50/70 text-red-900 hover:bg-red-100',
      dotClass: 'bg-red-500',
    },
  ];

  async function handleVerifySubmit(event: SubmitEvent) {
    event.preventDefault();
    const target = entry;
    if (!target.report) return;

    target.saving = true;
    target.saveError = null;
    target.saveSuccess = null;

    const payload: ReportVerifyRequest = {
      traffic_level: target.trafficLevel,
      status: target.status,
      officer_notes: target.officerNotes,
    };

    if (target.severitySelection === 'auto') {
      payload.clear_verified_severity = true;
    } else {
      payload.verified_severity = target.severitySelection;
    }

    if (target.nextInspectionDate.trim()) {
      payload.next_inspection_date = target.nextInspectionDate.trim();
    }

    try {
      const updated = await verifyReport(target.report.id, payload);
      target.report = updated;
      target.syncFromReport(updated);
      dashboardPageState.markDirty();
      if (trackPageState.report?.tracking_code === updated.tracking_code) {
        trackPageState.markDirty();
      }
      target.saveSuccess = `Catatan tersimpan. Skor prioritas terbaru: ${updated.priority_score.toFixed(1)} (${updated.priority_tier.toUpperCase()}).`;
    } catch (err) {
      target.saveError =
        err instanceof ApiError
          ? err.detail
          : 'Gagal menyimpan hasil verifikasi ke server.';
    } finally {
      target.saving = false;
    }
  }

  function formatDateTime(iso: string | null): string {
    return formatDateTimeId(iso);
  }

  async function handleConfirmDelete() {
    const target = entry.report;
    if (!target || deleting) return;
    deleting = true;
    deleteError = null;
    try {
      await deleteReport(target.id);
      reportDetailState.remove(target.id);
      dashboardPageState.reports = dashboardPageState.reports.filter((r) => r.id !== target.id);
      if (dashboardPageState.selectedReportId === target.id) {
        dashboardPageState.selectedReportId = null;
      }
      dashboardPageState.markDirty();
      if (trackPageState.report?.tracking_code === target.tracking_code) {
        trackPageState.report = null;
      }
      confirmDeleteOpen = false;
      router.navigate('/dashboard');
    } catch (err) {
      deleteError =
        err instanceof ApiError ? err.detail : 'Gagal menghapus laporan.';
    } finally {
      deleting = false;
    }
  }

  function formatDateOnly(iso: string | null): string {
    if (!iso) return '-';
    return new Date(`${iso}T00:00:00`).toLocaleDateString('id-ID', {
      dateStyle: 'long',
    });
  }

  const statusKeys: ReportStatus[] = [
    'pending_verification',
    'verified',
    'scheduled',
    'in_progress',
    'resolved',
    'rejected',
  ];
</script>

<section class="space-y-4">
  <button
    type="button"
    onclick={() => router.navigate('/dashboard')}
    aria-label="Kembali ke antrean"
    title="Kembali ke antrean"
    class="inline-flex h-9 w-9 items-center justify-center rounded-full text-slate-600 transition hover:bg-slate-200/70 hover:text-slate-900"
  >
    <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" d="M15 19l-7-7 7-7" />
    </svg>
  </button>

  {#if entry.loading}
    <div class="rounded-2xl border border-slate-200 bg-white p-8 text-sm text-slate-500">
      Memuat detail laporan...
    </div>
  {:else if entry.errorMsg}
    <div class="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
      <div class="font-bold">Gagal Memuat Laporan</div>
      <div class="mt-1">{entry.errorMsg}</div>
    </div>
  {:else if entry.report}
    {@const report = entry.report}
    {@const statusMeta = STATUS_INFO[report.status as ReportStatus] ?? STATUS_INFO.pending_verification}
    {@const effectiveSeverity = report.priority_breakdown.effective_severity}
    {@const reportTraffic = (report.traffic_level as TrafficLevel) ?? 'sedang'}
    {@const ageFactor = report.priority_breakdown.age_factor}

    <!-- Top Summary Header -->
    <div class="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs sm:flex-row sm:items-center sm:justify-between">
      <div>
        <div class="flex flex-wrap items-center gap-2.5">
          <h1 class="font-mono text-2xl font-bold text-slate-900">{report.tracking_code}</h1>
          <span class="rounded-full border px-3 py-0.5 text-xs font-semibold {statusMeta.badgeClass}">
            {statusMeta.labelId}
          </span>
        </div>
        <p class="mt-1 text-sm font-medium text-slate-700">{report.address}</p>
        <p class="mt-0.5 text-xs text-slate-500">
          Dilaporkan {formatDateTime(report.created_at)}
          {#if report.reporter_name}
            · oleh {report.reporter_name}
          {/if}
          {#if report.updated_at}
            · Diperbarui {formatDateTime(report.updated_at)}
          {/if}
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <PriorityBadge tier={report.priority_tier} score={report.priority_score} />
        <button
          type="button"
          onclick={() => {
            deleteError = null;
            confirmDeleteOpen = true;
          }}
          aria-label="Hapus laporan"
          title="Hapus laporan"
          class="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-500 transition hover:border-red-200 hover:bg-red-50 hover:text-red-600"
        >
          <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"
            />
          </svg>
        </button>
      </div>
    </div>

    <div class="grid gap-6 lg:grid-cols-12">
      <!-- Left Column: Read-Only Photo Viewer & Metadata -->
      <div class="space-y-6 lg:col-span-7">
        <div class="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 class="text-base font-bold text-slate-900">
            Foto Jalan &amp; Deteksi Kerusakan
          </h2>

          <BBoxCanvas
            imageSrc={uploadUrl(report.image_path)}
            detections={activeDetections}
          />
        </div>

        <!-- Metadata Card -->
        <div class="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 class="text-base font-bold text-slate-900">Informasi Lokasi &amp; Waktu</h2>
          <dl class="grid gap-3 text-xs sm:grid-cols-2">
            <div>
              <dt class="text-slate-500">Koordinat GPS</dt>
              <dd class="mt-0.5 font-mono font-semibold text-slate-800">
                {report.latitude.toFixed(6)}, {report.longitude.toFixed(6)}
              </dd>
            </div>
            <div>
              <dt class="text-slate-500">Dimensi Foto</dt>
              <dd class="mt-0.5 font-mono font-semibold text-slate-800">
                {report.image_width} &times; {report.image_height} px
              </dd>
            </div>
            <div>
              <dt class="text-slate-500">Waktu Verifikasi</dt>
              <dd class="mt-0.5 font-medium text-slate-800">{formatDateTime(report.verified_at)}</dd>
            </div>
            <div>
              <dt class="text-slate-500">Waktu Selesai</dt>
              <dd class="mt-0.5 font-medium text-slate-800">{formatDateTime(report.resolved_at)}</dd>
            </div>
            <div>
              <dt class="text-slate-500">Terakhir Diperbarui</dt>
              <dd class="mt-0.5 font-medium text-slate-800">{formatDateTime(report.updated_at)}</dd>
            </div>
          </dl>
        </div>
      </div>

      <!-- Right Column: Priority Breakdown, Verification Form, Inspections -->
      <div class="space-y-6 lg:col-span-5">
        <!-- Priority Score Breakdown -->
        <div class="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-base font-bold text-slate-900">Rincian Skor Prioritas</h2>
            <PriorityBadge
              tier={report.priority_breakdown.tier}
              score={report.priority_breakdown.score}
            />
          </div>

          <div class="divide-y divide-slate-100 text-xs">
            <div class="flex items-center justify-between gap-3 py-2.5 first:pt-0">
              <span class="font-semibold text-slate-700">Faktor Keparahan</span>
              <div class="flex flex-wrap items-center justify-end gap-1.5">
                {#if report.verified_severity}
                  <span class="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                    Petugas
                  </span>
                {:else}
                  <span class="inline-flex items-center rounded-full border border-indigo-200 bg-gradient-to-r from-sky-50 via-indigo-50 to-purple-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-800">
                    AI
                  </span>
                {/if}
                <span class="inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-semibold {SEVERITY_INFO[effectiveSeverity].badgeClass}">
                  {SEVERITY_INFO[effectiveSeverity].labelId}
                </span>
                <span class="min-w-[3.25rem] text-right font-mono text-sm font-bold tabular-nums {severityTextClass(effectiveSeverity)}">
                  {(report.priority_breakdown.severity_factor * 100).toFixed(0)}%
                </span>
              </div>
            </div>

            <div class="flex items-center justify-between gap-3 py-2.5">
              <span class="font-semibold text-slate-700">Faktor Lalu Lintas</span>
              <div class="flex flex-wrap items-center justify-end gap-1.5">
                <span class="inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-semibold {trafficBadgeClass(reportTraffic)}">
                  {TRAFFIC_INFO[reportTraffic]?.labelId ?? report.traffic_level}
                </span>
                <span class="min-w-[3.25rem] text-right font-mono text-sm font-bold tabular-nums {trafficTextClass(reportTraffic)}">
                  {(report.priority_breakdown.traffic_factor * 100).toFixed(0)}%
                </span>
              </div>
            </div>

            <div class="flex items-center justify-between gap-3 py-2.5 last:pb-0">
              <span class="font-semibold text-slate-700">Faktor Umur Laporan</span>
              <div class="flex flex-wrap items-center justify-end gap-1.5">
                <span class="inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-semibold {ageBadgeClass(ageFactor)}">
                  {report.priority_breakdown.days_elapsed} hari
                </span>
                <span class="min-w-[3.25rem] text-right font-mono text-sm font-bold tabular-nums {ageTextClass(ageFactor)}">
                  {(ageFactor * 100).toFixed(0)}%
                </span>
              </div>
            </div>
          </div>
        </div>

        <!-- Officer HITL Verification Form -->
        <form
          onsubmit={handleVerifySubmit}
          class="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
        >
          <h2 class="text-base font-bold text-slate-900">Keputusan &amp; Verifikasi Petugas</h2>

          {#if entry.saveError}
            <div class="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700">
              {entry.saveError}
            </div>
          {/if}

          {#if entry.saveSuccess}
            <div class="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-800">
              {entry.saveSuccess}
            </div>
          {/if}

          <IntensityDropdown
            label="Keparahan Terverifikasi"
            value={entry.severitySelection}
            options={severityOptions}
            onChange={(next) => (entry.severitySelection = next as 'auto' | SeverityLevel)}
          />

          <IntensityDropdown
            label="Kepadatan Lalu Lintas"
            value={entry.trafficLevel}
            options={trafficOptions}
            onChange={(next) => (entry.trafficLevel = next as TrafficLevel)}
          />

          <label class="block">
            <span class="mb-1.5 block text-xs font-semibold text-slate-700">Status Laporan</span>
            <select
              bind:value={entry.status}
              class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-amber-500 focus:outline-none"
            >
              {#each statusKeys as key}
                <option value={key}>{STATUS_INFO[key].labelId}</option>
              {/each}
            </select>
          </label>

          <label class="block">
            <span class="mb-1.5 block text-xs font-semibold text-slate-700">
              Jadwal Inspeksi Ulang Berikutnya (Opsional)
            </span>
            <input
              type="date"
              bind:value={entry.nextInspectionDate}
              class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
            />
          </label>

          <label class="block">
            <span class="mb-1.5 block text-xs font-semibold text-slate-700">
              Catatan
            </span>
            <textarea
              rows="3"
              bind:value={entry.officerNotes}
              placeholder="Mis. Perlu penambalan aspal hotmix segera sebelum jam sibuk..."
              class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
            ></textarea>
          </label>

          <button
            type="submit"
            disabled={entry.saving}
            class="w-full rounded-xl bg-amber-500 px-4 py-2.5 text-sm font-bold text-slate-950 shadow-xs transition hover:bg-amber-400 disabled:opacity-60"
          >
            {entry.saving ? 'Mencatat...' : 'Catat'}
          </button>
        </form>

        <!-- Re-inspection History Card -->
        <div class="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-base font-bold text-slate-900">
              Riwayat Inspeksi Ulang ({report.inspections.length})
            </h2>
          </div>

          {#if report.inspections.length === 0}
            <p class="text-xs text-slate-500">
              Belum ada jadwal inspeksi ulang. Isi tanggal inspeksi di form atas untuk menjadwalkan.
            </p>
          {:else}
            <div class="space-y-3">
              {#each report.inspections as ins}
                <div class="space-y-1.5 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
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
                    <div class="text-slate-600">Petugas: {ins.inspector_name}</div>
                  {/if}
                  {#if ins.notes}
                    <div class="text-slate-700">{ins.notes}</div>
                  {/if}
                  {#if ins.followup_image_path}
                    <div class="grid grid-cols-2 gap-2 pt-1">
                      <div>
                        <div class="mb-1 text-[10px] font-semibold text-slate-500">Foto Awal</div>
                        <img
                          src={uploadUrl(report.image_path)}
                          alt="Kondisi awal"
                          class="h-24 w-full rounded-lg border border-slate-200 object-cover"
                        />
                      </div>
                      <div>
                        <div class="mb-1 text-[10px] font-semibold text-slate-500">Foto Tindak Lanjut</div>
                        <img
                          src={uploadUrl(ins.followup_image_path)}
                          alt="Kondisi tindak lanjut"
                          class="h-24 w-full rounded-lg border border-slate-200 object-cover"
                        />
                      </div>
                    </div>
                  {/if}
                </div>
              {/each}
            </div>
          {/if}
        </div>
      </div>
    </div>
  {/if}
</section>

{#if confirmDeleteOpen && entry.report}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-[2px]"
    onclick={(e) => {
      if (e.target === e.currentTarget && !deleting) {
        confirmDeleteOpen = false;
      }
    }}
  >
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-report-title"
      class="w-full max-w-sm space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xl"
    >
      <div>
        <h2 id="delete-report-title" class="text-lg font-bold text-slate-900">
          Hapus Laporan?
        </h2>
        <p class="mt-1.5 text-sm text-slate-600">
          Laporan <span class="font-mono font-bold text-slate-900">{entry.report.tracking_code}</span> beserta foto dan riwayatnya akan dihapus permanen.
        </p>
      </div>

      {#if deleteError}
        <div class="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
          {deleteError}
        </div>
      {/if}

      <div class="flex items-center gap-2.5 pt-1">
        <button
          type="button"
          disabled={deleting}
          onclick={() => (confirmDeleteOpen = false)}
          class="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60"
        >
          Batal
        </button>
        <button
          type="button"
          disabled={deleting}
          onclick={handleConfirmDelete}
          class="flex-1 rounded-xl bg-red-600 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-red-700 disabled:opacity-60"
        >
          {deleting ? 'Menghapus...' : 'Hapus'}
        </button>
      </div>
    </div>
  </div>
{/if}
