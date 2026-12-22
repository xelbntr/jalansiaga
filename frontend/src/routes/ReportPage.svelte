<script lang="ts">
  import { onDestroy } from 'svelte';
  import { ApiError, createReport, detectPreview } from '../lib/api';
  import BBoxCanvas from '../lib/components/BBoxCanvas.svelte';
  import MapPicker from '../lib/components/MapPicker.svelte';
  import PriorityBadge from '../lib/components/PriorityBadge.svelte';
  import { router } from '../lib/router.svelte';
  import { generateSampleRoadFile, SAMPLE_PRESETS, type SamplePresetId } from '../lib/sampleImages';
  import {
    DAMAGE_CLASS_INFO,
    PRESET_LOCATIONS,
    SEVERITY_INFO,
    TRAFFIC_INFO,
    type DetectPreviewResponse,
    type ReportDetailOut,
    type TrafficLevel,
  } from '../lib/types';

  let selectedFile = $state<File | null>(null);
  let previewObjectUrl = $state<string | null>(null);
  let previewLoading = $state(false);
  let previewError = $state<string | null>(null);
  let previewResult = $state<DetectPreviewResponse | null>(null);

  let latitude = $state(PRESET_LOCATIONS[0].latitude);
  let longitude = $state(PRESET_LOCATIONS[0].longitude);
  let address = $state(PRESET_LOCATIONS[0].address);
  let trafficLevel = $state<TrafficLevel>('sedang');
  let reporterName = $state('');

  let dragActive = $state(false);
  let submitting = $state(false);
  let submitError = $state<string | null>(null);
  let submittedReport = $state<ReportDetailOut | null>(null);
  let copiedCode = $state(false);
  let fileInputEl = $state<HTMLInputElement | null>(null);

  onDestroy(() => {
    if (previewObjectUrl) URL.revokeObjectURL(previewObjectUrl);
  });

  async function runPreview(file: File, traffic: TrafficLevel) {
    previewLoading = true;
    previewError = null;
    try {
      previewResult = await detectPreview(file, traffic);
    } catch (err) {
      previewResult = null;
      previewError =
        err instanceof ApiError
          ? err.detail
          : 'Gagal menghubungi backend untuk deteksi AI.';
    } finally {
      previewLoading = false;
    }
  }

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

  function setPhotoFile(file: File) {
    if (!isSupportedImageFile(file)) return;
    if (previewObjectUrl) URL.revokeObjectURL(previewObjectUrl);
    selectedFile = file;
    previewObjectUrl = URL.createObjectURL(file);
    submittedReport = null;
    submitError = null;
    runPreview(file, trafficLevel);
  }

  function handleFileChange(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    if (!isSupportedImageFile(file)) {
      input.value = '';
      return;
    }
    setPhotoFile(file);
  }

  function handleDrop(event: DragEvent) {
    event.preventDefault();
    dragActive = false;
    const files = event.dataTransfer?.files;
    if (!files || files.length === 0) return;
    const imageFile = Array.from(files).find((f) => isSupportedImageFile(f));
    if (imageFile) {
      setPhotoFile(imageFile);
    }
  }

  function handlePaste(event: ClipboardEvent) {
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
    setPhotoFile(normalizePastedImage(imageFile));
  }

  async function handleSamplePreset(presetId: SamplePresetId) {
    const file = await generateSampleRoadFile(presetId);
    setPhotoFile(file);
  }

  function handleTrafficSelect(level: TrafficLevel) {
    trafficLevel = level;
    if (selectedFile) {
      runPreview(selectedFile, level);
    }
  }

  function handleMapChange(lat: number, lng: number, suggestedAddress?: string) {
    latitude = lat;
    longitude = lng;
    if (suggestedAddress) {
      address = suggestedAddress;
    }
  }

  async function handleSubmit(event: SubmitEvent) {
    event.preventDefault();
    submitError = null;

    if (!selectedFile) {
      submitError = 'Unggah atau pilih foto kerusakan jalan terlebih dahulu.';
      return;
    }
    if (!address.trim()) {
      submitError = 'Alamat / nama jalan wajib diisi.';
      return;
    }

    submitting = true;
    try {
      const created = await createReport({
        image: selectedFile,
        latitude,
        longitude,
        address: address.trim(),
        trafficLevel,
        reporterName,
        detections: previewResult?.detections,
      });
      submittedReport = created;
      copiedCode = false;
    } catch (err) {
      submitError =
        err instanceof ApiError
          ? err.detail
          : 'Gagal mengirim laporan ke server.';
    } finally {
      submitting = false;
    }
  }

  async function copyTrackingCode() {
    if (!submittedReport) return;
    try {
      await navigator.clipboard.writeText(submittedReport.tracking_code);
      copiedCode = true;
      window.setTimeout(() => (copiedCode = false), 2500);
    } catch {
      copiedCode = false;
    }
  }

  function resetForm() {
    if (previewObjectUrl) URL.revokeObjectURL(previewObjectUrl);
    selectedFile = null;
    previewObjectUrl = null;
    previewResult = null;
    previewError = null;
    submittedReport = null;
    submitError = null;
    reporterName = '';
    if (fileInputEl) fileInputEl.value = '';
  }
</script>

<svelte:window onpaste={handlePaste} />

<section class="space-y-6">
  <div class="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
    <div>
      <h1 class="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
        Lapor Kerusakan Jalan
      </h1>
      <p class="mt-1 max-w-2xl text-sm text-slate-600">
        Unggah foto permukaan jalan untuk mendeteksi lubang atau retakan secara otomatis, lalu tandai lokasi agar petugas dapat memprioritaskan pemeliharaan preventif.
      </p>
    </div>
  </div>

  {#if submittedReport}
    <div class="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-6 shadow-xs">
      <div class="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <span class="inline-flex items-center rounded-full bg-emerald-600 px-3 py-0.5 text-xs font-semibold text-white">
            Laporan Berhasil Dikirim
          </span>
          <h2 class="mt-2 text-xl font-bold text-slate-900">
            Kode Pelacakan Anda:
            <span class="ml-1 font-mono text-emerald-800">{submittedReport.tracking_code}</span>
          </h2>
          <p class="mt-1 text-sm text-slate-700">
            Simpan kode ini untuk memantau proses verifikasi petugas dan jadwal perbaikan di halaman pelacakan.
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onclick={copyTrackingCode}
            class="rounded-xl border border-emerald-300 bg-white px-4 py-2 text-sm font-semibold text-emerald-800 transition hover:bg-emerald-50"
          >
            {copiedCode ? 'Tersalin!' : 'Salin Kode'}
          </button>
          <button
            type="button"
            onclick={() => router.navigate(`/lacak/${submittedReport?.tracking_code}`)}
            class="rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white transition hover:bg-emerald-800"
          >
            Lacak Laporan Ini
          </button>
          <button
            type="button"
            onclick={resetForm}
            class="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            Buat Laporan Baru
          </button>
        </div>
      </div>

      <div class="mt-5 grid gap-4 rounded-xl border border-emerald-200 bg-white p-4 sm:grid-cols-4">
        <div>
          <div class="text-xs text-slate-500">Lokasi</div>
          <div class="mt-0.5 text-sm font-semibold text-slate-900">{submittedReport.address}</div>
        </div>
        <div>
          <div class="text-xs text-slate-500">Jumlah Deteksi</div>
          <div class="mt-0.5 text-sm font-semibold text-slate-900">
            {submittedReport.detections.length} titik kerusakan
          </div>
        </div>
        <div>
          <div class="text-xs text-slate-500">Tingkat Keparahan AI</div>
          <div class="mt-1">
            <span class="inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold {SEVERITY_INFO[submittedReport.ai_severity].badgeClass}">
              {SEVERITY_INFO[submittedReport.ai_severity].labelId}
            </span>
          </div>
        </div>
        <div>
          <div class="text-xs text-slate-500">Estimasi Prioritas Awal</div>
          <div class="mt-1">
            <PriorityBadge tier={submittedReport.priority_tier} score={submittedReport.priority_score} />
          </div>
        </div>
      </div>
    </div>
  {/if}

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
            {selectedFile ? `Terpilih: ${selectedFile.name} (${Math.round(selectedFile.size / 1024)} KB)` : 'Maksimal 10 MB · Otomatis mendeteksi D00, D10, D20, D40'}
          </p>
        </div>

        <!-- Quick test sample photo presets -->
        <div class="mt-4">
          <div class="text-xs font-semibold text-slate-600">
            Uji cepat dengan foto sampel bawaan:
          </div>
          <div class="mt-2 flex flex-wrap gap-1.5">
            {#each SAMPLE_PRESETS as preset}
              <button
                type="button"
                onclick={() => handleSamplePreset(preset.id)}
                title={preset.description}
                class="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:border-amber-400 hover:bg-amber-50"
              >
                {preset.label}
              </button>
            {/each}
          </div>
        </div>

        {#if previewLoading}
          <div class="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">
            Menjalankan deteksi kerusakan jalan...
          </div>
        {:else if previewError}
          <div class="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            {previewError}
          </div>
        {:else if previewObjectUrl && previewResult}
          <div class="mt-4 space-y-4">
            <BBoxCanvas imageSrc={previewObjectUrl} detections={previewResult.detections} />

            <div class="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
              <div>
                <div class="text-xs text-slate-500">Tingkat Keparahan AI</div>
                <div class="mt-1">
                  <span class="inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold {SEVERITY_INFO[previewResult.suggested_severity].badgeClass}">
                    {SEVERITY_INFO[previewResult.suggested_severity].labelId}
                  </span>
                </div>
              </div>
              <div>
                <div class="text-xs text-slate-500">Estimasi Prioritas Awal</div>
                <div class="mt-1">
                  <PriorityBadge
                    tier={previewResult.preview_priority_tier}
                    score={previewResult.preview_priority_score}
                    size="sm"
                  />
                </div>
              </div>
            </div>

            <div class="space-y-1.5">
              <div class="text-xs font-semibold text-slate-600">
                Hasil Deteksi ({previewResult.detections.length} kotak)
              </div>
              {#each previewResult.detections as det, i}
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
      <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
        <h2 class="text-base font-bold text-slate-900">2. Lokasi &amp; Kondisi Lalu Lintas</h2>

        <MapPicker {latitude} {longitude} onChange={handleMapChange} />

        <label class="block">
          <span class="mb-1 block text-xs font-semibold text-slate-700">
            Alamat / Nama Ruas Jalan <span class="text-red-600">*</span>
          </span>
          <input
            type="text"
            bind:value={address}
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
              {@const active = trafficLevel === level}
              <button
                type="button"
                onclick={() => handleTrafficSelect(level)}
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
            bind:value={reporterName}
            placeholder="Contoh: Budi Santoso"
            class="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-amber-500 focus:outline-none"
          />
        </label>

        {#if submitError}
          <div class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {submitError}
          </div>
        {/if}

        <button
          type="submit"
          disabled={submitting || previewLoading}
          class="w-full rounded-xl bg-slate-900 px-5 py-3 text-sm font-bold text-white shadow-xs transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting ? 'Mengirim Laporan...' : 'Kirim Laporan Kerusakan Jalan'}
        </button>
      </div>
    </div>
  </form>
</section>
