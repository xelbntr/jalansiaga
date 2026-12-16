<script lang="ts">
  import { DAMAGE_CLASS_INFO, type DamageClass, type DetectionInput, type DetectionOut } from '../types';

  type BoxLike = DetectionInput | DetectionOut;

  interface Props {
    imageSrc: string;
    detections: BoxLike[];
    showRejected?: boolean;
    highlightedIndex?: number | null;
    onSelect?: (index: number) => void;
  }

  let {
    imageSrc,
    detections = [],
    showRejected = false,
    highlightedIndex = null,
    onSelect,
  }: Props = $props();

  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let loadedImg = $state<HTMLImageElement | null>(null);
  let loadError = $state(false);

  function isRejected(det: BoxLike): boolean {
    return 'status' in det && det.status === 'rejected';
  }

  function renderCanvas() {
    if (!canvasEl || !loadedImg) return;
    const ctx = canvasEl.getContext('2d');
    if (!ctx) return;

    const w = loadedImg.naturalWidth || loadedImg.width || 800;
    const h = loadedImg.naturalHeight || loadedImg.height || 600;
    canvasEl.width = w;
    canvasEl.height = h;

    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(loadedImg, 0, 0, w, h);

    const fontSize = Math.max(13, Math.round(w * 0.018));
    ctx.font = `600 ${fontSize}px Inter, system-ui, sans-serif`;
    ctx.textBaseline = 'top';

    detections.forEach((det, idx) => {
      const rejected = isRejected(det);
      if (rejected && !showRejected) return;

      const info = DAMAGE_CLASS_INFO[det.damage_class as DamageClass] ?? DAMAGE_CLASS_INFO.D40;
      const x = det.x1 * w;
      const y = det.y1 * h;
      const bw = Math.max(4, (det.x2 - det.x1) * w);
      const bh = Math.max(4, (det.y2 - det.y1) * h);
      const isHighlighted = highlightedIndex === idx;

      ctx.save();
      ctx.strokeStyle = rejected ? '#94a3b8' : info.color;
      ctx.lineWidth = isHighlighted ? Math.max(4, w * 0.006) : Math.max(2.5, w * 0.004);
      if (rejected) {
        ctx.setLineDash([8, 6]);
      }

      ctx.fillStyle = rejected
        ? 'rgba(148, 163, 184, 0.14)'
        : `${info.color}22`;
      ctx.fillRect(x, y, bw, bh);
      ctx.strokeRect(x, y, bw, bh);

      const confPct = Math.round((det.confidence ?? 1) * 100);
      const label = `${det.damage_class} · ${info.labelId} (${confPct}%)${rejected ? ' [Ditolak]' : ''}`;
      const padX = 8;
      const padY = 4;
      const textWidth = ctx.measureText(label).width;
      const labelW = textWidth + padX * 2;
      const labelH = fontSize + padY * 2;
      const labelY = y - labelH >= 0 ? y - labelH : y;

      ctx.setLineDash([]);
      ctx.fillStyle = rejected ? '#475569' : info.color;
      ctx.fillRect(x, labelY, Math.min(labelW, w - x), labelH);

      ctx.fillStyle = '#ffffff';
      ctx.fillText(label, x + padX, labelY + padY);
      ctx.restore();
    });
  }

  $effect(() => {
    const src = imageSrc;
    loadError = false;
    loadedImg = null;
    if (!src) return;

    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      loadedImg = img;
      renderCanvas();
    };
    img.onerror = () => {
      loadError = true;
    };
    img.src = src;
  });

  $effect(() => {
    // Re-render whenever detections, showRejected, or highlightedIndex change
    detections;
    showRejected;
    highlightedIndex;
    renderCanvas();
  });

  function handleCanvasClick(event: MouseEvent) {
    if (!onSelect || !canvasEl) return;
    const rect = canvasEl.getBoundingClientRect();
    const nx = (event.clientX - rect.left) / rect.width;
    const ny = (event.clientY - rect.top) / rect.height;

    const hitIndex = detections.findIndex((det) => {
      if (isRejected(det) && !showRejected) return false;
      return nx >= det.x1 && nx <= det.x2 && ny >= det.y1 && ny <= det.y2;
    });
    if (hitIndex >= 0) {
      onSelect(hitIndex);
    }
  }

  const visibleLegendClasses = $derived.by(() => {
    const seen = new Set<DamageClass>();
    for (const d of detections) {
      if (!isRejected(d) || showRejected) {
        seen.add(d.damage_class);
      }
    }
    return Array.from(seen);
  });
</script>

<div class="space-y-2">
  <div class="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-900">
    {#if loadError}
      <div class="flex h-64 items-center justify-center p-6 text-sm text-slate-300">
        Gagal memuat gambar untuk pratinjau kotak deteksi.
      </div>
    {:else}
      <canvas
        bind:this={canvasEl}
        onclick={handleCanvasClick}
        class="block h-auto w-full {onSelect ? 'cursor-pointer' : ''}"
      ></canvas>
    {/if}
  </div>

  {#if visibleLegendClasses.length > 0}
    <div class="flex flex-wrap items-center gap-2 text-xs">
      {#each visibleLegendClasses as code}
        {@const info = DAMAGE_CLASS_INFO[code]}
        <span class="inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-medium {info.bgClass} {info.textClass} {info.borderClass}">
          <span class="h-2.5 w-2.5 rounded-xs" style="background-color: {info.color}"></span>
          {info.code} — {info.labelId}
        </span>
      {/each}
    </div>
  {/if}
</div>
