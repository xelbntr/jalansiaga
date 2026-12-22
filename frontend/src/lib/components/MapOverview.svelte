<script lang="ts">
  import L from 'leaflet';
  import { onDestroy, onMount } from 'svelte';
  import {
    DAMAGE_CLASS_INFO,
    STATUS_INFO,
    TIER_INFO,
    type DamageClass,
    type PriorityTier,
    type ReportStatus,
    type ReportSummaryOut,
  } from '../types';

  interface Props {
    reports: ReportSummaryOut[];
    selectedReportId?: number | null;
    onSelectReport?: (reportId: number) => void;
    onOpenReport?: (reportId: number) => void;
    heightClass?: string;
  }

  let {
    reports = [],
    selectedReportId = null,
    onSelectReport,
    onOpenReport,
    heightClass = 'h-[520px]',
  }: Props = $props();

  let mapContainer = $state<HTMLDivElement | null>(null);
  let tileError = $state(false);

  let map: L.Map | null = null;
  let markersLayer: L.LayerGroup | null = null;
  let markersById = new Map<number, L.Marker>();
  let lastIdsKey = '';
  let lastSelectedHandled: number | null = null;

  function escapeHtml(text: string): string {
    return text
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function createTierPinIcon(tier: PriorityTier, selected: boolean): L.DivIcon {
    const meta = TIER_INFO[tier] ?? TIER_INFO.rendah;
    const size = selected ? 34 : 26;
    const ring = selected
      ? 'box-shadow: 0 0 0 4px #ffffff, 0 0 0 6px #0f172a, 0 4px 12px rgba(15,23,42,0.35);'
      : 'box-shadow: 0 0 0 2.5px #ffffff, 0 2px 6px rgba(15,23,42,0.3);';

    return L.divIcon({
      className: 'jalansiaga-pin-wrapper',
      html: `<div style="width:${size}px;height:${size}px;border-radius:9999px;background:${meta.dotColor};${ring}display:flex;align-items:center;justify-content:center;color:#fff;font-size:${selected ? 12 : 10}px;font-weight:700;">!</div>`,
      iconSize: [size, size],
      iconAnchor: [size / 2, size / 2],
      popupAnchor: [0, -size / 2],
    });
  }

  function buildPopupHtml(report: ReportSummaryOut): string {
    const tierMeta = TIER_INFO[report.priority_tier] ?? TIER_INFO.rendah;
    const statusMeta =
      STATUS_INFO[report.status as ReportStatus] ?? STATUS_INFO.pending_verification;
    const classesHtml =
      report.damage_classes.length > 0
        ? report.damage_classes
            .map((cls) => {
              const info = DAMAGE_CLASS_INFO[cls as DamageClass];
              return `<span style="display:inline-block;padding:1px 6px;border-radius:4px;font-size:10px;font-weight:600;background:#f1f5f9;color:#1e293b;border:1px solid #cbd5e1;">${escapeHtml(cls)} · ${escapeHtml(info?.labelId ?? cls)}</span>`;
            })
            .join(' ')
        : '<span style="font-size:11px;color:#64748b;">Tidak ada kerusakan aktif</span>';

    const actionHtml = report.is_sample
      ? `<button
          type="button"
          disabled
          aria-label="Laporan terkunci"
          title="Laporan terkunci"
          style="width:100%;padding:6px 10px;border-radius:8px;background:#f1f5f9;color:#94a3b8;font-size:12px;font-weight:600;border:1px solid #e2e8f0;cursor:not-allowed;display:inline-flex;align-items:center;justify-content:center;gap:6px;"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"/></svg>
        </button>`
      : `<button
          type="button"
          data-open-report-id="${report.id}"
          aria-label="Buka detail laporan"
          title="Buka detail laporan"
          style="width:100%;padding:6px 10px;border-radius:8px;background:#0f172a;color:#ffffff;font-size:12px;font-weight:600;border:none;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:6px;"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7M9 7h8v8"/></svg>
        </button>`;

    return `
      <div style="min-width:220px;max-width:260px;font-family:Inter,system-ui,sans-serif;">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:4px;">
          <span style="font-family:monospace;font-weight:700;font-size:12px;color:#0f172a;">${escapeHtml(report.tracking_code)}</span>
          <span style="display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:9999px;font-size:11px;font-weight:700;background:#f8fafc;border:1px solid ${tierMeta.dotColor};color:#0f172a;">
            <span style="width:7px;height:7px;border-radius:9999px;background:${tierMeta.dotColor};display:inline-block;"></span>
            ${escapeHtml(tierMeta.labelId)} (${report.priority_score.toFixed(1)})
          </span>
        </div>
        <div style="font-size:12px;font-weight:600;color:#1e293b;margin-bottom:4px;line-height:1.35;">${escapeHtml(report.address)}</div>
        <div style="font-size:11px;color:#475569;margin-bottom:6px;">Status: <strong>${escapeHtml(statusMeta.labelId)}</strong> · Umur: ${report.days_elapsed} hari</div>
        <div style="display:flex;flex-wrap:wrap;gap:4px;margin-bottom:8px;">${classesHtml}</div>
        ${actionHtml}
      </div>
    `;
  }

  onMount(() => {
    if (!mapContainer) return;

    map = L.map(mapContainer, {
      center: [-6.26, 106.82],
      zoom: 11,
    });

    const tiles = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    });
    tiles.on('tileerror', () => {
      tileError = true;
    });
    tiles.addTo(map);

    markersLayer = L.layerGroup().addTo(map);

    map.on('popupopen', (ev: L.PopupEvent) => {
      const popupEl = ev.popup.getElement();
      if (!popupEl) return;
      const btn = popupEl.querySelector<HTMLButtonElement>('[data-open-report-id]');
      if (!btn || btn.dataset.bound === '1') return;
      btn.dataset.bound = '1';
      btn.addEventListener('click', () => {
        const rawId = btn.dataset.openReportId;
        if (rawId && onOpenReport) {
          onOpenReport(Number(rawId));
        }
      });
    });

    syncMarkers();
  });

  function syncMarkers() {
    if (!map || !markersLayer) return;

    const currentReports = reports;
    const currentSelected = selectedReportId;

    markersLayer.clearLayers();
    markersById.clear();

    const coords: Array<[number, number]> = [];

    for (const report of currentReports) {
      if (!Number.isFinite(report.latitude) || !Number.isFinite(report.longitude)) continue;

      const isSelected = currentSelected === report.id;
      const marker = L.marker([report.latitude, report.longitude], {
        icon: createTierPinIcon(report.priority_tier, isSelected),
        zIndexOffset: isSelected ? 500 : 0,
      });

      marker.bindPopup(buildPopupHtml(report));
      marker.on('click', () => {
        onSelectReport?.(report.id);
      });

      marker.addTo(markersLayer);
      markersById.set(report.id, marker);
      coords.push([report.latitude, report.longitude]);
    }

    const idsKey = currentReports
      .map((r) => r.id)
      .slice()
      .sort((a, b) => a - b)
      .join(',');

    if (idsKey !== lastIdsKey && coords.length > 0) {
      lastIdsKey = idsKey;
      const bounds = L.latLngBounds(coords);
      map.fitBounds(bounds, { padding: [32, 32], maxZoom: 15 });
    }

    if (currentSelected !== null && currentSelected !== undefined) {
      const targetMarker = markersById.get(currentSelected);
      if (targetMarker && lastSelectedHandled !== currentSelected) {
        lastSelectedHandled = currentSelected;
        map.panTo(targetMarker.getLatLng(), { animate: true });
        targetMarker.openPopup();
      }
    } else {
      lastSelectedHandled = null;
    }
  }

  $effect(() => {
    reports;
    selectedReportId;
    syncMarkers();
  });

  onDestroy(() => {
    map?.remove();
    map = null;
    markersLayer = null;
    markersById.clear();
  });

  const legendTiers: Array<{ tier: PriorityTier; rangeLabel: string }> = [
    { tier: 'kritis', rangeLabel: '>= 75' },
    { tier: 'tinggi', rangeLabel: '55 - 74.9' },
    { tier: 'sedang', rangeLabel: '35 - 54.9' },
    { tier: 'rendah', rangeLabel: '< 35' },
  ];
</script>

<div class="space-y-3">
  {#if tileError}
    <div class="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
      Peta tile OpenStreetMap tidak dapat dimuat (mode offline). Pin posisi laporan dan klik verifikasi tetap berfungsi.
    </div>
  {/if}

  <div
    bind:this={mapContainer}
    class="{heightClass} w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-100"
  ></div>

  <div class="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
    <div class="flex flex-wrap items-center gap-2">
      <span class="font-semibold text-slate-700">Legenda Prioritas:</span>
      {#each legendTiers as item}
        {@const meta = TIER_INFO[item.tier]}
        <span class="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 font-medium {meta.badgeClass}">
          <span class="h-2 w-2 rounded-full" style="background-color: {meta.dotColor}"></span>
          {meta.labelId} ({item.rangeLabel})
        </span>
      {/each}
    </div>
    <span class="font-mono text-[11px] text-slate-500">
      {reports.length} titik ditampilkan
    </span>
  </div>
</div>
