<script lang="ts">
  import {
    ApiError,
    createReport,
    detectPreview,
    getHealth,
    getPrioritySettings,
    getReportDetail,
    getReportStats,
    listInspections,
    listReports,
    trackReport,
    updatePrioritySettings,
    uploadUrl,
    upsertInspection,
    verifyReport,
  } from '../lib/api';
  import { generateSampleRoadFile, makeInvalidTextFile } from '../lib/sampleImages';

  type TestStatus = 'idle' | 'running' | 'passed' | 'failed';

  interface TestRunResult {
    status: TestStatus;
    durationMs: number | null;
    summary: string;
    detail?: unknown;
  }

  interface TestCaseDef {
    id: string;
    group: string;
    name: string;
    endpoint: string;
    run: () => Promise<{ summary: string; detail?: unknown }>;
  }

  function assert(condition: unknown, message: string): asserts condition {
    if (!condition) {
      throw new Error(message);
    }
  }

  let sharedCreatedId: number | null = null;
  let sharedCreatedCode: string | null = null;
  let sharedAiDetId: number | null = null;
  let sharedInspectionId: number | null = null;

  async function ensureTestReportCreated(): Promise<{ id: number; code: string; aiDetId: number }> {
    if (sharedCreatedId && sharedCreatedCode && sharedAiDetId) {
      return { id: sharedCreatedId, code: sharedCreatedCode, aiDetId: sharedAiDetId };
    }
    const img = await generateSampleRoadFile('kerusakan-ganda');
    const created = await createReport({
      image: img,
      latitude: -6.2246,
      longitude: 106.8087,
      address: '[UJI OTOMATIS] Jl. Gatot Subroto Kav. 12, Jakarta',
      trafficLevel: 'tinggi',
      reporterName: 'Lab Uji Otomatis',
    });
    sharedCreatedId = created.id;
    sharedCreatedCode = created.tracking_code;
    sharedAiDetId = created.detections[0]?.id ?? 0;
    return { id: created.id, code: created.tracking_code, aiDetId: sharedAiDetId };
  }

  const testCases: TestCaseDef[] = [
    // Group 1: Kesehatan Sistem & Statistik
    {
      id: 'health-check',
      group: '1. Kesehatan Sistem & Statistik',
      name: 'GET /api/health — Status engine & koneksi SQLite',
      endpoint: 'GET /api/health',
      run: async () => {
        const res = await getHealth();
        assert(res.status === 'ok', `Status bukan ok: ${res.status}`);
        assert(res.database_ok === true, 'database_ok harus true');
        assert(res.report_count >= 1, 'Minimal 1 laporan sampel harus tersedia');
        return { summary: `Engine ${res.active_engine}, DB OK (${res.report_count} laporan)`, detail: res };
      },
    },
    {
      id: 'stats-check',
      group: '1. Kesehatan Sistem & Statistik',
      name: 'GET /api/reports/stats — Agregasi KPI & distribusi',
      endpoint: 'GET /api/reports/stats',
      run: async () => {
        const res = await getReportStats();
        assert(res.total_reports >= res.active_reports, 'total_reports harus >= active_reports');
        assert('D40' in res.by_damage_class, 'by_damage_class harus memuat D40');
        return {
          summary: `Total=${res.total_reports}, Aktif=${res.active_reports}, Kritis=${res.critical_count}, Terlambat=${res.overdue_inspections_count}`,
          detail: res,
        };
      },
    },

    // Group 2: Deteksi AI Preview & Validasi Upload
    {
      id: 'preview-no-persist',
      group: '2. Deteksi AI Preview & Validasi Upload',
      name: 'POST /api/detect-preview — Deteksi tanpa menyimpan ke DB',
      endpoint: 'POST /api/detect-preview',
      run: async () => {
        const before = await getHealth();
        const file = await generateSampleRoadFile('lubang-parah');
        const preview = await detectPreview(file, 'tinggi');
        const after = await getHealth();
        assert(preview.detections.length >= 1, 'Minimal 1 deteksi harus dihasilkan');
        assert(after.report_count === before.report_count, 'detect-preview tidak boleh menambah row laporan');
        return {
          summary: `${preview.detections.length} deteksi (${preview.engine}, ${preview.inference_ms} ms), skor=${preview.preview_priority_score}`,
          detail: preview,
        };
      },
    },
    {
      id: 'preview-determinism-and-traffic',
      group: '2. Deteksi AI Preview & Validasi Upload',
      name: 'POST /api/detect-preview — Deterministik & pengaruh trafik tinggi > rendah',
      endpoint: 'POST /api/detect-preview',
      run: async () => {
        const file = await generateSampleRoadFile('retak-buaya');
        const low = await detectPreview(file, 'rendah');
        const high = await detectPreview(file, 'tinggi');
        assert(
          JSON.stringify(low.detections) === JSON.stringify(high.detections),
          'MockDetector harus deterministik pada gambar yang sama',
        );
        assert(
          high.preview_priority_score > low.preview_priority_score,
          `Skor trafik tinggi (${high.preview_priority_score}) harus > rendah (${low.preview_priority_score})`,
        );
        return {
          summary: `Skor rendah=${low.preview_priority_score} < tinggi=${high.preview_priority_score}`,
          detail: { low, high },
        };
      },
    },
    {
      id: 'preview-invalid-file-400',
      group: '2. Deteksi AI Preview & Validasi Upload',
      name: 'POST /api/detect-preview — File teks ditolak (HTTP 400)',
      endpoint: 'POST /api/detect-preview',
      run: async () => {
        try {
          await detectPreview(makeInvalidTextFile(), 'sedang');
          throw new Error('Seharusnya gagal dengan HTTP 400');
        } catch (err) {
          assert(err instanceof ApiError && err.status === 400, `Harus HTTP 400, dapat ${String(err)}`);
          return { summary: `Ditolak sesuai kontrak: HTTP ${err.status} (${err.detail})`, detail: err.body };
        }
      },
    },
    {
      id: 'preview-invalid-traffic-422',
      group: '2. Deteksi AI Preview & Validasi Upload',
      name: 'POST /api/detect-preview — traffic_level tidak valid (HTTP 422)',
      endpoint: 'POST /api/detect-preview',
      run: async () => {
        const file = await generateSampleRoadFile('retak-melintang');
        const form = new FormData();
        form.append('image', file);
        form.append('traffic_level', 'macet_total');
        const resp = await fetch('/api/detect-preview', { method: 'POST', body: form });
        assert(resp.status === 422, `Harus HTTP 422, dapat ${resp.status}`);
        const body = await resp.json();
        return { summary: `HTTP 422 diterima (${body.detail})`, detail: body };
      },
    },

    // Group 3: Filter, Pencarian & Pengurutan Laporan
    {
      id: 'list-sort-priority',
      group: '3. Filter, Pencarian & Pengurutan Laporan',
      name: 'GET /api/reports — Urut skor prioritas menurun (desc)',
      endpoint: 'GET /api/reports?sort_by=priority_score&order=desc',
      run: async () => {
        const rows = await listReports({ sort_by: 'priority_score', order: 'desc' });
        assert(rows.length >= 1, 'Daftar laporan tidak boleh kosong');
        for (let i = 1; i < rows.length; i++) {
          assert(rows[i - 1].priority_score >= rows[i].priority_score, 'Urutan priority_score tidak menurun');
        }
        return { summary: `${rows.length} laporan terurut, tertinggi=${rows[0].priority_score}`, detail: rows.slice(0, 3) };
      },
    },
    {
      id: 'filter-active-d40',
      group: '3. Filter, Pencarian & Pengurutan Laporan',
      name: 'GET /api/reports — Filter status=active & damage_class=D40',
      endpoint: 'GET /api/reports?status=active&damage_class=D40',
      run: async () => {
        const rows = await listReports({ status: 'active', damage_class: 'D40' });
        assert(rows.length >= 1, 'Minimal 1 laporan aktif D40 harus ditemukan');
        for (const row of rows) {
          assert(row.damage_classes.includes('D40'), `${row.tracking_code} tidak punya D40`);
          assert(row.status !== 'resolved' && row.status !== 'rejected', `${row.tracking_code} bukan aktif`);
        }
        return { summary: `${rows.length} laporan aktif dengan Lubang Jalan (D40)`, detail: rows };
      },
    },
    {
      id: 'filter-tinggi-kritis',
      group: '3. Filter, Pencarian & Pengurutan Laporan',
      name: 'GET /api/reports — Filter traffic_level=tinggi & priority_tier=kritis',
      endpoint: 'GET /api/reports?traffic_level=tinggi&priority_tier=kritis',
      run: async () => {
        const rows = await listReports({ traffic_level: 'tinggi', priority_tier: 'kritis' });
        assert(rows.length >= 1, 'Minimal 1 laporan kritis lalu lintas tinggi harus ada');
        for (const row of rows) {
          assert(row.traffic_level === 'tinggi' && row.priority_tier === 'kritis', 'Filter tidak sesuai');
        }
        return { summary: `${rows.length} laporan kritis di jalan arteri/tinggi`, detail: rows };
      },
    },
    {
      id: 'search-bandung',
      group: '3. Filter, Pencarian & Pengurutan Laporan',
      name: 'GET /api/reports — Pencarian kata kunci "Bandung"',
      endpoint: 'GET /api/reports?search=Bandung',
      run: async () => {
        const rows = await listReports({ search: 'Bandung' });
        assert(rows.length >= 2, `Harusnya >= 2 laporan Bandung, dapat ${rows.length}`);
        return { summary: `${rows.length} laporan cocok dengan "Bandung"`, detail: rows };
      },
    },
    {
      id: 'sort-created-asc',
      group: '3. Filter, Pencarian & Pengurutan Laporan',
      name: 'GET /api/reports — Urut created_at menaik (asc)',
      endpoint: 'GET /api/reports?sort_by=created_at&order=asc',
      run: async () => {
        const rows = await listReports({ sort_by: 'created_at', order: 'asc' });
        for (let i = 1; i < rows.length; i++) {
          assert(
            new Date(rows[i - 1].created_at).getTime() <= new Date(rows[i].created_at).getTime(),
            'Urutan created_at tidak menaik',
          );
        }
        return { summary: `${rows.length} laporan terurut dari terlama ke terbaru`, detail: rows.slice(0, 3) };
      },
    },

    // Group 4: Pelacakan Publik & Detail Laporan
    {
      id: 'track-case-insensitive',
      group: '4. Pelacakan Publik & Detail Laporan',
      name: 'GET /api/reports/track/js-2026-0001 — Pencarian huruf kecil',
      endpoint: 'GET /api/reports/track/js-2026-0001',
      run: async () => {
        const res = await trackReport('js-2026-0001');
        assert(res.tracking_code === 'JS-2026-0001', 'Kode tidak cocok');
        return { summary: `Ditemukan: ${res.tracking_code} (${res.address})`, detail: res };
      },
    },
    {
      id: 'track-not-found-404',
      group: '4. Pelacakan Publik & Detail Laporan',
      name: 'GET /api/reports/track/JS-2026-9999 — Kode tidak ada (HTTP 404)',
      endpoint: 'GET /api/reports/track/JS-2026-9999',
      run: async () => {
        try {
          await trackReport('JS-2026-9999');
          throw new Error('Seharusnya 404');
        } catch (err) {
          assert(err instanceof ApiError && err.status === 404, `Harus HTTP 404, dapat ${String(err)}`);
          return { summary: `HTTP 404 diterima (${err.detail})`, detail: err.body };
        }
      },
    },
    {
      id: 'detail-not-found-404',
      group: '4. Pelacakan Publik & Detail Laporan',
      name: 'GET /api/reports/999999 — ID laporan tidak ada (HTTP 404)',
      endpoint: 'GET /api/reports/999999',
      run: async () => {
        try {
          await getReportDetail(999999);
          throw new Error('Seharusnya 404');
        } catch (err) {
          assert(err instanceof ApiError && err.status === 404, `Harus HTTP 404, dapat ${String(err)}`);
          return { summary: `HTTP 404 diterima (${err.detail})`, detail: err.body };
        }
      },
    },

    // Group 5: Siklus Hidup Penuh — Lapor, Verifikasi HITL & Inspeksi Ulang
    {
      id: 'report-invalid-gps-422',
      group: '5. Siklus Hidup Penuh (Lapor -> Verifikasi HITL -> Inspeksi)',
      name: 'POST /api/reports — Koordinat GPS di luar batas (HTTP 422)',
      endpoint: 'POST /api/reports',
      run: async () => {
        const img = await generateSampleRoadFile('retak-memanjang');
        try {
          await createReport({
            image: img,
            latitude: 145.0,
            longitude: 106.8,
            address: 'Jl. Koordinat Salah',
            trafficLevel: 'sedang',
          });
          throw new Error('Seharusnya 422');
        } catch (err) {
          assert(err instanceof ApiError && err.status === 422, `Harus HTTP 422, dapat ${String(err)}`);
          return { summary: `HTTP 422 diterima (${err.detail})`, detail: err.body };
        }
      },
    },
    {
      id: 'report-create-and-upload-serve',
      group: '5. Siklus Hidup Penuh (Lapor -> Verifikasi HITL -> Inspeksi)',
      name: 'POST /api/reports + GET /uploads/... — Buat laporan uji & cek foto tersimpan',
      endpoint: 'POST /api/reports',
      run: async () => {
        sharedCreatedId = null;
        sharedCreatedCode = null;
        sharedAiDetId = null;
        sharedInspectionId = null;

        const img = await generateSampleRoadFile('kerusakan-ganda');
        const created = await createReport({
          image: img,
          latitude: -6.2246,
          longitude: 106.8087,
          address: '[UJI OTOMATIS] Jl. Gatot Subroto Kav. 12, Jakarta',
          trafficLevel: 'tinggi',
          reporterName: 'Lab Uji Otomatis',
        });
        sharedCreatedId = created.id;
        sharedCreatedCode = created.tracking_code;
        sharedAiDetId = created.detections[0]?.id ?? null;

        const imgResp = await fetch(uploadUrl(created.image_path));
        assert(imgResp.status === 200, `Foto upload gagal dimuat (${imgResp.status})`);
        return {
          summary: `Dibuat ${created.tracking_code} (ID ${created.id}), skor=${created.priority_score}, foto HTTP 200`,
          detail: created,
        };
      },
    },
    {
      id: 'hitl-verify-and-track',
      group: '5. Siklus Hidup Penuh (Lapor -> Verifikasi HITL -> Inspeksi)',
      name: 'PATCH /api/reports/{id}/verify — Tolak box AI, tambah box petugas, jadwalkan inspeksi',
      endpoint: 'PATCH /api/reports/{id}/verify',
      run: async () => {
        const target = await ensureTestReportCreated();
        const nextWeek = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
        const verified = await verifyReport(target.id, {
          verified_severity: 'berat',
          traffic_level: 'tinggi',
          status: 'scheduled',
          officer_notes: 'Diverifikasi otomatis melalui Lab Uji API.',
          next_inspection_date: nextWeek,
          rejected_detection_ids: target.aiDetId ? [target.aiDetId] : [],
          added_detections: [
            {
              damage_class: 'D20',
              confidence: 1.0,
              x1: 0.2,
              y1: 0.45,
              x2: 0.65,
              y2: 0.78,
            },
          ],
        });
        sharedInspectionId = verified.inspections[0]?.id ?? null;

        const tracked = await trackReport(target.code);
        const hasOfficer = tracked.detections.some((d) => d.source === 'officer');
        const hasRejectedInPublic = tracked.detections.some((d) => d.status === 'rejected');
        assert(hasOfficer, 'Deteksi manual petugas harus muncul');
        assert(!hasRejectedInPublic, 'Deteksi yang ditolak harus tersembunyi di pelacakan publik');

        return {
          summary: `${verified.tracking_code} status=${verified.status}, box aktif publik=${tracked.detections.length}`,
          detail: verified,
        };
      },
    },
    {
      id: 'inspection-complete-and-filters',
      group: '5. Siklus Hidup Penuh (Lapor -> Verifikasi HITL -> Inspeksi)',
      name: 'POST /api/reports/{id}/inspections + GET /api/inspections — Selesaikan inspeksi & cek filter',
      endpoint: 'POST /api/reports/{id}/inspections',
      run: async () => {
        const target = await ensureTestReportCreated();
        if (!sharedInspectionId) {
          const d = new Date(Date.now() + 5 * 86400000).toISOString().slice(0, 10);
          const createdIns = await upsertInspection(target.id, {
            scheduledDate: d,
            inspectorName: 'Petugas Uji',
          });
          sharedInspectionId = createdIns.id;
        }
        const followup = await generateSampleRoadFile('retak-memanjang');
        const completed = await upsertInspection(target.id, {
          inspectionId: sharedInspectionId,
          conditionStatus: 'membaik',
          inspectorName: 'Petugas Uji Lab',
          notes: 'Penambalan sementara terpasang baik.',
          followupImage: followup,
        });
        assert(completed.condition_status === 'membaik', 'condition_status harus membaik');
        assert(Boolean(completed.followup_image_path), 'followup_image_path harus terisi');

        const [overdue, upcoming, done] = await Promise.all([
          listInspections('overdue'),
          listInspections('upcoming'),
          listInspections('completed'),
        ]);
        assert(done.some((i) => i.id === completed.id), 'Inspeksi selesai tidak muncul di filter completed');

        return {
          summary: `Inspeksi #${completed.id} selesai (${completed.condition_status}); overdue=${overdue.length}, upcoming=${upcoming.length}, completed=${done.length}`,
          detail: completed,
        };
      },
    },

    // Group 6: Kalibrasi Bobot Prioritas
    {
      id: 'settings-invalid-sum-422',
      group: '6. Kalibrasi Bobot Prioritas',
      name: 'PUT /api/settings/priority — Total bobot bukan 1.0 ditolak (HTTP 422)',
      endpoint: 'PUT /api/settings/priority',
      run: async () => {
        try {
          await updatePrioritySettings({
            weight_severity: 0.6,
            weight_traffic: 0.6,
            weight_age: 0.2,
            age_cap_days: 30,
          });
          throw new Error('Seharusnya 422');
        } catch (err) {
          assert(err instanceof ApiError && err.status === 422, `Harus HTTP 422, dapat ${String(err)}`);
          return { summary: `HTTP 422 diterima (${err.detail})`, detail: err.body };
        }
      },
    },
    {
      id: 'settings-update-and-restore',
      group: '6. Kalibrasi Bobot Prioritas',
      name: 'PUT /api/settings/priority — Hitung ulang laporan aktif & pulihkan bobot awal',
      endpoint: 'PUT /api/settings/priority',
      run: async () => {
        const original = await getPrioritySettings();
        try {
          const updated = await updatePrioritySettings({
            weight_severity: 0.7,
            weight_traffic: 0.2,
            weight_age: 0.1,
            age_cap_days: 30,
          });
          assert(updated.recalculated_count >= 1, 'recalculated_count harus >= 1');
          return {
            summary: `Berhasil hitung ulang ${updated.recalculated_count} laporan aktif, lalu dipulihkan ke awal`,
            detail: updated,
          };
        } finally {
          await updatePrioritySettings({
            weight_severity: original.weight_severity,
            weight_traffic: original.weight_traffic,
            weight_age: original.weight_age,
            age_cap_days: original.age_cap_days,
          });
        }
      },
    },
  ];

  let results = $state<Record<string, TestRunResult>>({});
  let runningAll = $state(false);
  let expandedId = $state<string | null>(null);

  const groups = $derived.by(() => {
    const map = new Map<string, TestCaseDef[]>();
    for (const tc of testCases) {
      const list = map.get(tc.group) ?? [];
      list.push(tc);
      map.set(tc.group, list);
    }
    return Array.from(map.entries());
  });

  const stats = $derived.by(() => {
    let passed = 0;
    let failed = 0;
    let running = 0;
    for (const tc of testCases) {
      const st = results[tc.id]?.status;
      if (st === 'passed') passed++;
      else if (st === 'failed') failed++;
      else if (st === 'running') running++;
    }
    return { total: testCases.length, passed, failed, running };
  });

  async function runOne(tc: TestCaseDef) {
    results = {
      ...results,
      [tc.id]: { status: 'running', durationMs: null, summary: 'Menjalankan...' },
    };
    const start = performance.now();
    try {
      const outcome = await tc.run();
      const durationMs = Math.round(performance.now() - start);
      results = {
        ...results,
        [tc.id]: {
          status: 'passed',
          durationMs,
          summary: outcome.summary,
          detail: outcome.detail,
        },
      };
    } catch (err) {
      const durationMs = Math.round(performance.now() - start);
      const message = err instanceof Error ? err.message : String(err);
      results = {
        ...results,
        [tc.id]: {
          status: 'failed',
          durationMs,
          summary: message,
          detail: err instanceof ApiError ? err.body : undefined,
        },
      };
    }
  }

  async function runList(cases: TestCaseDef[]) {
    runningAll = true;
    try {
      for (const tc of cases) {
        await runOne(tc);
      }
    } finally {
      runningAll = false;
    }
  }
</script>

<section class="space-y-6">
  <div class="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
    <div class="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
      <div>
        <span class="inline-flex items-center rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold text-indigo-900">
          Verifikasi Interaktif Backend-Frontend
        </span>
        <h1 class="mt-2 text-2xl font-bold tracking-tight text-slate-900">
          Lab Uji Backend &amp; Skenario API ({testCases.length} Skenario)
        </h1>
        <p class="mt-1 max-w-2xl text-sm text-slate-600">
          Jalankan seluruh skenario pengujian langsung dari browser ke server FastAPI + SQLite untuk memastikan deteksi AI, validasi input, filter, siklus verifikasi petugas, inspeksi ulang, dan kalibrasi bobot berjalan sesuai rencana.
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          disabled={runningAll}
          onclick={() => runList(testCases)}
          class="rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-bold text-white shadow-xs transition hover:bg-slate-800 disabled:opacity-60"
        >
          {runningAll ? 'Menjalankan...' : `Jalankan Semua (${testCases.length} Skenario)`}
        </button>
        <button
          type="button"
          disabled={runningAll}
          onclick={() => (results = {})}
          class="rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
        >
          Reset Hasil
        </button>
      </div>
    </div>

    <div class="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
      <div class="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
        <div class="text-xs text-slate-500">Total Skenario</div>
        <div class="mt-1 text-2xl font-bold text-slate-900">{stats.total}</div>
      </div>
      <div class="rounded-xl border border-emerald-200 bg-emerald-50 p-3.5">
        <div class="text-xs text-emerald-700">Lulus (Pass)</div>
        <div class="mt-1 text-2xl font-bold text-emerald-800">{stats.passed}</div>
      </div>
      <div class="rounded-xl border border-red-200 bg-red-50 p-3.5">
        <div class="text-xs text-red-700">Gagal (Fail)</div>
        <div class="mt-1 text-2xl font-bold text-red-800">{stats.failed}</div>
      </div>
      <div class="rounded-xl border border-amber-200 bg-amber-50 p-3.5">
        <div class="text-xs text-amber-800">Belum / Berjalan</div>
        <div class="mt-1 text-2xl font-bold text-amber-900">
          {stats.total - stats.passed - stats.failed}
        </div>
      </div>
    </div>
  </div>

  <div class="space-y-5">
    {#each groups as [groupName, groupCases]}
      <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div class="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <h2 class="text-base font-bold text-slate-900">{groupName}</h2>
          <button
            type="button"
            disabled={runningAll}
            onclick={() => runList(groupCases)}
            class="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60"
          >
            Jalankan Grup ({groupCases.length})
          </button>
        </div>

        <div class="space-y-2.5">
          {#each groupCases as tc}
            {@const res = results[tc.id]}
            {@const st = res?.status ?? 'idle'}
            <div class="rounded-xl border p-3.5 transition {st === 'passed'
              ? 'border-emerald-200 bg-emerald-50/40'
              : st === 'failed'
                ? 'border-red-200 bg-red-50/50'
                : 'border-slate-200 bg-slate-50/40'}">
              <div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div class="min-w-0 flex-1">
                  <div class="flex flex-wrap items-center gap-2">
                    <span
                      class="rounded-md px-2 py-0.5 text-[11px] font-bold uppercase {st === 'passed'
                        ? 'bg-emerald-600 text-white'
                        : st === 'failed'
                          ? 'bg-red-600 text-white'
                          : st === 'running'
                            ? 'bg-amber-500 text-slate-950'
                            : 'bg-slate-200 text-slate-700'}"
                    >
                      {st === 'idle' ? 'Siap' : st === 'running' ? 'Proses' : st === 'passed' ? 'Lulus' : 'Gagal'}
                    </span>
                    <span class="text-sm font-semibold text-slate-900">{tc.name}</span>
                  </div>
                  <div class="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                    <span class="font-mono">{tc.endpoint}</span>
                    {#if res?.durationMs !== null && res?.durationMs !== undefined}
                      <span>· {res.durationMs} ms</span>
                    {/if}
                  </div>
                  {#if res?.summary}
                    <div class="mt-1.5 text-xs font-medium {st === 'failed' ? 'text-red-700' : 'text-slate-700'}">
                      {res.summary}
                    </div>
                  {/if}
                </div>

                <div class="flex shrink-0 items-center gap-2">
                  {#if res?.detail !== undefined}
                    <button
                      type="button"
                      onclick={() => (expandedId = expandedId === tc.id ? null : tc.id)}
                      class="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      {expandedId === tc.id ? 'Tutup JSON' : 'Lihat JSON'}
                    </button>
                  {/if}
                  <button
                    type="button"
                    disabled={runningAll || st === 'running'}
                    onclick={() => runOne(tc)}
                    class="rounded-lg bg-slate-900 px-3 py-1 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60"
                  >
                    Uji
                  </button>
                </div>
              </div>

              {#if expandedId === tc.id && res?.detail !== undefined}
                <pre class="mt-3 max-h-64 overflow-auto rounded-lg bg-slate-900 p-3 font-mono text-[11px] text-slate-100">{JSON.stringify(res.detail, null, 2)}</pre>
              {/if}
            </div>
          {/each}
        </div>
      </div>
    {/each}
  </div>
</section>
