export type SamplePresetId =
  | 'lubang-parah'
  | 'retak-buaya'
  | 'retak-melintang'
  | 'retak-memanjang'
  | 'kerusakan-ganda';

export interface SamplePresetMeta {
  id: SamplePresetId;
  label: string;
  description: string;
  filename: string;
}

export const SAMPLE_PRESETS: SamplePresetMeta[] = [
  {
    id: 'lubang-parah',
    label: 'Lubang Jalan (D40)',
    description: 'Sampel foto aspal berlubang di lajur tengah',
    filename: 'sampel_lubang_d40.jpg',
  },
  {
    id: 'retak-buaya',
    label: 'Retak Buaya (D20)',
    description: 'Sampel pola retak kulit buaya melebar',
    filename: 'sampel_retak_buaya_d20.jpg',
  },
  {
    id: 'retak-melintang',
    label: 'Retak Melintang (D10)',
    description: 'Sampel retak melintang memotong lajur jalan',
    filename: 'sampel_retak_melintang_d10.jpg',
  },
  {
    id: 'retak-memanjang',
    label: 'Retak Memanjang (D00)',
    description: 'Sampel retak memanjang searah marka jalan',
    filename: 'sampel_retak_memanjang_d00.jpg',
  },
  {
    id: 'kerusakan-ganda',
    label: 'Kerusakan Ganda',
    description: 'Sampel kombinasi lubang dan retak permukaan',
    filename: 'sampel_kerusakan_ganda.jpg',
  },
];

function drawBaseAsphalt(ctx: CanvasRenderingContext2D, w: number, h: number, seed: number): void {
  // Sky & roadside strip
  ctx.fillStyle = '#a4c0d4';
  ctx.fillRect(0, 0, w, 120);
  ctx.fillStyle = '#587849';
  ctx.fillRect(0, 120, w, 40);

  // Asphalt gradient
  const grad = ctx.createLinearGradient(0, 160, 0, h);
  grad.addColorStop(0, '#4d5259');
  grad.addColorStop(1, '#3b3f45');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 160, w, h - 160);

  // Road shoulder markings
  ctx.strokeStyle = '#e5e7eb';
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(60, 165);
  ctx.lineTo(15, h);
  ctx.moveTo(w - 60, 165);
  ctx.lineTo(w - 15, h);
  ctx.stroke();

  // Dashed yellow centerline
  ctx.fillStyle = '#eab308';
  for (let y = 185; y < h; y += 72) {
    ctx.fillRect(w / 2 - 5, y, 10, 36);
  }

  // Deterministic asphalt speckles so each preset yields distinct SHA-256 bytes
  ctx.fillStyle = 'rgba(255,255,255,0.06)';
  for (let i = 0; i < 240; i++) {
    const px = ((i * 97 + seed * 31) % (w - 40)) + 20;
    const py = ((i * 53 + seed * 19) % (h - 180)) + 170;
    ctx.fillRect(px, py, 3, 2);
  }
}

export async function generateSampleRoadFile(preset: SamplePresetId): Promise<File> {
  const meta = SAMPLE_PRESETS.find((p) => p.id === preset) ?? SAMPLE_PRESETS[0];
  const seedMap: Record<SamplePresetId, number> = {
    'lubang-parah': 11,
    'retak-buaya': 23,
    'retak-melintang': 37,
    'retak-memanjang': 53,
    'kerusakan-ganda': 71,
  };
  const seed = seedMap[preset];

  const canvas = document.createElement('canvas');
  canvas.width = 800;
  canvas.height = 600;
  const ctx = canvas.getContext('2d');
  if (!ctx) {
    throw new Error('Canvas 2D context tidak tersedia.');
  }

  drawBaseAsphalt(ctx, 800, 600, seed);

  if (preset === 'lubang-parah' || preset === 'kerusakan-ganda') {
    // Pothole cavity
    ctx.fillStyle = '#6b645c';
    ctx.beginPath();
    ctx.ellipse(310, 410, 96, 56, 0.12, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#1b1917';
    ctx.beginPath();
    ctx.ellipse(312, 412, 76, 42, 0.12, 0, Math.PI * 2);
    ctx.fill();
  }

  if (preset === 'retak-buaya' || preset === 'kerusakan-ganda') {
    const startX = preset === 'kerusakan-ganda' ? 460 : 210;
    const startY = preset === 'kerusakan-ganda' ? 350 : 320;
    ctx.strokeStyle = '#18181b';
    ctx.lineWidth = 3;
    for (let dx = 0; dx <= 240; dx += 40) {
      ctx.beginPath();
      ctx.moveTo(startX + dx, startY);
      ctx.lineTo(startX + dx + 18, startY + 140);
      ctx.stroke();
    }
    for (let dy = 0; dy <= 140; dy += 35) {
      ctx.beginPath();
      ctx.moveTo(startX, startY + dy);
      ctx.lineTo(startX + 240, startY + dy + 12);
      ctx.stroke();
    }
  }

  if (preset === 'retak-melintang') {
    ctx.strokeStyle = '#141416';
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.moveTo(140, 360);
    ctx.lineTo(310, 375);
    ctx.lineTo(490, 352);
    ctx.lineTo(660, 368);
    ctx.stroke();
  }

  if (preset === 'retak-memanjang') {
    ctx.strokeStyle = '#141416';
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.moveTo(355, 220);
    ctx.lineTo(368, 330);
    ctx.lineTo(350, 440);
    ctx.lineTo(364, 545);
    ctx.stroke();
  }

  const blob = await new Promise<Blob>((resolve, reject) => {
    canvas.toBlob(
      (b) => (b ? resolve(b) : reject(new Error('Gagal membuat gambar sampel.'))),
      'image/jpeg',
      0.88,
    );
  });

  return new File([blob], meta.filename, { type: 'image/jpeg' });
}

export function makeInvalidTextFile(): File {
  return new File(['bukan gambar valid untuk uji 400'], 'bukan_gambar.txt', {
    type: 'text/plain',
  });
}
