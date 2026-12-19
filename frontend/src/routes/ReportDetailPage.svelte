<script lang="ts">
  import { ApiError, getReportDetail, uploadUrl, verifyReport } from '../lib/api';
  import BBoxCanvas from '../lib/components/BBoxCanvas.svelte';
  import OfficerSubnav from '../lib/components/OfficerSubnav.svelte';
  import PriorityBadge from '../lib/components/PriorityBadge.svelte';
  import { router } from '../lib/router.svelte';
  import {
    CONDITION_INFO,
    DAMAGE_CLASS_INFO,
    SEVERITY_INFO,
    STATUS_INFO,
    TRAFFIC_INFO,
    type ConditionStatus,
    type DamageClass,
    type DetectionInput,
    type DetectionOut,
    type ReportDetailOut,
    type ReportStatus,
    type ReportVerifyRequest,
    type SeverityLevel,
    type TrafficLevel,
  } from '../lib/types';

  interface Props {
    reportId: number;
  }

  let { reportId }: Props = $props();

  let report = $state<ReportDetailOut | null>(null);
  let loading = $state(true);
  let errorMsg = $state<string | null>(null);

  let severitySelection = $state<'auto' | SeverityLevel>('auto');
  let trafficLevel = $state<TrafficLevel>('sedang');
  let status = $state<ReportStatus>('pending_verification');
  let nextInspectionDate = $state('');
  let officerNotes = $state('');

  let rejectedIds = $state<Set<number>>(new Set());
  let restoredIds = $state<Set<number>>(new Set());
  let deletedIds = $state<Set<number>>(new Set());
  let addedDetections = $state<DetectionInput[]>([]);

  let showRejected = $state(true);
  let drawMode = $state(false);
  let drawClass = $state<DamageClass>('D40');
  let highlightedIndex = $state<number | null>(null);

  let saving = $state(false);
  let saveError = $state<string | null>(null);
  let saveSuccess = $state<string | null>(null);

  function syncFormFromReport(data: ReportDetailOut) {
    severitySelection = (data.verified_severity as SeverityLevel | null) ?? 'auto';
    trafficLevel = (data.traffic_level as TrafficLevel) ?? 'sedang';
    status = (data.status as ReportStatus) ?? 'pending_verification';
    nextInspectionDate = data.next_inspection_date ?? '';
    officerNotes = data.officer_notes ?? '';
    resetStagedBoxes();
  }

  function resetStagedBoxes() {
    rejectedIds = new Set();
    restoredIds = new Set();
    deletedIds = new Set();
    addedDetections = [];
    highlightedIndex = null;
  }

  async function loadReport(id: number) {
    if (!Number.isFinite(id) || id <= 0) {
      errorMsg = 'ID laporan tidak valid.';
      loading = false;
      return;
    }
    loading = true;
    errorMsg = null;
    saveError = null;
    saveSuccess = null;
    try {
      const data = await getReportDetail(id);
      report = data;
      syncFormFromReport(data);
    } catch (err) {
      report = null;
      errorMsg =
        err instanceof ApiError
          ? err.detail
          : 'Gagal memuat detail laporan dari backend.';
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    const id = reportId;
    loadReport(id);
  });

  const stagedExisting = $derived.by(() => {
    if (!report) return [] as Array<DetectionOut & { stagedChanged: boolean }>;
    return report.detections
      .filter((d) => !deletedIds.has(d.id))
      .map((d) => {
        let effectiveStatus = d.status;
        let stagedChanged = false;
        if (rejectedIds.has(d.id)) {
          effectiveStatus = 'rejected';
          stagedChanged = d.status !== 'rejected';
        } else if (restoredIds.has(d.id)) {
          effectiveStatus = 'active';
          stagedChanged = d.status !== 'active';
        }
        return { ...d, status: effectiveStatus, stagedChanged };
      });
  });

  const canvasDetections = $derived.by(() => {
    const existingForCanvas: Array<DetectionInput | DetectionOut> = stagedExisting.map((d) => ({
      id: d.id,
      report_id: d.report_id,
      source: d.source,
      damage_class: d.damage_class,
      confidence: d.confidence,
      x1: d.x1,
      y1: d.y1,
      x2: d.x2,
      y2: d.y2,
      status: d.status,
    }));
    const addedForCanvas: DetectionOut[] = addedDetections.map((d, idx) => ({
      id: -(idx + 1),
      report_id: report?.id ?? 0,
      source: 'officer',
      damage_class: d.damage_class,
      confidence: d.confidence ?? 1.0,
      x1: d.x1,
      y1: d.y1,
      x2: d.x2,
      y2: d.y2,
      status: 'active',
    }));
    return [...existingForCanvas, ...addedForCanvas];
  });

  const hasPendingBoxChanges = $derived(
    rejectedIds.size > 0 ||
      restoredIds.size > 0 ||
      deletedIds.size > 0 ||
      addedDetections.length > 0,
  );

  function toggleRejectExisting(det: DetectionOut & { stagedChanged: boolean }) {
    const nextRejected = new Set(rejectedIds);
    const nextRestored = new Set(restoredIds);

    if (det.status === 'active') {
      if (nextRestored.has(det.id)) {
        nextRestored.delete(det.id);
      } else {
        nextRejected.add(det.id);
      }
    } else {
      if (nextRejected.has(det.id)) {
        nextRejected.delete(det.id);
      } else {
        nextRestored.add(det.id);
      }
    }

    rejectedIds = nextRejected;
    restoredIds = nextRestored;
  }

  function stageDeleteExisting(detId: number) {
    const nextDeleted = new Set(deletedIds);
    nextDeleted.add(detId);
    deletedIds = nextDeleted;

    const nextRejected = new Set(rejectedIds);
    nextRejected.delete(detId);
    rejectedIds = nextRejected;

    const nextRestored = new Set(restoredIds);
    nextRestored.delete(detId);
    restoredIds = nextRestored;

    highlightedIndex = null;
  }

  function handleDrawBox(box: DetectionInput) {
    addedDetections = [...addedDetections, box];
    highlightedIndex = stagedExisting.length + addedDetections.length - 1;
  }

  function removeAddedBox(idx: number) {
    addedDetections = addedDetections.filter((_, i) => i !== idx);
    highlightedIndex = null;
  }

  function updateAddedBoxClass(idx: number, cls: DamageClass) {
    addedDetections = addedDetections.map((item, i) =>
      i === idx ? { ...item, damage_class: cls } : item,
    );
  }

  async function handleVerifySubmit(event: SubmitEvent) {
    event.preventDefault();
    if (!report) return;

    saving = true;
    saveError = null;
    saveSuccess = null;

    const payload: ReportVerifyRequest = {
      traffic_level: trafficLevel,
      status,
      officer_notes: officerNotes,
      rejected_detection_ids: Array.from(rejectedIds),
      restored_detection_ids: Array.from(restoredIds),
      deleted_detection_ids: Array.from(deletedIds),
      added_detections: addedDetections,
    };

    if (severitySelection === 'auto') {
      payload.clear_verified_severity = true;
    } else {
      payload.verified_severity = severitySelection;
    }

    if (nextInspectionDate.trim()) {
      payload.next_inspection_date = nextInspectionDate.trim();
    }

    try {
      const updated = await verifyReport(report.id, payload);
      report = updated;
      syncFormFromReport(updated);
      saveSuccess = `Verifikasi tersimpan. Skor prioritas terbaru: ${updated.priority_score.toFixed(1)} (${updated.priority_tier.toUpperCase()}).`;
    } catch (err) {
      saveError =
        err instanceof ApiError
          ? err.detail
          : 'Gagal menyimpan hasil verifikasi ke server.';
    } finally {
      saving = false;
    }
  }

  function formatDateTime(iso: string | null): string {
    if (!iso) return '-';
    return new Date(iso).toLocaleString('id-ID', {
      dateStyle: 'medium',
      timeStyle: 'short',
    });
  }

  function formatDateOnly(iso: string | null): string {
    if (!iso) return '-';
    return new Date(`${iso}T00:00:00`).toLocaleDateString('id-ID', {
      dateStyle: 'long',
    });
  }

  const damageClasses: DamageClass[] = ['D40', 'D20', 'D10', 'D00'];
  const statusKeys: ReportStatus[] = [
    'pending_verification',
    'verified',
    'scheduled',
    'in_progress',
    'resolved',
    'rejected',
  ];
</script>

<section class="space-y-6">
  <OfficerSubnav
    breadcrumbLabel={report ? `Verifikasi ${report.tracking_code}` : 'Detail Laporan'}
  />

  {#if loading}
    <div class="rounded-2xl border border-slate-200 bg-white p-8 text-sm text-slate-500">
      Memuat detail laporan...
    </div>
  {:else if errorMsg}
    <div class="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
      <div class="font-bold">Gagal Memuat Laporan</div>
      <div class="mt-1">{errorMsg}</div>
    </div>
  {:else if report}
    {@const statusMeta = STATUS_INFO[report.status as ReportStatus] ?? STATUS_INFO.pending_verification}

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
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-3">
        <PriorityBadge tier={report.priority_tier} score={report.priority_score} />
        <button
          type="button"
          onclick={() => router.navigate(`/lacak/${report?.tracking_code}`)}
          class="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          Tampilan Publik
        </button>
      </div>
    </div>

    <div class="grid gap-6 lg:grid-cols-12">
      <!-- Left Column: Interactive Bounding-Box Editor & Metadata -->
      <div class="space-y-6 lg:col-span-7">
        <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 class="text-base font-bold text-slate-900">
                Editor Kotak Deteksi (Human-in-the-Loop)
              </h2>
              <p class="text-xs text-slate-500">
                Tolak kotak AI yang keliru atau gambar kotak tambahan untuk kerusakan yang terlewat.
              </p>
            </div>

            <div class="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onclick={() => (drawMode = !drawMode)}
                class="rounded-xl border px-3 py-1.5 text-xs font-semibold transition {drawMode
                  ? 'border-amber-600 bg-amber-500 text-slate-950 shadow-xs'
                  : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'}"
              >
                {drawMode ? 'Selesai Menggambar' : '+ Gambar Kotak Manual'}
              </button>

              <label class="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  bind:checked={showRejected}
                  class="rounded border-slate-300 text-slate-900 focus:ring-amber-500"
                />
                Tampilkan Ditolak
              </label>
            </div>
          </div>

          {#if drawMode}
            <div class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-950">
              <span>
                <strong>Mode Gambar Aktif:</strong> Klik dan seret di atas foto jalan untuk menandai kerusakan baru.
              </span>
              <label class="inline-flex items-center gap-2 font-semibold">
                <span>Kelas:</span>
                <select
                  bind:value={drawClass}
                  class="rounded-lg border border-amber-400 bg-white px-2.5 py-1 text-xs font-semibold text-slate-900 focus:outline-none"
                >
                  {#each damageClasses as cls}
                    <option value={cls}>{cls} — {DAMAGE_CLASS_INFO[cls].labelId}</option>
                  {/each}
                </select>
              </label>
            </div>
          {/if}

          <BBoxCanvas
            imageSrc={uploadUrl(report.image_path)}
            detections={canvasDetections}
            {showRejected}
            {highlightedIndex}
            {drawMode}
            {drawClass}
            onSelect={(idx) => (highlightedIndex = highlightedIndex === idx ? null : idx)}
            onDrawBox={handleDrawBox}
          />

          {#if hasPendingBoxChanges}
            <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
              <span>
                Ada perubahan kotak deteksi yang belum disimpan. Klik <strong>Simpan Verifikasi</strong> di sebelah kanan untuk menerapkan ke database.
              </span>
              <button
                type="button"
                onclick={resetStagedBoxes}
                class="rounded-lg border border-amber-300 bg-white px-2.5 py-1 font-semibold text-amber-900 hover:bg-amber-100"
              >
                Batalkan Edit Kotak
              </button>
            </div>
          {/if}

          <!-- Detection Management List -->
          <div class="space-y-2 pt-1">
            <div class="flex items-center justify-between">
              <h3 class="text-xs font-bold uppercase tracking-wide text-slate-600">
                Daftar Kotak Deteksi ({stagedExisting.length + addedDetections.length})
              </h3>
              {#if deletedIds.size > 0}
                <span class="text-[11px] font-medium text-red-600">
                  {deletedIds.size} kotak akan dihapus saat disimpan
                </span>
              {/if}
            </div>

            {#if stagedExisting.length === 0 && addedDetections.length === 0}
              <div class="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-4 text-center text-xs text-slate-500">
                Belum ada kotak deteksi aktif. Aktifkan <strong>+ Gambar Kotak Manual</strong> jika perlu menambahkan kerusakan.
              </div>
            {:else}
              <div class="space-y-2">
                {#each stagedExisting as det, idx}
                  {@const info = DAMAGE_CLASS_INFO[det.damage_class]}
                  {@const isRejected = det.status === 'rejected'}
                  {@const isHighlighted = highlightedIndex === idx}
                  <div
                    role="button"
                    tabindex="0"
                    onclick={() => (highlightedIndex = isHighlighted ? null : idx)}
                    onkeydown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        highlightedIndex = isHighlighted ? null : idx;
                      }
                    }}
                    class="flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3 py-2 text-xs transition {isHighlighted
                      ? 'border-slate-900 bg-slate-50 ring-1 ring-slate-900'
                      : isRejected
                        ? 'border-slate-200 bg-slate-50/70 opacity-75'
                        : 'border-slate-200 bg-white hover:bg-slate-50'}"
                  >
                    <div class="flex flex-wrap items-center gap-2">
                      <span
                        class="h-3 w-3 rounded-xs"
                        style="background-color: {isRejected ? '#94a3b8' : info.color}"
                      ></span>
                      <span class="font-bold text-slate-900 {isRejected ? 'line-through' : ''}">
                        {det.damage_class} · {info.labelId}
                      </span>
                      <span class="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
                        {det.source === 'officer' ? 'Petugas' : `AI ${(det.confidence * 100).toFixed(0)}%`}
                      </span>
                      {#if isRejected}
                        <span class="rounded-full bg-slate-200 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                          Ditolak
                        </span>
                      {:else}
                        <span class="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                          Aktif
                        </span>
                      {/if}
                      {#if det.stagedChanged}
                        <span class="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                          Draft
                        </span>
                      {/if}
                    </div>

                    <div class="flex items-center gap-1.5">
                      <button
                        type="button"
                        onclick={(e) => {
                          e.stopPropagation();
                          toggleRejectExisting(det);
                        }}
                        class="rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition {isRejected
                          ? 'border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100'
                          : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-100'}"
                      >
                        {isRejected ? 'Pulihkan' : 'Tolak'}
                      </button>
                      <button
                        type="button"
                        onclick={(e) => {
                          e.stopPropagation();
                          stageDeleteExisting(det.id);
                        }}
                        class="rounded-lg border border-red-200 bg-red-50 px-2.5 py-1 text-[11px] font-semibold text-red-700 hover:bg-red-100"
                      >
                        Hapus
                      </button>
                    </div>
                  </div>
                {/each}

                {#each addedDetections as box, addIdx}
                  {@const canvasIdx = stagedExisting.length + addIdx}
                  {@const info = DAMAGE_CLASS_INFO[box.damage_class]}
                  {@const isHighlighted = highlightedIndex === canvasIdx}
                  <div
                    class="flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3 py-2 text-xs {isHighlighted
                      ? 'border-amber-600 bg-amber-50'
                      : 'border-amber-200 bg-amber-50/50'}"
                  >
                    <div class="flex flex-wrap items-center gap-2">
                      <span class="h-3 w-3 rounded-xs" style="background-color: {info.color}"></span>
                      <span class="rounded-full bg-amber-200 px-2 py-0.5 text-[10px] font-bold text-amber-950">
                        Baru (Petugas)
                      </span>
                      <select
                        value={box.damage_class}
                        onchange={(e) =>
                          updateAddedBoxClass(
                            addIdx,
                            (e.currentTarget as HTMLSelectElement).value as DamageClass,
                          )}
                        class="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs font-semibold text-slate-900"
                      >
                        {#each damageClasses as cls}
                          <option value={cls}>{cls} — {DAMAGE_CLASS_INFO[cls].labelId}</option>
                        {/each}
                      </select>
                      <span class="font-mono text-[11px] text-slate-500">
                        [{box.x1.toFixed(2)}, {box.y1.toFixed(2)} &rarr; {box.x2.toFixed(2)}, {box.y2.toFixed(2)}]
                      </span>
                    </div>

                    <button
                      type="button"
                      onclick={() => removeAddedBox(addIdx)}
                      class="rounded-lg border border-red-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-red-700 hover:bg-red-50"
                    >
                      Hapus
                    </button>
                  </div>
                {/each}
              </div>
            {/if}
          </div>
        </div>

        <!-- Metadata Card -->
        <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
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
          </dl>
        </div>
      </div>

      <!-- Right Column: Priority Breakdown, Verification Form, Inspections -->
      <div class="space-y-6 lg:col-span-5">
        <!-- Priority Score Breakdown -->
        <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-base font-bold text-slate-900">Rincian Skor Prioritas</h2>
            <PriorityBadge
              tier={report.priority_breakdown.tier}
              score={report.priority_breakdown.score}
            />
          </div>

          <div class="space-y-3 text-xs">
            <div>
              <div class="mb-1 flex items-center justify-between">
                <span class="font-semibold text-slate-700">
                  Faktor Keparahan (S)
                </span>
                <span class="font-mono font-bold text-slate-900">
                  {(report.priority_breakdown.severity_factor * 100).toFixed(0)}%
                  · {SEVERITY_INFO[report.priority_breakdown.effective_severity].labelId}
                  ({report.verified_severity ? 'Petugas' : 'AI'})
                </span>
              </div>
              <div class="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  class="h-full rounded-full bg-red-500"
                  style="width: {Math.round(report.priority_breakdown.severity_factor * 100)}%"
                ></div>
              </div>
            </div>

            <div>
              <div class="mb-1 flex items-center justify-between">
                <span class="font-semibold text-slate-700">
                  Faktor Lalu Lintas (T)
                </span>
                <span class="font-mono font-bold text-slate-900">
                  {(report.priority_breakdown.traffic_factor * 100).toFixed(0)}%
                  · {TRAFFIC_INFO[report.traffic_level as TrafficLevel]?.labelId ?? report.traffic_level}
                </span>
              </div>
              <div class="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  class="h-full rounded-full bg-amber-500"
                  style="width: {Math.round(report.priority_breakdown.traffic_factor * 100)}%"
                ></div>
              </div>
            </div>

            <div>
              <div class="mb-1 flex items-center justify-between">
                <span class="font-semibold text-slate-700">
                  Faktor Umur Laporan (A)
                </span>
                <span class="font-mono font-bold text-slate-900">
                  {(report.priority_breakdown.age_factor * 100).toFixed(0)}%
                  ({report.priority_breakdown.days_elapsed} hari)
                </span>
              </div>
              <div class="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  class="h-full rounded-full bg-indigo-500"
                  style="width: {Math.round(report.priority_breakdown.age_factor * 100)}%"
                ></div>
              </div>
            </div>
          </div>
        </div>

        <!-- Officer HITL Verification Form -->
        <form
          onsubmit={handleVerifySubmit}
          class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4"
        >
          <h2 class="text-base font-bold text-slate-900">Keputusan &amp; Verifikasi Petugas</h2>

          {#if saveError}
            <div class="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700">
              {saveError}
            </div>
          {/if}

          {#if saveSuccess}
            <div class="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-800">
              {saveSuccess}
            </div>
          {/if}

          <div>
            <div class="mb-1.5 flex items-center justify-between text-xs font-semibold text-slate-700">
              <span>Keparahan Terverifikasi</span>
              <span class="font-normal text-slate-500">
                Saran AI: {SEVERITY_INFO[report.ai_severity as SeverityLevel]?.labelId ?? report.ai_severity}
              </span>
            </div>
            <div class="grid grid-cols-4 gap-1.5">
              <button
                type="button"
                onclick={() => (severitySelection = 'auto')}
                class="rounded-xl border px-2 py-2 text-xs font-semibold transition {severitySelection === 'auto'
                  ? 'border-slate-900 bg-slate-900 text-white'
                  : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'}"
              >
                Otomatis AI
              </button>
              {#each (['rendah', 'sedang', 'berat'] as SeverityLevel[]) as level}
                <button
                  type="button"
                  onclick={() => (severitySelection = level)}
                  class="rounded-xl border px-2 py-2 text-xs font-semibold transition {severitySelection === level
                    ? 'border-amber-500 bg-amber-500 text-slate-950'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'}"
                >
                  {SEVERITY_INFO[level].labelId}
                </button>
              {/each}
            </div>
          </div>

          <div>
            <div class="mb-1.5 text-xs font-semibold text-slate-700">Kepadatan Lalu Lintas</div>
            <div class="grid grid-cols-3 gap-1.5">
              {#each (['rendah', 'sedang', 'tinggi'] as TrafficLevel[]) as level}
                <button
                  type="button"
                  onclick={() => (trafficLevel = level)}
                  class="rounded-xl border px-2.5 py-2 text-xs font-semibold transition {trafficLevel === level
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'}"
                >
                  {TRAFFIC_INFO[level].labelId}
                </button>
              {/each}
            </div>
          </div>

          <label class="block">
            <span class="mb-1.5 block text-xs font-semibold text-slate-700">Status Laporan</span>
            <select
              bind:value={status}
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
              bind:value={nextInspectionDate}
              class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
            />
          </label>

          <label class="block">
            <span class="mb-1.5 block text-xs font-semibold text-slate-700">
              Catatan Verifikasi / Tindak Lanjut Petugas
            </span>
            <textarea
              rows="3"
              bind:value={officerNotes}
              placeholder="Mis. Perlu penambalan aspal hotmix segera sebelum jam sibuk..."
              class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
            ></textarea>
          </label>

          <button
            type="submit"
            disabled={saving}
            class="w-full rounded-xl bg-amber-500 px-4 py-2.5 text-sm font-bold text-slate-950 shadow-xs transition hover:bg-amber-400 disabled:opacity-60"
          >
            {saving ? 'Menyimpan Verifikasi...' : 'Simpan Verifikasi & Hitung Ulang Prioritas'}
          </button>
        </form>

        <!-- Re-inspection History Card -->
        <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-base font-bold text-slate-900">
              Riwayat Inspeksi Ulang ({report.inspections.length})
            </h2>
            <button
              type="button"
              onclick={() => router.navigate('/dashboard/inspeksi')}
              class="text-xs font-semibold text-amber-700 hover:text-amber-800"
            >
              Kelola Inspeksi &rarr;
            </button>
          </div>

          {#if report.inspections.length === 0}
            <p class="text-xs text-slate-500">
              Belum ada jadwal inspeksi ulang. Isi tanggal inspeksi di form atas atau buka halaman Jadwal Inspeksi.
            </p>
          {:else}
            <div class="space-y-3">
              {#each report.inspections as ins}
                <div class="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-1.5">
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
