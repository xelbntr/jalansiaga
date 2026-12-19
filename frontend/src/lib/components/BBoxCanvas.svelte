<script lang="ts">
  import { DAMAGE_CLASS_INFO, type DamageClass, type DetectionInput, type DetectionOut } from '../types';

  type BoxLike = DetectionInput | DetectionOut;

  interface Props {
    imageSrc: string;
    detections: BoxLike[];
    showRejected?: boolean;
    highlightedIndex?: number | null;
    onSelect?: (index: number) => void;
    drawMode?: boolean;
    drawClass?: DamageClass;
    onDrawBox?: (box: DetectionInput) => void;
  }

  let {
    imageSrc,
    detections = [],
    showRejected = false,
    highlightedIndex = null,
    onSelect,
    drawMode = false,
    drawClass = 'D40',
    onDrawBox,
  }: Props = $props();

  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let loadedImg = $state<HTMLImageElement | null>(null);
  let loadError = $state(false);

  let isDrawing = $state(false);
  let dragStart = $state<{ x: number; y: number } | null>(null);
  let dragCurrent = $state<{ x: number; y: number } | null>(null);

  function isRejected(det: BoxLike): boolean {
    return 'status' in det && det.status === 'rejected';
  }

  function isOfficerBox(det: BoxLike): boolean {
    return 'source' in det && det.source === 'officer';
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
      const sourceLabel = isOfficerBox(det) ? '[Petugas]' : `(${confPct}%)`;
      const label = `${det.damage_class} · ${info.labelId} ${sourceLabel}${rejected ? ' [Ditolak]' : ''}`;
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

    if (drawMode && isDrawing && dragStart && dragCurrent) {
      const info = DAMAGE_CLASS_INFO[drawClass] ?? DAMAGE_CLASS_INFO.D40;
      const rx1 = Math.min(dragStart.x, dragCurrent.x) * w;
      const ry1 = Math.min(dragStart.y, dragCurrent.y) * h;
      const rw = Math.abs(dragCurrent.x - dragStart.x) * w;
      const rh = Math.abs(dragCurrent.y - dragStart.y) * h;

      ctx.save();
      ctx.strokeStyle = info.color;
      ctx.lineWidth = Math.max(3, w * 0.0045);
      ctx.setLineDash([10, 5]);
      ctx.fillStyle = `${info.color}2e`;
      ctx.fillRect(rx1, ry1, rw, rh);
      ctx.strokeRect(rx1, ry1, rw, rh);

      const previewLabel = `Baru: ${drawClass}`;
      const padX = 8;
      const padY = 4;
      const labelW = ctx.measureText(previewLabel).width + padX * 2;
      const labelH = fontSize + padY * 2;
      const labelY = ry1 - labelH >= 0 ? ry1 - labelH : ry1;
      ctx.setLineDash([]);
      ctx.fillStyle = info.color;
      ctx.fillRect(rx1, labelY, Math.min(labelW, w - rx1), labelH);
      ctx.fillStyle = '#ffffff';
      ctx.fillText(previewLabel, rx1 + padX, labelY + padY);
      ctx.restore();
    }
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
    detections;
    showRejected;
    highlightedIndex;
    drawMode;
    drawClass;
    renderCanvas();
  });

  function getNormalizedCoords(event: PointerEvent): { x: number; y: number } | null {
    if (!canvasEl) return null;
    const rect = canvasEl.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;
    const x = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
    const y = Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height));
    return { x, y };
  }

  function handlePointerDown(event: PointerEvent) {
    if (!drawMode || !onDrawBox || !canvasEl) return;
    if (event.button !== 0 && event.pointerType === 'mouse') return;
    const pos = getNormalizedCoords(event);
    if (!pos) return;
    canvasEl.setPointerCapture(event.pointerId);
    isDrawing = true;
    dragStart = pos;
    dragCurrent = pos;
    renderCanvas();
  }

  function handlePointerMove(event: PointerEvent) {
    if (!drawMode || !isDrawing) return;
    const pos = getNormalizedCoords(event);
    if (!pos) return;
    dragCurrent = pos;
    renderCanvas();
  }

  function handlePointerUp(event: PointerEvent) {
    if (!drawMode || !isDrawing) return;
    const pos = getNormalizedCoords(event) ?? dragCurrent;
    if (canvasEl?.hasPointerCapture(event.pointerId)) {
      canvasEl.releasePointerCapture(event.pointerId);
    }

    if (dragStart && pos && onDrawBox) {
      const x1 = Number(Math.min(dragStart.x, pos.x).toFixed(4));
      const y1 = Number(Math.min(dragStart.y, pos.y).toFixed(4));
      const x2 = Number(Math.max(dragStart.x, pos.x).toFixed(4));
      const y2 = Number(Math.max(dragStart.y, pos.y).toFixed(4));
      if (x2 - x1 >= 0.015 && y2 - y1 >= 0.015) {
        onDrawBox({
          damage_class: drawClass,
          confidence: 1.0,
          x1,
          y1,
          x2,
          y2,
        });
      }
    }

    isDrawing = false;
    dragStart = null;
    dragCurrent = null;
    renderCanvas();
  }

  function handlePointerCancel() {
    if (!isDrawing) return;
    isDrawing = false;
    dragStart = null;
    dragCurrent = null;
    renderCanvas();
  }

  function handleCanvasClick(event: MouseEvent) {
    if (drawMode || !onSelect || !canvasEl) return;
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
        onpointerdown={handlePointerDown}
        onpointermove={handlePointerMove}
        onpointerup={handlePointerUp}
        onpointercancel={handlePointerCancel}
        class="block h-auto w-full {drawMode
          ? 'cursor-crosshair touch-none select-none'
          : onSelect
            ? 'cursor-pointer'
            : ''}"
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
