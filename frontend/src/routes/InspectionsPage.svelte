<script lang="ts">
  import { onDestroy } from 'svelte';
  import {
    ApiError,
    listInspections,
    listReports,
    uploadUrl,
    upsertInspection,
  } from '../lib/api';
  import OfficerSubnav from '../lib/components/OfficerSubnav.svelte';
  import PriorityBadge from '../lib/components/PriorityBadge.svelte';
  import { router } from '../lib/router.svelte';
  import {
    CONDITION_INFO,
    STATUS_INFO,
    type ConditionStatus,
    type InspectionOut,
    type PriorityTier,
    type ReportStatus,
    type ReportSummaryOut,
  } from '../lib/types';

  type InspectionFilter = 'all' | 'upcoming' | 'overdue' | 'completed';

  interface Props {
    initialFilter?: InspectionFilter;
  }

  let { initialFilter = 'all' }: Props = $props();

  let activeFilter = $state<InspectionFilter>('all');
  let inspections = $state<InspectionOut[]>([]);
  let allInspections = $state<InspectionOut[]>([]);
  let activeReports = $state<ReportSummaryOut[]>([]);
  let loading = $state(true);
  let errorMsg = $state<string | null>(null);
  let actionSuccess = $state<string | null>(null);

  // Create schedule form state
  let showCreateForm = $state(false);
  let newReportId = $state<number>(0);
  let newScheduledDate = $state(defaultDateOffset(7));
  let newInspectorName = $state('');
  let newNotes = $state('');
  let creating = $state(false);
  let createError = $state<string | null>(null);

  // Inline completion form state
  let editingInspectionId = $state<number | null>(null);
  let editCondition = $state<ConditionStatus>('membaik');
  let editCompletedDate = $state(defaultDateOffset(0));
  let editInspectorName = $state('');
  let editNotes = $state('');
  let editFile = $state<File | null>(null);
  let editPreviewUrl = $state<string | null>(null);
  let savingEdit = $state(false);
  let editError = $state<string | null>(null);

  let previewImageSrc = $state<string | null>(null);

  function defaultDateOffset(days: number): string {
    const dt = new Date();
    dt.setDate(dt.getDate() + days);
    const yyyy = dt.getFullYear();
    const mm = String(dt.getMonth() + 1).padStart(2, '0');
    const dd = String(dt.getDate()).padStart(2, '0');
    return `${yyyy}-${mm}-${dd}`;
  }

  function clearEditPreview() {
    if (editPreviewUrl) {
      URL.revokeObjectURL(editPreviewUrl);
      editPreviewUrl = null;
    }
  }

  onDestroy(clearEditPreview);

  async function loadData(filter: InspectionFilter) {
    loading = true;
    errorMsg = null;
    try {
      const [filteredRes, allRes, reportsRes] = await Promise.all([
        listInspections(filter),
        filter === 'all' ? Promise.resolve(null) : listInspections('all'),
        listReports({ status: 'active', sort_by: 'priority_score', order: 'desc' }),
      ]);
      inspections = filteredRes;
      allInspections = allRes ?? filteredRes;
      activeReports = reportsRes;
      if (newReportId === 0 && reportsRes.length > 0) {
        newReportId = reportsRes[0].id;
      }
    } catch (err) {
      errorMsg =
        err instanceof ApiError
          ? err.detail
          : 'Gagal memuat daftar inspeksi ulang.';
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    const normalized: InspectionFilter =
      initialFilter === 'upcoming' ||
      initialFilter === 'overdue' ||
      initialFilter === 'completed'
        ? initialFilter
        : 'all';
    activeFilter = normalized;
    loadData(normalized);
  });

  function switchFilter(next: InspectionFilter) {
    activeFilter = next;
    const path =
      next === 'all' ? '/dashboard/inspeksi' : `/dashboard/inspeksi?filter=${next}`;
    router.navigate(path);
  }

  const counts = $derived.by(() => {
    let overdue = 0;
    let upcoming = 0;
    let completed = 0;
    for (const item of allInspections) {
      if (item.completed_date !== null) {
        completed += 1;
      } else if (item.is_overdue) {
        overdue += 1;
      } else {
        upcoming += 1;
      }
    }
    return {
      all: allInspections.length,
      overdue,
      upcoming,
      completed,
    };
  });

  async function handleCreateSubmit(event: SubmitEvent) {
    event.preventDefault();
    createError = null;
    actionSuccess = null;

    if (!newReportId) {
      createError = 'Pilih laporan yang akan dijadwalkan.';
      return;
    }
    if (!newScheduledDate) {
      createError = 'Tanggal jadwal inspeksi wajib diisi.';
      return;
    }

    creating = true;
    try {
      const created = await upsertInspection(newReportId, {
        scheduledDate: newScheduledDate,
        inspectorName: newInspectorName.trim() || undefined,
        notes: newNotes.trim() || undefined,
      });
      showCreateForm = false;
      newInspectorName = '';
      newNotes = '';
      newScheduledDate = defaultDateOffset(7);
      actionSuccess = `Jadwal inspeksi untuk ${created.report_tracking_code ?? `Laporan #${created.report_id}`} berhasil ditambahkan.`;
      await loadData(activeFilter);
    } catch (err) {
      createError =
        err instanceof ApiError
          ? err.detail
          : 'Gagal membuat jadwal inspeksi baru.';
    } finally {
      creating = false;
    }
  }

  function openEditForm(ins: InspectionOut) {
    clearEditPreview();
    editingInspectionId = ins.id;
    editCondition = (ins.condition_status as ConditionStatus) ?? 'membaik';
    editCompletedDate = ins.completed_date ?? defaultDateOffset(0);
    editInspectorName = ins.inspector_name ?? '';
    editNotes = ins.notes ?? '';
    editFile = null;
    editError = null;
  }

  function closeEditForm() {
    clearEditPreview();
    editingInspectionId = null;
    editFile = null;
    editError = null;
  }

  function handleFollowupFileChange(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0] ?? null;
    clearEditPreview();
    editFile = file;
    if (file) {
      editPreviewUrl = URL.createObjectURL(file);
    }
  }

  async function handleCompleteSubmit(event: SubmitEvent, ins: InspectionOut) {
    event.preventDefault();
    editError = null;
    actionSuccess = null;
    savingEdit = true;

    try {
      const updated = await upsertInspection(ins.report_id, {
        inspectionId: ins.id,
        completedDate: editCompletedDate || defaultDateOffset(0),
        conditionStatus: editCondition,
        inspectorName: editInspectorName.trim() || undefined,
        notes: editNotes.trim() || undefined,
        followupImage: editFile ?? undefined,
      });
      closeEditForm();
      actionSuccess = `Hasil inspeksi untuk ${updated.report_tracking_code ?? `Laporan #${updated.report_id}`} berhasil disimpan.`;
      await loadData(activeFilter);
    } catch (err) {
      editError =
        err instanceof ApiError
          ? err.detail
          : 'Gagal menyimpan hasil inspeksi.';
    } finally {
      savingEdit = false;
    }
  }

  function formatDateOnly(iso: string | null): string {
    if (!iso) return '-';
    return new Date(`${iso}T00:00:00`).toLocaleDateString('id-ID', {
      dateStyle: 'long',
    });
  }

  const filterTabs: Array<{ key: InspectionFilter; label: string }> = [
    { key: 'all', label: 'Semua' },
    { key: 'overdue', label: 'Jatuh Tempo' },
    { key: 'upcoming', label: 'Akan Datang' },
    { key: 'completed', label: 'Selesai' },
  ];
</script>

<section class="space-y-6">
  <OfficerSubnav />

  <div class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
    <div>
      <h1 class="text-2xl font-bold tracking-tight text-slate-900">
        Jadwal &amp; Pelaporan Inspeksi Ulang
      </h1>
      <p class="mt-1 text-sm text-slate-600">
        Pantau inspeksi ulang yang jatuh tempo maupun terjadwal, lalu catat kondisi lapangan beserta foto pembanding.
      </p>
    </div>

    <button
      type="button"
      onclick={() => (showCreateForm = !showCreateForm)}
      class="inline-flex shrink-0 items-center justify-center rounded-xl bg-amber-500 px-4 py-2 text-sm font-bold text-slate-950 shadow-xs transition hover:bg-amber-400"
    >
      {showCreateForm ? 'Tutup Form Jadwal' : '+ Jadwalkan Inspeksi Baru'}
    </button>
  </div>

  {#if errorMsg}
    <div class="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      {errorMsg}
    </div>
  {/if}

  {#if actionSuccess}
    <div class="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm font-medium text-emerald-800">
      {actionSuccess}
    </div>
  {/if}

  <!-- Expandable Create Schedule Panel -->
  {#if showCreateForm}
    <form
      onsubmit={handleCreateSubmit}
      class="rounded-2xl border border-amber-200 bg-amber-50/70 p-5 shadow-xs space-y-4"
    >
      <div class="flex items-center justify-between gap-2">
        <h2 class="text-base font-bold text-slate-900">Buat Jadwal Inspeksi Baru</h2>
        <button
          type="button"
          onclick={() => (showCreateForm = false)}
          class="text-xs font-semibold text-slate-600 hover:text-slate-900"
        >
          Batal
        </button>
      </div>

      {#if createError}
        <div class="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
          {createError}
        </div>
      {/if}

      <div class="grid gap-4 md:grid-cols-2">
        <label class="block md:col-span-2">
          <span class="mb-1 block text-xs font-semibold text-slate-700">Pilih Laporan Aktif</span>
          <select
            bind:value={newReportId}
            class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
          >
            {#if activeReports.length === 0}
              <option value={0}>Tidak ada laporan aktif</option>
            {:else}
              {#each activeReports as r}
                <option value={r.id}>
                  {r.tracking_code} — {r.address} (Skor {r.priority_score.toFixed(1)})
                </option>
              {/each}
            {/if}
          </select>
        </label>

        <label class="block">
          <span class="mb-1 block text-xs font-semibold text-slate-700">Tanggal Target Inspeksi</span>
          <input
            type="date"
            bind:value={newScheduledDate}
            required
            class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
          />
        </label>

        <label class="block">
          <span class="mb-1 block text-xs font-semibold text-slate-700">Nama Petugas (Opsional)</span>
          <input
            type="text"
            bind:value={newInspectorName}
            placeholder="Mis. Budi Santoso"
            class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
          />
        </label>

        <label class="block md:col-span-2">
          <span class="mb-1 block text-xs font-semibold text-slate-700">Catatan Rencana Inspeksi (Opsional)</span>
          <input
            type="text"
            bind:value={newNotes}
            placeholder="Mis. Periksa pelebaran retak setelah hujan deras..."
            class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
          />
        </label>
      </div>

      <div class="flex justify-end">
        <button
          type="submit"
          disabled={creating || activeReports.length === 0}
          class="rounded-xl bg-slate-900 px-5 py-2 text-sm font-bold text-white transition hover:bg-slate-800 disabled:opacity-60"
        >
          {creating ? 'Menyimpan...' : 'Simpan Jadwal Inspeksi'}
        </button>
      </div>
    </form>
  {/if}

  <!-- Filter Tabs -->
  <div class="flex flex-wrap items-center gap-2">
    {#each filterTabs as tab}
      {@const count = counts[tab.key]}
      {@const active = activeFilter === tab.key}
      <button
        type="button"
        onclick={() => switchFilter(tab.key)}
        class="inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition {active
          ? 'border-slate-900 bg-slate-900 text-white shadow-xs'
          : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'}"
      >
        <span>{tab.label}</span>
        <span
          class="rounded-full px-2 py-0.5 font-mono text-[11px] {active
            ? 'bg-white/20 text-white'
            : tab.key === 'overdue' && count > 0
              ? 'bg-red-100 text-red-700'
              : 'bg-slate-100 text-slate-600'}"
        >
          {count}
        </span>
      </button>
    {/each}
  </div>

  <!-- Inspection Cards List -->
  {#if loading}
    <div class="rounded-2xl border border-slate-200 bg-white p-8 text-sm text-slate-500">
      Memuat daftar jadwal inspeksi...
    </div>
  {:else if inspections.length === 0}
    <div class="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
      Tidak ada jadwal inspeksi pada kategori ini.
    </div>
  {:else}
    <div class="space-y-4">
      {#each inspections as ins}
        {@const reportStatusMeta = ins.report_status
          ? STATUS_INFO[ins.report_status as ReportStatus]
          : null}
        {@const isEditing = editingInspectionId === ins.id}

        <div class="rounded-2xl border bg-white p-5 shadow-xs space-y-4 {ins.is_overdue
          ? 'border-red-200'
          : 'border-slate-200'}">
          <div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div class="space-y-1">
              <div class="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onclick={() => router.navigate(`/dashboard/laporan/${ins.report_id}`)}
                  class="font-mono text-sm font-bold text-slate-900 underline decoration-slate-300 underline-offset-4 hover:text-amber-700"
                >
                  {ins.report_tracking_code ?? `Laporan #${ins.report_id}`}
                </button>

                {#if ins.completed_date}
                  {@const cMeta = ins.condition_status
                    ? CONDITION_INFO[ins.condition_status as ConditionStatus]
                    : null}
                  <span class="rounded-full border border-emerald-200 bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
                    Selesai
                  </span>
                  {#if cMeta}
                    <span class="rounded-full border px-2.5 py-0.5 text-xs font-semibold {cMeta.badgeClass}">
                      Kondisi: {cMeta.labelId}
                    </span>
                  {/if}
                {:else if ins.is_overdue}
                  <span class="rounded-full border border-red-200 bg-red-100 px-2.5 py-0.5 text-xs font-semibold text-red-800">
                    Jatuh Tempo / Terlambat
                  </span>
                {:else}
                  <span class="rounded-full border border-sky-200 bg-sky-100 px-2.5 py-0.5 text-xs font-semibold text-sky-800">
                    Terjadwal
                  </span>
                {/if}

                {#if reportStatusMeta}
                  <span class="rounded-full border px-2.5 py-0.5 text-[11px] font-medium {reportStatusMeta.badgeClass}">
                    Status Laporan: {reportStatusMeta.labelId}
                  </span>
                {/if}
              </div>

              <p class="text-sm font-medium text-slate-700">
                {ins.report_address ?? 'Alamat tidak tersedia'}
              </p>

              <div class="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                <span>
                  Target Jadwal: <strong class="text-slate-800">{formatDateOnly(ins.scheduled_date)}</strong>
                </span>
                {#if ins.completed_date}
                  <span>
                    Tanggal Selesai: <strong class="text-slate-800">{formatDateOnly(ins.completed_date)}</strong>
                  </span>
                {/if}
                {#if ins.inspector_name}
                  <span>
                    Petugas: <strong class="text-slate-800">{ins.inspector_name}</strong>
                  </span>
                {/if}
              </div>
            </div>

            <div class="flex flex-wrap items-center gap-2.5">
              {#if ins.report_priority_tier}
                <PriorityBadge
                  tier={ins.report_priority_tier as PriorityTier}
                  score={ins.report_priority_score}
                  size="sm"
                />
              {/if}
              <button
                type="button"
                onclick={() => (isEditing ? closeEditForm() : openEditForm(ins))}
                class="rounded-xl px-3.5 py-2 text-xs font-semibold transition {isEditing
                  ? 'border border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
                  : 'bg-slate-900 text-white hover:bg-slate-800'}"
              >
                {isEditing
                  ? 'Tutup Form'
                  : ins.completed_date
                    ? 'Edit Hasil Inspeksi'
                    : 'Catat Hasil Inspeksi'}
              </button>
            </div>
          </div>

          {#if ins.notes || ins.followup_image_path}
            <div class="flex flex-col gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5 sm:flex-row sm:items-start">
              {#if ins.followup_image_path}
                <button
                  type="button"
                  onclick={() => (previewImageSrc = uploadUrl(ins.followup_image_path!))}
                  class="shrink-0 overflow-hidden rounded-lg border border-slate-200 bg-white"
                  title="Klik untuk memperbesar foto tindak lanjut"
                >
                  <img
                    src={uploadUrl(ins.followup_image_path)}
                    alt="Foto tindak lanjut inspeksi"
                    class="h-24 w-36 object-cover"
                  />
                </button>
              {/if}
              <div class="text-xs text-slate-700">
                <div class="font-semibold text-slate-900">Catatan Temuan:</div>
                <p class="mt-1">{ins.notes || 'Tidak ada catatan tambahan.'}</p>
              </div>
            </div>
          {/if}

          {#if isEditing}
            <form
              onsubmit={(e) => handleCompleteSubmit(e, ins)}
              class="rounded-xl border border-amber-200 bg-amber-50/60 p-4 space-y-4"
            >
              <div class="text-sm font-bold text-slate-900">
                Pelaporan Hasil Inspeksi Lapangan
              </div>

              {#if editError}
                <div class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
                  {editError}
                </div>
              {/if}

              <div class="grid gap-4 sm:grid-cols-2">
                <div>
                  <div class="mb-1.5 text-xs font-semibold text-slate-700">
                    Kondisi Lapangan
                  </div>
                  <div class="grid grid-cols-3 gap-1.5">
                    {#each (['membaik', 'stabil', 'memburuk'] as ConditionStatus[]) as cond}
                      <button
                        type="button"
                        onclick={() => (editCondition = cond)}
                        class="rounded-xl border px-2 py-2 text-xs font-semibold transition {editCondition === cond
                          ? 'border-slate-900 bg-slate-900 text-white'
                          : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'}"
                      >
                        {CONDITION_INFO[cond].labelId}
                      </button>
                    {/each}
                  </div>
                </div>

                <label class="block">
                  <span class="mb-1.5 block text-xs font-semibold text-slate-700">
                    Tanggal Selesai Inspeksi
                  </span>
                  <input
                    type="date"
                    bind:value={editCompletedDate}
                    required
                    class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
                  />
                </label>

                <label class="block">
                  <span class="mb-1.5 block text-xs font-semibold text-slate-700">
                    Nama Petugas Lapangan
                  </span>
                  <input
                    type="text"
                    bind:value={editInspectorName}
                    placeholder="Mis. Andi Wijaya"
                    class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
                  />
                </label>

                <label class="block">
                  <span class="mb-1.5 block text-xs font-semibold text-slate-700">
                    Foto Perbandingan Tindak Lanjut (Opsional)
                  </span>
                  <input
                    type="file"
                    accept="image/*"
                    onchange={handleFollowupFileChange}
                    class="block w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-900 file:px-3 file:py-1 file:text-xs file:font-semibold file:text-white"
                  />
                </label>

                <label class="block sm:col-span-2">
                  <span class="mb-1.5 block text-xs font-semibold text-slate-700">
                    Catatan Temuan Lapangan
                  </span>
                  <textarea
                    rows="2"
                    bind:value={editNotes}
                    placeholder="Catat perubahan kondisi kerusakan atau status penambalan..."
                    class="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
                  ></textarea>
                </label>
              </div>

              {#if editPreviewUrl}
                <div>
                  <div class="mb-1 text-xs font-semibold text-slate-700">Pratinjau Foto Unggahan:</div>
                  <img
                    src={editPreviewUrl}
                    alt="Pratinjau foto tindak lanjut"
                    class="h-36 rounded-xl border border-slate-200 object-cover"
                  />
                </div>
              {/if}

              <div class="flex flex-wrap justify-end gap-2">
                <button
                  type="button"
                  onclick={closeEditForm}
                  class="rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Batal
                </button>
                <button
                  type="submit"
                  disabled={savingEdit}
                  class="rounded-xl bg-amber-500 px-5 py-2 text-xs font-bold text-slate-950 transition hover:bg-amber-400 disabled:opacity-60"
                >
                  {savingEdit ? 'Menyimpan...' : 'Simpan Hasil Inspeksi'}
                </button>
              </div>
            </form>
          {/if}
        </div>
      {/each}
    </div>
  {/if}

  {#if previewImageSrc}
    <div
      role="dialog"
      aria-modal="true"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4"
    >
      <div class="relative max-w-3xl overflow-hidden rounded-2xl bg-white p-3 shadow-xl">
        <div class="mb-2 flex items-center justify-between px-1">
          <span class="text-xs font-bold text-slate-800">Foto Perbandingan Tindak Lanjut</span>
          <button
            type="button"
            onclick={() => (previewImageSrc = null)}
            class="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            Tutup
          </button>
        </div>
        <img
          src={previewImageSrc}
          alt="Foto tindak lanjut diperbesar"
          class="max-h-[75vh] w-auto rounded-xl object-contain"
        />
      </div>
    </div>
  {/if}
</section>
