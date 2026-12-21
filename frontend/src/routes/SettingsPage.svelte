<script lang="ts">
  import { onMount } from 'svelte';
  import {
    ApiError,
    getPrioritySettings,
    listReports,
    updatePrioritySettings,
  } from '../lib/api';
  import OfficerSubnav from '../lib/components/OfficerSubnav.svelte';
  import PriorityBadge from '../lib/components/PriorityBadge.svelte';
  import { router } from '../lib/router.svelte';
  import {
    DAMAGE_CLASS_INFO,
    STATUS_INFO,
    TRAFFIC_INFO,
    type DamageClass,
    type PriorityConfigOut,
    type PriorityTier,
    type ReportStatus,
    type ReportSummaryOut,
  } from '../lib/types';

  const SEVERITY_SCORES: Record<string, number> = {
    rendah: 0.35,
    sedang: 0.68,
    berat: 1.0,
  };

  const TRAFFIC_SCORES: Record<string, number> = {
    rendah: 0.3,
    sedang: 0.65,
    tinggi: 1.0,
  };

  const DAMAGE_BASE_WEIGHTS: Record<string, number> = {
    D40: 0.68,
    D20: 0.54,
    D10: 0.38,
    D00: 0.3,
  };

  let savedConfig = $state<PriorityConfigOut | null>(null);
  let activeReports = $state<ReportSummaryOut[]>([]);
  let loading = $state(true);
  let errorMsg = $state<string | null>(null);

  let pctSeverity = $state(50);
  let pctTraffic = $state(30);
  let pctAge = $state(20);
  let ageCapDays = $state(30);

  let saving = $state(false);
  let saveError = $state<string | null>(null);
  let saveSuccess = $state<string | null>(null);

  function syncFromConfig(cfg: PriorityConfigOut) {
    const s = Math.round(cfg.weight_severity * 100);
    const t = Math.round(cfg.weight_traffic * 100);
    const a = Math.max(0, 100 - s - t);
    pctSeverity = s;
    pctTraffic = t;
    pctAge = a;
    ageCapDays = cfg.age_cap_days;
  }

  async function loadData() {
    loading = true;
    errorMsg = null;
    try {
      const [cfgRes, reportsRes] = await Promise.all([
        getPrioritySettings(),
        listReports({ status: 'active', sort_by: 'priority_score', order: 'desc' }),
      ]);
      savedConfig = cfgRes;
      activeReports = reportsRes;
      syncFromConfig(cfgRes);
    } catch (err) {
      errorMsg =
        err instanceof ApiError
          ? err.detail
          : 'Gagal memuat konfigurasi bobot prioritas.';
    } finally {
      loading = false;
    }
  }

  onMount(loadData);

  function setWeightPct(key: 'severity' | 'traffic' | 'age', rawValue: number) {
    const nextVal = Math.max(0, Math.min(100, Math.round(rawValue)));
    const remainder = 100 - nextVal;

    const current = {
      severity: pctSeverity,
      traffic: pctTraffic,
      age: pctAge,
    };

    const otherKeys = (['severity', 'traffic', 'age'] as const).filter((k) => k !== key);
    const [k1, k2] = otherKeys;
    const v1 = current[k1];
    const v2 = current[k2];

    let new1: number;
    let new2: number;
    if (v1 + v2 === 0) {
      new1 = Math.floor(remainder / 2);
      new2 = remainder - new1;
    } else {
      new1 = Math.round((v1 / (v1 + v2)) * remainder);
      new2 = remainder - new1;
    }

    current[key] = nextVal;
    current[k1] = new1;
    current[k2] = new2;

    pctSeverity = current.severity;
    pctTraffic = current.traffic;
    pctAge = current.age;
  }

  function applyPreset(s: number, t: number, a: number) {
    pctSeverity = s;
    pctTraffic = t;
    pctAge = a;
  }

  function tierForScore(score: number): PriorityTier {
    if (score >= 75) return 'kritis';
    if (score >= 55) return 'tinggi';
    if (score >= 35) return 'sedang';
    return 'rendah';
  }

  function estimateSeverityFactor(report: ReportSummaryOut): number {
    if (report.verified_severity && report.verified_severity in SEVERITY_SCORES) {
      return SEVERITY_SCORES[report.verified_severity];
    }

    if (savedConfig && savedConfig.weight_severity >= 0.01) {
      const tFactor = TRAFFIC_SCORES[report.traffic_level] ?? 0.65;
      const savedAgeFactor = Math.min(
        1,
        report.days_elapsed / Math.max(1, savedConfig.age_cap_days),
      );
      const solved =
        (report.priority_score / 100 -
          savedConfig.weight_traffic * tFactor -
          savedConfig.weight_age * savedAgeFactor) /
        savedConfig.weight_severity;
      if (Number.isFinite(solved)) {
        return Math.max(0, Math.min(1, solved));
      }
    }

    if (report.damage_classes.length === 0) return 0.2;
    const maxBase = Math.max(
      ...report.damage_classes.map((cls) => DAMAGE_BASE_WEIGHTS[cls] ?? 0.5),
    );
    const countBonus = Math.min(0.12, 0.04 * Math.max(0, report.detection_count - 1));
    return Math.min(1, maxBase + countBonus);
  }

  const simulatedRows = $derived.by(() => {
    const wS = pctSeverity / 100;
    const wT = pctTraffic / 100;
    const wA = pctAge / 100;
    const cap = Math.max(1, Math.min(365, Math.round(ageCapDays || 30)));

    const computed = activeReports.map((report, idx) => {
      const savedRank = idx + 1;
      const sFactor = estimateSeverityFactor(report);
      const tFactor = TRAFFIC_SCORES[report.traffic_level] ?? 0.65;
      const aFactor = Math.min(1, report.days_elapsed / cap);

      const rawScore = 100 * (wS * sFactor + wT * tFactor + wA * aFactor);
      const simScore = Number(Math.max(0, Math.min(100, rawScore)).toFixed(2));
      const simTier = tierForScore(simScore);

      return {
        report,
        savedRank,
        simScore,
        simTier,
        scoreDelta: Number((simScore - report.priority_score).toFixed(1)),
      };
    });

    computed.sort((a, b) => {
      if (b.simScore !== a.simScore) return b.simScore - a.simScore;
      const dateCmp = b.report.created_at.localeCompare(a.report.created_at);
      if (dateCmp !== 0) return dateCmp;
      return b.report.id - a.report.id;
    });

    return computed.map((item, idx) => {
      const newRank = idx + 1;
      return {
        ...item,
        newRank,
        rankDelta: item.savedRank - newRank,
      };
    });
  });

  const hasChanges = $derived.by(() => {
    if (!savedConfig) return false;
    const savedS = Math.round(savedConfig.weight_severity * 100);
    const savedT = Math.round(savedConfig.weight_traffic * 100);
    const savedA = Math.max(0, 100 - savedS - savedT);
    return (
      pctSeverity !== savedS ||
      pctTraffic !== savedT ||
      pctAge !== savedA ||
      Math.round(ageCapDays) !== savedConfig.age_cap_days
    );
  });

  async function handleSave(event: SubmitEvent) {
    event.preventDefault();
    saveError = null;
    saveSuccess = null;
    saving = true;

    const clampedCap = Math.max(1, Math.min(365, Math.round(ageCapDays || 30)));
    ageCapDays = clampedCap;

    try {
      const res = await updatePrioritySettings({
        weight_severity: Number((pctSeverity / 100).toFixed(4)),
        weight_traffic: Number((pctTraffic / 100).toFixed(4)),
        weight_age: Number((pctAge / 100).toFixed(4)),
        age_cap_days: clampedCap,
      });
      savedConfig = res.config;
      syncFromConfig(res.config);
      activeReports = await listReports({
        status: 'active',
        sort_by: 'priority_score',
        order: 'desc',
      });
      saveSuccess = `Bobot prioritas diperbarui dan ${res.recalculated_count} laporan aktif telah dihitung ulang.`;
    } catch (err) {
      saveError =
        err instanceof ApiError
          ? err.detail
          : 'Gagal menyimpan konfigurasi bobot prioritas.';
    } finally {
      saving = false;
    }
  }

  function resetToSaved() {
    if (savedConfig) {
      syncFromConfig(savedConfig);
      saveError = null;
      saveSuccess = null;
    }
  }
</script>

<section class="space-y-6">
  <OfficerSubnav />

  <div>
    <h1 class="text-2xl font-bold tracking-tight text-slate-900">
      Kalibrasi Bobot Prioritas Pemeliharaan
    </h1>
    <p class="mt-1 text-sm text-slate-600">
      Sesuaikan bobot Keparahan (<em>S</em>), Kepadatan Lalu Lintas (<em>T</em>), dan Umur Laporan (<em>A</em>) untuk melihat simulasi perubahan peringkat laporan aktif secara langsung sebelum disimpan.
    </p>
  </div>

  {#if errorMsg}
    <div class="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      {errorMsg}
    </div>
  {/if}

  {#if loading}
    <div class="rounded-2xl border border-slate-200 bg-white p-8 text-sm text-slate-500">
      Memuat konfigurasi dan daftar laporan aktif...
    </div>
  {:else}
    <div class="grid gap-6 lg:grid-cols-12">
      <!-- Left: Sliders & Formula Form -->
      <form
        onsubmit={handleSave}
        class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-5 lg:col-span-5"
      >
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-base font-bold text-slate-900">Parameter Pembobotan</h2>
          <span class="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 font-mono text-xs font-bold text-emerald-800">
            Total: {pctSeverity + pctTraffic + pctAge}%
          </span>
        </div>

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

        <!-- Slider 1: Severity -->
        <div class="space-y-1.5">
          <div class="flex items-center justify-between text-xs">
            <span class="font-semibold text-slate-800">Bobot Keparahan Kerusakan (w_S)</span>
            <span class="font-mono font-bold text-red-700">{pctSeverity}% ({(pctSeverity / 100).toFixed(2)})</span>
          </div>
          <input
            type="range"
            min="0"
            max="100"
            step="1"
            value={pctSeverity}
            oninput={(e) => setWeightPct('severity', Number((e.currentTarget as HTMLInputElement).value))}
            class="w-full accent-red-600"
          />
          <p class="text-[11px] text-slate-500">
            Mengukur tingkat keparahan lubang/retak dari verifikasi petugas atau deteksi AI.
          </p>
        </div>

        <!-- Slider 2: Traffic -->
        <div class="space-y-1.5">
          <div class="flex items-center justify-between text-xs">
            <span class="font-semibold text-slate-800">Bobot Lalu Lintas (w_T)</span>
            <span class="font-mono font-bold text-amber-700">{pctTraffic}% ({(pctTraffic / 100).toFixed(2)})</span>
          </div>
          <input
            type="range"
            min="0"
            max="100"
            step="1"
            value={pctTraffic}
            oninput={(e) => setWeightPct('traffic', Number((e.currentTarget as HTMLInputElement).value))}
            class="w-full accent-amber-500"
          />
          <p class="text-[11px] text-slate-500">
            Memprioritaskan jalan arteri utama dibanding jalan lingkungan bervolume rendah.
          </p>
        </div>

        <!-- Slider 3: Age -->
        <div class="space-y-1.5">
          <div class="flex items-center justify-between text-xs">
            <span class="font-semibold text-slate-800">Bobot Umur Laporan (w_A)</span>
            <span class="font-mono font-bold text-indigo-700">{pctAge}% ({(pctAge / 100).toFixed(2)})</span>
          </div>
          <input
            type="range"
            min="0"
            max="100"
            step="1"
            value={pctAge}
            oninput={(e) => setWeightPct('age', Number((e.currentTarget as HTMLInputElement).value))}
            class="w-full accent-indigo-600"
          />
          <p class="text-[11px] text-slate-500">
            Mencegah laporan lama terbengkalai dengan menaikkan skor seiring waktu tunggu.
          </p>
        </div>

        <!-- Age Cap Days -->
        <div class="border-t border-slate-100 pt-4 space-y-2">
          <div class="flex items-center justify-between text-xs">
            <span class="font-semibold text-slate-800">Batas Maksimal Umur Laporan (hari)</span>
            <input
              type="number"
              min="1"
              max="365"
              bind:value={ageCapDays}
              class="w-20 rounded-lg border border-slate-300 px-2 py-1 text-right font-mono text-xs font-bold text-slate-900 focus:border-amber-500 focus:outline-none"
            />
          </div>
          <input
            type="range"
            min="7"
            max="90"
            step="1"
            value={Math.min(90, Math.max(7, ageCapDays))}
            oninput={(e) => (ageCapDays = Number((e.currentTarget as HTMLInputElement).value))}
            class="w-full accent-slate-800"
          />
          <p class="text-[11px] text-slate-500">
            Faktor umur (<em>A</em>) mencapai 100% saat laporan belum tertangani selama {ageCapDays} hari.
          </p>
        </div>

        <!-- Quick Presets -->
        <div class="border-t border-slate-100 pt-4 space-y-2">
          <div class="text-xs font-semibold text-slate-700">Preset Kalibrasi Cepat:</div>
          <div class="grid grid-cols-2 gap-2">
            <button
              type="button"
              onclick={() => applyPreset(50, 30, 20)}
              class="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-left text-[11px] font-semibold text-slate-700 hover:border-amber-300 hover:bg-amber-50"
            >
              Standar Proposal (50/30/20)
            </button>
            <button
              type="button"
              onclick={() => applyPreset(65, 25, 10)}
              class="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-left text-[11px] font-semibold text-slate-700 hover:border-amber-300 hover:bg-amber-50"
            >
              Fokus Keparahan (65/25/10)
            </button>
            <button
              type="button"
              onclick={() => applyPreset(35, 50, 15)}
              class="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-left text-[11px] font-semibold text-slate-700 hover:border-amber-300 hover:bg-amber-50"
            >
              Fokus Jalan Arteri (35/50/15)
            </button>
            <button
              type="button"
              onclick={() => applyPreset(35, 25, 40)}
              class="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-left text-[11px] font-semibold text-slate-700 hover:border-amber-300 hover:bg-amber-50"
            >
              Fokus Tunggakan (35/25/40)
            </button>
          </div>
        </div>

        <!-- Formula Box -->
        <div class="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-700">
          <div class="font-semibold text-slate-900">Formula Aktif (Pratinjau):</div>
          <div class="mt-1 font-mono text-[11px] text-slate-800">
            Skor = 100 &times; ({(pctSeverity / 100).toFixed(2)}&middot;S + {(pctTraffic / 100).toFixed(2)}&middot;T + {(pctAge / 100).toFixed(2)}&middot;A)
          </div>
        </div>

        <div class="flex flex-col gap-2 sm:flex-row">
          <button
            type="button"
            onclick={resetToSaved}
            disabled={!hasChanges || saving}
            class="rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            Reset
          </button>
          <button
            type="submit"
            disabled={saving}
            class="flex-1 rounded-xl bg-amber-500 px-4 py-2.5 text-sm font-bold text-slate-950 shadow-xs transition hover:bg-amber-400 disabled:opacity-60"
          >
            {saving ? 'Menyimpan & Menghitung Ulang...' : 'Simpan Bobot & Hitung Ulang Prioritas'}
          </button>
        </div>
      </form>

      <!-- Right: Live Re-ranking Preview Table -->
      <div class="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs lg:col-span-7">
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-5 py-4">
          <div>
            <h2 class="text-base font-bold text-slate-900">
              Simulasi Perubahan Peringkat ({simulatedRows.length} Laporan Aktif)
            </h2>
            <p class="text-xs text-slate-500">
              Geser slider di sebelah kiri untuk melihat bagaimana urutan laporan berubah sebelum disimpan.
            </p>
          </div>
          {#if hasChanges}
            <span class="rounded-full border border-amber-300 bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-900">
              Mode Pratinjau (Belum Disimpan)
            </span>
          {/if}
        </div>

        {#if simulatedRows.length === 0}
          <div class="p-8 text-center text-sm text-slate-500">
            Tidak ada laporan aktif untuk disimulasikan.
          </div>
        {:else}
          <div class="overflow-x-auto">
            <table class="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead class="bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
                <tr>
                  <th class="px-4 py-3">Peringkat</th>
                  <th class="px-4 py-3">Laporan</th>
                  <th class="px-4 py-3">Faktor</th>
                  <th class="px-4 py-3">Skor Tersimpan</th>
                  <th class="px-4 py-3">Skor Simulasi</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                {#each simulatedRows as item}
                  {@const r = item.report}
                  {@const sMeta = STATUS_INFO[r.status as ReportStatus] ?? STATUS_INFO.pending_verification}
                  <tr class="hover:bg-slate-50/80">
                    <td class="whitespace-nowrap px-4 py-3">
                      <div class="flex items-center gap-1.5">
                        <span class="font-mono text-sm font-bold text-slate-900">#{item.newRank}</span>
                        {#if item.rankDelta > 0}
                          <span class="rounded bg-emerald-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-emerald-800">
                            &uarr;+{item.rankDelta}
                          </span>
                        {:else if item.rankDelta < 0}
                          <span class="rounded bg-red-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-red-700">
                            &darr;{item.rankDelta}
                          </span>
                        {:else}
                          <span class="font-mono text-[10px] text-slate-400">&mdash;</span>
                        {/if}
                      </div>
                    </td>

                    <td class="px-4 py-3">
                      <button
                        type="button"
                        onclick={() => router.navigate(`/dashboard/laporan/${r.id}`)}
                        class="font-mono font-bold text-slate-900 underline decoration-slate-300 underline-offset-2 hover:text-amber-700"
                      >
                        {r.tracking_code}
                      </button>
                      <div class="max-w-[200px] truncate text-[11px] text-slate-600" title={r.address}>
                        {r.address}
                      </div>
                      <div class="mt-1 flex flex-wrap gap-1">
                        <span class="rounded-full border px-1.5 py-0.2 text-[10px] font-medium {sMeta.badgeClass}">
                          {sMeta.labelId}
                        </span>
                        {#each r.damage_classes as cls}
                          {@const dMeta = DAMAGE_CLASS_INFO[cls as DamageClass]}
                          <span class="rounded border px-1 py-0.2 text-[10px] font-semibold {dMeta.bgClass} {dMeta.textClass} {dMeta.borderClass}">
                            {cls}
                          </span>
                        {/each}
                      </div>
                    </td>

                    <td class="whitespace-nowrap px-4 py-3 text-[11px] text-slate-600">
                      <div>Lalin: <strong>{TRAFFIC_INFO[r.traffic_level]?.labelId ?? r.traffic_level}</strong></div>
                      <div>Umur: <strong>{r.days_elapsed} hari</strong></div>
                    </td>

                    <td class="whitespace-nowrap px-4 py-3">
                      <PriorityBadge tier={r.priority_tier} score={r.priority_score} size="sm" />
                    </td>

                    <td class="whitespace-nowrap px-4 py-3">
                      <div class="flex items-center gap-1.5">
                        <PriorityBadge tier={item.simTier} score={item.simScore} size="sm" />
                        {#if item.scoreDelta !== 0}
                          <span class="font-mono text-[11px] font-semibold {item.scoreDelta > 0
                            ? 'text-emerald-700'
                            : 'text-red-700'}">
                            {item.scoreDelta > 0 ? `+${item.scoreDelta.toFixed(1)}` : item.scoreDelta.toFixed(1)}
                          </span>
                        {/if}
                      </div>
                    </td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {/if}
      </div>
    </div>
  {/if}
</section>
