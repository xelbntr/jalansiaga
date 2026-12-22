<script lang="ts">
  import { ApiError, createReport } from '../lib/api';
  import BBoxCanvas from '../lib/components/BBoxCanvas.svelte';
  import MapPicker from '../lib/components/MapPicker.svelte';
  import PriorityBadge from '../lib/components/PriorityBadge.svelte';
  import { dashboardPageState, reportPageState } from '../lib/stores/pageState.svelte';
  import {
    DAMAGE_CLASS_INFO,
    SEVERITY_INFO,
    TRAFFIC_INFO,
    computePreviewPriority,
    type TrafficLevel,
  } from '../lib/types';

  let dragActive = $state(false);
  let fileInputEl = $state<HTMLInputElement | null>(null);

  const livePreviewPriority = $derived(
    reportPageState.previewResult
      ? computePreviewPriority(reportPageState.previewResult, reportPageState.trafficLevel)
      : null,
  );

  const SUPPORTED_IMAGE_TYPES = new Set([
    'image/jpeg',
    'image/png',
    'image/webp',
    'image/bmp',
    'image/gif',
  ]);
  const SUPPORTED_IMAGE_EXT = /\.(jpe?g|png|webp|bmp|gif)$/i;

  function isSupportedImageFile(file: File | null | undefined): file is File {
    if (!file) return false;
    const mime = file.type.trim().toLowerCase();
    if (mime) {
      return SUPPORTED_IMAGE_TYPES.has(mime);
    }
    return SUPPORTED_IMAGE_EXT.test(file.name);
  }

  function normalizePastedImage(file: File): File {
    if (file.name && file.name.trim()) return file;
    const mime = file.type.trim().toLowerCase();
    const ext =
      mime === 'image/jpeg'
        ? 'jpg'
        : mime === 'image/webp'
          ? 'webp'
          : mime === 'image/gif'
            ? 'gif'
            : mime === 'image/bmp'
              ? 'bmp'
              : 'png';
    return new File([file], `pasted-image-${Date.now()}.${ext}`, {
      type: mime || 'image/png',
    });
  }

  function handleFileChange(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    if (!isSupportedImageFile(file)) {
      input.value = '';
      return;
    }
    reportPageState.setPhotoFile(file);
  }

  function handleDrop(event: DragEvent) {
    event.preventDefault();
    dragActive = false;
    if (reportPageState.submittedReport) return;
    const files = event.dataTransfer?.files;
    if (!files || files.length === 0) return;
    const imageFile = Array.from(files).find((f) => isSupportedImageFile(f));
    if (imageFile) {
      reportPageState.setPhotoFile(imageFile);
    }
  }

  function handlePaste(event: ClipboardEvent) {
    if (reportPageState.submittedReport) return;
    const clipboard = event.clipboardData;
    if (!clipboard) return;

    let imageFile: File | null = null;
    if (clipboard.items && clipboard.items.length > 0) {
      for (const item of Array.from(clipboard.items)) {
        if (item.kind === 'file') {
          const candidate = item.getAsFile();
          if (isSupportedImageFile(candidate)) {
            imageFile = candidate;
            break;
          }
        }
      }
    }

    if (!imageFile && clipboard.files && clipboard.files.length > 0) {
      imageFile = Array.from(clipboard.files).find((f) => isSupportedImageFile(f)) ?? null;
    }

    if (!imageFile) return;
    event.preventDefault();
    reportPageState.setPhotoFile(normalizePastedImage(imageFile));
  }

  async function handleSubmit(event: SubmitEvent) {
    event.preventDefault();
    reportPageState.submitError = null;

    if (!reportPageState.selectedFile) {
      reportPageState.submitError = 'Unggah atau pilih foto kerusakan jalan terlebih dahulu.';
      return;
    }
    if (!reportPageState.address.trim()) {
      reportPageState.submitError = 'Alamat / nama jalan wajib diisi.';
      return;
    }

    reportPageState.submitting = true;
    try {
      const created = await createReport({
        image: reportPageState.selectedFile,
        latitude: reportPageState.latitude,
        longitude: reportPageState.longitude,
        address: reportPageState.address.trim(),
        trafficLevel: reportPageState.trafficLevel,
        reporterName: reportPageState.reporterName,
        detections: reportPageState.previewResult?.detections,
      });
      reportPageState.submittedReport = created;
      reportPageState.copiedCode = false;
      dashboardPageState.markDirty();
    } catch (err) {
      reportPageState.submitError =
        err instanceof ApiError
          ? err.detail
          : 'Gagal mengirim laporan ke server.';
    } finally {
      reportPageState.submitting = false;
    }
  }

  async function copyTrackingCode() {
    if (!reportPageState.submittedReport) return;
    const code = reportPageState.submittedReport.tracking_code;
    try {
      await navigator.clipboard.writeText(code);
      reportPageState.copiedCode = true;
      window.setTimeout(() => (reportPageState.copiedCode = false), 2500);
    } catch {
      try {
        const temp = document.createElement('textarea');
        temp.value = code;
        temp.style.position = 'fixed';
        temp.style.opacity = '0';
        document.body.appendChild(temp);
        temp.select();
        const copied = document.execCommand('copy');
        document.body.removeChild(temp);
        reportPageState.copiedCode = copied;
        if (copied) {
          window.setTimeout(() => (reportPageState.copiedCode = false), 2500);
        }
      } catch {
        reportPageState.copiedCode = false;
      }
    }
  }

  function handlePopupOk() {
    reportPageState.resetAll();
    if (fileInputEl) {
      fileInputEl.value = '';
    }
  }
</script>

<svelte:window onpaste={handlePaste} />

<section class="space-y-6">
  <div class="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
    <h1 class="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
      Lapor Kerusakan Jalan
    </h1>
  </div>

  {#if !reportPageState.submittedReport}
    <form onsubmit={handleSubmit} class="grid gap-6 lg:grid-cols-12">
      <!-- Left Column: Photo Upload & AI Detection Preview -->
      <div class="space-y-5 lg:col-span-6">
        <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-base font-bold text-slate-900">1. Foto Jalan &amp; Pratinjau AI</h2>
          </div>

          <div
            role="region"
            aria-label="Area unggah foto jalan"
            ondragover={(e) => {
              e.preventDefault();
              dragActive = true;
            }}
            ondragleave={() => (dragActive = false)}
            ondrop={handleDrop}
            class="mt-3 rounded-xl border-2 border-dashed p-5 text-center transition {dragActive
              ? 'border-amber-500 bg-amber-50'
              : 'border-slate-300 bg-slate-50/70 hover:border-slate-400'}"
          >
            <input
              bind:this={fileInputEl}
              id="photo-upload-input"
              type="file"
              accept="image/jpeg,image/png,image/webp,image/bmp,image/gif"
              onchange={handleFileChange}
              class="sr-only"
            />
            <p class="text-sm font-medium text-slate-700">
              Seret &amp; lepas, tempel (Ctrl+V), atau pilih foto kerusakan jalan
            </p>
            <label
              for="photo-upload-input"
              class="mt-2 inline-flex cursor-pointer items-center rounded-lg bg-amber-500 px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-amber-400"
            >
              Pilih File Foto (JPG/PNG)
            </label>
            <p class="mt-2 text-xs text-slate-500">
              {reportPageState.selectedFile
                ? `Terpilih: ${reportPageState.selectedFile.name} (${Math.round(reportPageState.selectedFile.size / 1024)} KB)`
                : 'Maksimal 10 MB'}
            </p>
          </div>

          {#if reportPageState.previewLoading}
            <div class="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">
              Menjalankan deteksi kerusakan jalan...
            </div>
          {:else if reportPageState.previewError}
            <div class="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              {reportPageState.previewError}
            </div>
          {:else if reportPageState.previewObjectUrl && reportPageState.previewResult}
            <div class="mt-4 space-y-4">
              <BBoxCanvas
                imageSrc={reportPageState.previewObjectUrl}
                detections={reportPageState.previewResult.detections}
              />

              <div class="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div>
                  <div class="text-xs text-slate-500">Tingkat Keparahan AI</div>
                  <div class="mt-1">
                    <span class="inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold {SEVERITY_INFO[reportPageState.previewResult.suggested_severity].badgeClass}">
                      {SEVERITY_INFO[reportPageState.previewResult.suggested_severity].labelId}
                    </span>
                  </div>
                </div>
                <div>
                  <div class="text-xs text-slate-500">Estimasi Prioritas Awal</div>
                  <div class="mt-1">
                    <PriorityBadge
                      tier={livePreviewPriority?.tier ?? reportPageState.previewResult.preview_priority_tier}
                      score={livePreviewPriority?.score ?? reportPageState.previewResult.preview_priority_score}
                      size="sm"
                    />
                  </div>
                </div>
              </div>

              <div class="space-y-1.5">
                <div class="text-xs font-semibold text-slate-600">
                  Hasil Deteksi ({reportPageState.previewResult.detections.length} kotak)
                </div>
                {#each reportPageState.previewResult.detections as det, i}
                  {@const meta = DAMAGE_CLASS_INFO[det.damage_class]}
                  <div class="flex items-center justify-between rounded-lg border px-3 py-2 text-xs {meta.bgClass} {meta.borderClass}">
                    <div class="font-semibold {meta.textClass}">
                      #{i + 1} · {det.damage_class} ({meta.labelId})
                    </div>
                    <div class="font-mono text-slate-700">
                      Keyakinan {(det.confidence * 100).toFixed(0)}%
                    </div>
                  </div>
                {/each}
              </div>
            </div>
          {/if}

          <p class="mt-4 rounded-lg bg-slate-100 px-3 py-2 text-xs text-slate-600">
            Catatan: Hasil deteksi AI bersifat pendukung keputusan dan akan diverifikasi lebih lanjut oleh petugas lapangan.
          </p>
        </div>
      </div>

      <!-- Right Column: Location, Traffic & Reporter Info -->
      <div class="space-y-5 lg:col-span-6">
        {#if !reportPageState.selectedFile}
          <div
            aria-disabled="true"
            class="rounded-2xl border border-slate-200 bg-slate-100/90 p-5 text-slate-500 shadow-xs"
          >
            <div class="flex items-center justify-between gap-2">
              <h2 class="text-base font-bold text-slate-500">2. Lokasi &amp; Kondisi Lalu Lintas</h2>
              <span class="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-slate-200/80 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600">
                <svg class="h-3 w-3" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
                  />
                </svg>
                Terkunci
              </span>
            </div>
            <div class="mt-4 flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50/70 px-4 py-10 text-center">
              <svg class="h-8 w-8 text-slate-400" fill="none" stroke="currentColor" stroke-width="1.75" viewBox="0 0 24 24">
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
                />
              </svg>
              <p class="mt-3 max-w-sm text-sm font-medium text-slate-600">
                Unggah foto kerusakan jalan terlebih dahulu untuk membuka pengisian lokasi, alamat, dan kepadatan lalu lintas.
              </p>
            </div>
          </div>
        {:else}
          <div class="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 class="text-base font-bold text-slate-900">2. Lokasi &amp; Kondisi Lalu Lintas</h2>

            <MapPicker
              latitude={reportPageState.latitude}
              longitude={reportPageState.longitude}
              onChange={(lat, lng) => reportPageState.setMapPosition(lat, lng)}
            />

            <label class="block">
              <span class="mb-1 flex items-center justify-between gap-2 text-xs font-semibold text-slate-700">
                <span>Alamat / Nama Ruas Jalan <span class="text-red-600">*</span></span>
                {#if reportPageState.addressLoading}
                  <span class="text-[11px] font-normal text-slate-500">Mencari alamat...</span>
                {/if}
              </span>
              <input
                type="text"
                value={reportPageState.address}
                oninput={(e) =>
                  reportPageState.setAddressManually((e.currentTarget as HTMLInputElement).value)}
                required
                placeholder="Contoh: Jl. Jenderal Sudirman Km 4, Jakarta Selatan"
                class="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
              />
            </label>

            <div>
              <span class="mb-2 block text-xs font-semibold text-slate-700">
                Kepadatan Lalu Lintas
              </span>
              <div class="grid gap-2 sm:grid-cols-3">
                {#each (['rendah', 'sedang', 'tinggi'] as TrafficLevel[]) as level}
                  {@const info = TRAFFIC_INFO[level]}
                  {@const active = reportPageState.trafficLevel === level}
                  <button
                    type="button"
                    onclick={() => reportPageState.setTrafficLevel(level)}
                    class="rounded-xl border p-3 text-left transition {active
                      ? 'border-amber-500 bg-amber-50 ring-1 ring-amber-500'
                      : 'border-slate-200 bg-white hover:bg-slate-50'}"
                  >
                    <div class="text-sm font-bold text-slate-900">{info.labelId}</div>
                    <div class="mt-0.5 text-[11px] text-slate-600">{info.description}</div>
                  </button>
                {/each}
              </div>
            </div>

            <label class="block">
              <span class="mb-1 block text-xs font-semibold text-slate-700">
                Nama / Kontak Pelapor (Opsional)
              </span>
              <input
                type="text"
                bind:value={reportPageState.reporterName}
                placeholder="Contoh: Budi Santoso"
                class="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
              />
            </label>

            {#if reportPageState.submitError}
              <div class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                {reportPageState.submitError}
              </div>
            {/if}

            <button
              type="submit"
              disabled={reportPageState.submitting || reportPageState.previewLoading}
              class="w-full rounded-xl bg-slate-900 px-5 py-3 text-sm font-bold text-white shadow-xs transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {reportPageState.submitting ? 'Mengirim Laporan...' : 'Kirim Laporan Kerusakan Jalan'}
            </button>
          </div>
        {/if}
      </div>
    </form>
  {/if}
</section>

{#if reportPageState.submittedReport}
  {@const submitted = reportPageState.submittedReport}
  <div
    class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-[2px]"
    role="dialog"
    aria-modal="true"
    aria-labelledby="report-sent-title"
  >
    <div class="w-full max-w-md space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
      <div class="space-y-2 text-center">
        <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
          <svg class="h-6 w-6" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
          </svg>
        </div>
        <h2 id="report-sent-title" class="text-xl font-bold text-slate-900">
          Laporan Berhasil Dikirim
        </h2>
        <div class="inline-flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2">
          <span class="font-mono text-base font-bold text-emerald-900">{submitted.tracking_code}</span>
          <button
            type="button"
            onclick={copyTrackingCode}
            aria-label={reportPageState.copiedCode ? 'Kode tersalin' : 'Salin kode pelacakan'}
            title={reportPageState.copiedCode ? 'Kode tersalin' : 'Salin kode pelacakan'}
            class="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-emerald-300 bg-white transition hover:bg-emerald-50 {reportPageState.copiedCode
              ? 'text-emerald-600'
              : 'text-emerald-800'}"
          >
            {#if reportPageState.copiedCode}
              <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
              </svg>
            {:else}
              <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                <path stroke-linecap="round" stroke-linejoin="round" d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1" />
              </svg>
            {/if}
          </button>
        </div>
      </div>

      <div class="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
        <div class="col-span-2">
          <div class="text-slate-500">Lokasi</div>
          <div class="mt-0.5 font-semibold text-slate-900">{submitted.address}</div>
        </div>
        <div>
          <div class="text-slate-500">Jumlah Deteksi</div>
          <div class="mt-0.5 font-semibold text-slate-900">
            {submitted.detections.length} titik kerusakan
          </div>
        </div>
        <div>
          <div class="text-slate-500">Tingkat Keparahan AI</div>
          <div class="mt-1">
            <span class="inline-flex rounded-full border px-2 py-0.5 font-semibold {SEVERITY_INFO[submitted.ai_severity].badgeClass}">
              {SEVERITY_INFO[submitted.ai_severity].labelId}
            </span>
          </div>
        </div>
        <div class="col-span-2">
          <div class="text-slate-500">Estimasi Prioritas Awal</div>
          <div class="mt-1">
            <PriorityBadge tier={submitted.priority_tier} score={submitted.priority_score} size="sm" />
          </div>
        </div>
      </div>

      <button
        type="button"
        onclick={handlePopupOk}
        class="w-full rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-bold text-white transition hover:bg-slate-800"
      >
        Ok
      </button>
    </div>
  </div>
{/if}
