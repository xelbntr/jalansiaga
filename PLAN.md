# JalanSiaga — Full Implementation Plan

This document is the canonical project plan for **JalanSiaga** (PBL Artificial Intelligence, aligned with SDG 9). It covers building the web application first with a swappable AI inference interface (`MockDetector` → `Yolo26OnnxDetector`), followed by the **RTX 5060 Ti YOLO26** training and ONNX export pipeline.

---

## 1. System Architecture & Hardware Split

```mermaid
flowchart LR
    subgraph Desktop["Training Machine (RTX 5060 Ti)"]
        RDD["RDD2022 Dataset"] --> Train["Ultralytics YOLO26 Training (yolo26n / yolo26s)"]
        Train --> Export["Export ONNX (nms=False)"]
    end

    Export -- "Copy .onnx (~10-40 MB)" --> Models["backend/models/yolo26.onnx"]

    subgraph Laptop["Demo Laptop (CPU-Only Localhost)"]
        UI["Svelte 5 + Vite + Tailwind + Leaflet"] <-- "REST JSON / Multipart" --> API["FastAPI Backend"]
        API --> DB[("SQLite (jalansiaga.db)")]
        API --> Uploads["Local File Storage (uploads/)"]
        API --> Engine["RoadDamageDetector Interface"]
        Engine --> Mock["MockDetector (Dev / Fallback)"]
        Engine --> ONNX["Yolo26OnnxDetector (onnxruntime CPU)"]
        Models --> ONNX
    end
```

### Key Architectural Decisions
- **Single-Laptop Demo Reliability:** SQLite + local disk storage + CPU `onnxruntime` means zero external DBs, zero GPU dependencies on the laptop, and full functionality even without internet (aside from external OpenStreetMap tile rendering, handled gracefully).
- **Single-Process Option:** During development, Vite (`5173`) proxies `/api` and `/uploads` to FastAPI (`8000`). For campus demos, `npm run build` outputs `frontend/dist/`, which FastAPI can serve directly so only one command needs to run.
- **Swappable AI Engine:** `ENGINE_MODE=mock | onnx | auto` allows full UI/UX and scoring development immediately, then seamless drop-in of the trained YOLO26 `.onnx` file later.

---

## 2. Repository Structure

```text
jalansiaga/
├── GEMINI.md                     # Project ruleset & conventions
├── PLAN.md                       # Canonical full implementation plan
├── frontend/                     # Svelte 5 + Vite + TypeScript + Tailwind CSS
│   ├── src/
│   │   ├── lib/
│   │   │   ├── api.ts            # Typed FastAPI client
│   │   │   ├── types.ts          # Shared TypeScript interfaces
│   │   │   └── components/
│   │   │       ├── Navbar.svelte
│   │   │       ├── BBoxCanvas.svelte    # Photo + bounding-box overlay/editor
│   │   │       ├── MapPicker.svelte     # Leaflet click-to-pin + geolocation
│   │   │       ├── MapOverview.svelte   # Priority color-coded report pins
│   │   │       └── PriorityBadge.svelte
│   │   ├── routes/
│   │   │   ├── ReportPage.svelte        # Public upload + instant AI preview
│   │   │   ├── TrackPage.svelte         # Public tracking code lookup
│   │   │   ├── DashboardPage.svelte     # Officer KPIs, priority queue & map
│   │   │   ├── ReportDetailPage.svelte  # Officer verification & re-inspection
│   │   │   ├── InspectionsPage.svelte   # Upcoming / overdue re-inspections
│   │   │   └── SettingsPage.svelte      # Priority weight calibration
│   │   ├── App.svelte
│   │   └── main.ts
│   └── package.json
├── backend/                      # FastAPI + SQLModel/SQLite + ONNX Runtime
│   ├── app/
│   │   ├── main.py               # FastAPI app, CORS, static mounts
│   │   ├── config.py             # Env settings (ENGINE_MODE, MODEL_PATH, etc.)
│   │   ├── database.py           # SQLite connection & table initialization
│   │   ├── models.py             # SQLModel ORM tables
│   │   ├── schemas.py            # Pydantic request/response schemas
│   │   ├── scoring.py            # Weighted maintenance priority algorithm
│   │   ├── seed.py               # Sample Indonesian road damage data
│   │   ├── routers/
│   │   │   ├── reports.py
│   │   │   ├── inspections.py
│   │   │   └── settings.py
│   │   └── engine/
│   │       ├── base.py           # RoadDamageDetector ABC + Detection dataclass
│   │       ├── mock_detector.py  # Deterministic dev detector
│   │       └── onnx_detector.py  # YOLO26 NMS-free ONNX Runtime detector
│   ├── models/                   # Place yolo26n.onnx / yolo26s.onnx here
│   ├── uploads/                  # Stored road photos & follow-up photos
│   └── pyproject.toml
└── training/                     # (Phase 5) RTX 5060 Ti lightweight YOLO26 training scripts
    ├── README.md
    ├── requirements.txt
    ├── prepare_dataset.py        # Zero-copy YOLO/VOC -> 4-class RDD2022 light split
    ├── train_yolo26.py           # CUDA 12.8 YOLO26n/s training wrapper
    └── export_onnx.py            # NMS-free ONNX export, shape check & backend install
```

---

## 3. Database Schema (SQLite)

### `reports`
| Column | Type | Purpose |
| :--- | :--- | :--- |
| `id` | INTEGER PK | Internal report ID |
| `tracking_code` | TEXT UNIQUE | Public code (e.g., `JS-2026-0001`) |
| `reporter_name` | TEXT (nullable) | Optional citizen name/contact |
| `image_path` | TEXT | Relative path under `uploads/` |
| `image_width`, `image_height` | INTEGER | Original image dimensions for bbox rendering |
| `latitude`, `longitude` | REAL | GPS coordinates |
| `address` | TEXT | Road name / landmark description |
| `traffic_level` | TEXT | `rendah` \| `sedang` \| `tinggi` |
| `status` | TEXT | `pending_verification` \| `verified` \| `scheduled` \| `in_progress` \| `resolved` \| `rejected` |
| `ai_severity` | TEXT | Auto-computed: `rendah` \| `sedang` \| `berat` |
| `verified_severity` | TEXT (nullable) | Officer-confirmed/overridden severity |
| `priority_score` | REAL | Computed 0–100 score |
| `priority_tier` | TEXT | `kritis` \| `tinggi` \| `sedang` \| `rendah` |
| `officer_notes` | TEXT (nullable) | Verification / repair notes |
| `next_inspection_date` | DATE (nullable) | Scheduled follow-up inspection |
| `created_at` | DATETIME | Submission timestamp |
| `verified_at` | DATETIME (nullable) | Verification timestamp |
| `resolved_at` | DATETIME (nullable) | Resolution timestamp |

### `detections`
| Column | Type | Purpose |
| :--- | :--- | :--- |
| `id` | INTEGER PK | Detection ID |
| `report_id` | INTEGER FK | References `reports.id` |
| `source` | TEXT | `ai` \| `officer` |
| `damage_class` | TEXT | `D00` \| `D10` \| `D20` \| `D40` |
| `confidence` | REAL | Model confidence (`0.0–1.0`) or `1.0` for officer |
| `x1`, `y1`, `x2`, `y2` | REAL | Normalized bounding box (`0.0–1.0`) |
| `status` | TEXT | `active` \| `rejected` |

### `inspections`
| Column | Type | Purpose |
| :--- | :--- | :--- |
| `id` | INTEGER PK | Inspection record ID |
| `report_id` | INTEGER FK | References `reports.id` |
| `scheduled_date` | DATE | Target re-inspection date |
| `completed_date` | DATE (nullable) | Actual completion date |
| `condition_status` | TEXT (nullable) | `membaik` \| `stabil` \| `memburuk` |
| `followup_image_path` | TEXT (nullable) | Follow-up comparison photo |
| `inspector_name` | TEXT (nullable) | Officer name |
| `notes` | TEXT (nullable) | Inspection findings |

### `priority_config`
| Column | Type | Purpose |
| :--- | :--- | :--- |
| `id` | INTEGER PK | Singleton config (`id=1`) |
| `weight_severity` | REAL | Default `0.50` |
| `weight_traffic` | REAL | Default `0.30` |
| `weight_age` | REAL | Default `0.20` |
| `age_cap_days` | INTEGER | Days at which age factor maxes at 1.0 (default `30`) |
| `updated_at` | DATETIME | Last calibration update |

---

## 4. Domain Logic & Algorithms

### A. RDD2022 Damage Classes
| Code | English Label | Indonesian UI Label | Base Class Weight |
| :--- | :--- | :--- | :---: |
| `D40` | Pothole | Lubang Jalan | `1.00` |
| `D20` | Alligator Crack | Retak Kulit Buaya | `0.85` |
| `D10` | Transverse Crack | Retak Melintang | `0.60` |
| `D00` | Longitudinal Crack | Retak Memanjang | `0.50` |

### B. Weighted Maintenance Priority Formula
Each report receives a transparent score on a **0–100** scale:

$$\text{PriorityScore} = 100 \times \left( w_S \cdot S + w_T \cdot T + w_A \cdot A \right)$$

Where $w_S + w_T + w_A = 1.0$ (default: $w_S = 0.50$, $w_T = 0.30$, $w_A = 0.20$):
1. **Severity Factor ($S \in [0, 1]$):**
   - If officer-verified severity exists: `rendah = 0.35`, `sedang = 0.68`, `berat = 1.00`.
   - Otherwise, computed automatically from active detections: max class base weight + small bonus for damage count & bounding-box area coverage (clamped to `1.0`).
2. **Traffic Factor ($T \in [0, 1]$):**
   - `rendah` (jalan lingkungan) = `0.30`
   - `sedang` (jalan kolektor) = `0.65`
   - `tinggi` (jalan arteri/utama) = `1.00`
3. **Time Unaddressed Factor ($A \in [0, 1]$):**
   - For unresolved reports (`pending_verification`, `verified`, `scheduled`, `in_progress`):
     $$A = \min\left(1.0, \frac{\text{days\_elapsed}}{\text{age\_cap\_days}}\right)$$
   - Resolved/rejected reports keep historical score or drop from active priority queue.

**Priority Tiers:**
- `>= 75`: **Kritis** (Red)
- `55 – 74.9`: **Tinggi** (Orange)
- `35 – 54.9`: **Sedang** (Yellow)
- `< 35`: **Rendah** (Green/Slate)

---

## 5. Swappable AI Engine & YOLO26 ONNX Contract

### `RoadDamageDetector` Interface (`backend/app/engine/base.py`)
```python
class DetectionItem(BaseModel):
    damage_class: Literal["D00", "D10", "D20", "D40"]
    confidence: float
    x1: float  # normalized 0..1
    y1: float
    x2: float
    y2: float

class DetectionResult(BaseModel):
    engine: str                 # e.g., "mock" or "yolo26n-onnx"
    inference_ms: float
    image_width: int
    image_height: int
    detections: list[DetectionItem]
    suggested_severity: Literal["rendah", "sedang", "berat"]
```

### Two Implementations
1. **`MockDetector`:** Analyses image dimensions/hash deterministically to produce realistic sample detections (`D40`, `D20`, `D00`, `D10`) so every UI flow (bounding boxes, verification overrides, priority scoring) can be tested immediately.
2. **`Yolo26OnnxDetector`:**
   - Loads `backend/models/yolo26.onnx` via `onnxruntime.InferenceSession(..., providers=["CPUExecutionProvider"])`.
   - Preprocesses image using standard YOLO letterbox resize to `640x640`, RGB `[0, 1]` NCHW float32.
   - Parses YOLO26 NMS-free end-to-end output (`[1, N, 6]` → `[x1, y1, x2, y2, conf, cls_id]`), filters by confidence threshold (e.g., `0.25`), unscales boxes back to normalized `[0..1]` original image coordinates, and maps class index `0..3` → `D00, D10, D20, D40`.

---

## 6. REST API Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Engine status (`mock` vs `onnx`), model path, DB check |
| `POST` | `/api/detect-preview` | Run detector on uploaded photo without saving report |
| `POST` | `/api/reports` | Submit report (photo, lat/lng, address, traffic level, detections) |
| `GET` | `/api/reports` | List/filter reports sorted by `priority_score` or `created_at` |
| `GET` | `/api/reports/track/{code}` | Public tracking lookup by `tracking_code` |
| `GET` | `/api/reports/{id}` | Full report detail, detections, and inspection history |
| `PATCH` | `/api/reports/{id}/verify` | Officer Human-in-the-Loop verification, bbox edits, status & notes |
| `POST` | `/api/reports/{id}/inspections` | Schedule or complete a re-inspection (with optional follow-up photo) |
| `GET` | `/api/inspections` | List upcoming, overdue, and completed re-inspections |
| `GET` | `/api/settings/priority` | Fetch current priority weights |
| `PUT` | `/api/settings/priority` | Update weights and recalculate active report priorities |

---

## 7. Frontend UI Pages (Indonesian UX)

1. **`/` — Lapor Kerusakan Jalan (Public Reporting):**
   - Upload/drag-and-drop photo → runs `/api/detect-preview` automatically and draws color-coded bounding boxes on `<canvas>`.
   - Interactive Leaflet map to drop a pin (+ optional browser geolocation) + address input + traffic density selector (`Rendah / Sedang / Tinggi`).
   - Shows live preview of detected damage classes, estimated severity, and initial priority score before submission.
   - Displays generated **Kode Pelacakan** (e.g., `JS-2026-0001`) upon submission.
2. **`/lacak` — Lacak Status Laporan (Public Tracker):**
   - Search by Tracking Code to view status progress stepper (`Menunggu Verifikasi` → `Terverifikasi` → `Dijadwalkan` → `Dalam Perbaikan` → `Selesai`), verified damage summary, and scheduled re-inspection date.
3. **`/dashboard` — Dashboard Prioritas Petugas (Officer Dashboard):**
   - KPI summary cards (Laporan Aktif, Prioritas Kritis, Menunggu Verifikasi, Inspeksi Jatuh Tempo).
   - Split/toggle **Tabel Antrean Prioritas** + **Peta Sebaran Kerusakan** (Leaflet pins colored by priority tier).
   - Filters by status, damage class, traffic level, and priority tier.
4. **`/dashboard/laporan/:id` — Verifikasi & Tindak Lanjut (Officer Verification):**
   - Interactive bounding-box viewer where officers can toggle/reject AI boxes, add missing damage boxes manually, confirm/override severity & traffic level, update status, add field notes, and schedule a re-inspection date.
5. **`/dashboard/inspeksi` — Jadwal Inspeksi Ulang (Re-inspection Scheduler):**
   - Lists overdue and upcoming inspections; lets officers submit follow-up condition (`Membaik / Stabil / Memburuk`) and upload a comparison photo.
6. **`/dashboard/pengaturan` — Kalibrasi Bobot Prioritas (Weight Calibration):**
   - Sliders for Severity / Traffic / Time Unaddressed weights (auto-normalized to 100%) with a live preview showing how open reports re-rank before saving.

---

## 8. Phased Execution Plan

### Phase 1: Backend Core & Swappable Engine (Completed)
- [x] Initialize `backend/` using `uv`, FastAPI, SQLModel, Pillow, `onnxruntime`, `python-multipart`.
- [x] Implement SQLite models, `scoring.py`, `RoadDamageDetector` (`MockDetector` + `Yolo26OnnxDetector`), and all REST endpoints.
- [x] Add `seed.py` with realistic Indonesian road damage sample reports (e.g., Jakarta/Tangerang/Bandung coordinates, varied ages and severities) + generated sample road images for instant demo readiness.

### Phase 2: Frontend Shell & Public Flows (Completed)
- [x] Initialize `frontend/` with Vite + Svelte 5 + TypeScript + Tailwind CSS + Leaflet.
- [x] Build shared layout, typed API client, `BBoxCanvas`, `MapPicker`, Public Report + Status Tracker pages, Dashboard preview, and `/uji` interactive Backend Test Lab (20 live browser-to-API test scenarios).

### Phase 3: Officer Dashboard, Verification & Calibration (Completed)
- [x] Build Priority Queue dashboard + Leaflet overview map, Verification detail page (including manual bbox addition/rejection), Re-inspection page, and Weight Calibration page.
- [x] Configure Vite proxy (dev) and optional FastAPI static serving (demo mode).

### Phase 4: End-to-End Verification (Completed)
- [x] Run backend pytest/API checks covering detection preview, report creation, priority ranking, verification overrides, inspection logging, and weight recalculation.
- [x] Verify the full Svelte frontend + FastAPI stack end-to-end in a real browser.

### Phase 5: RTX 5060 Ti YOLO26 Training & ONNX Handoff (Scripts Ready)
- [x] Scaffold lightweight `training/` pipeline (`prepare_dataset.py`, `train_yolo26.py`, `export_onnx.py`, `requirements.txt`, `README.md`) targeting a zero-copy India + Japan + Czech RDD2022 subset (~12–15 GB peak temporary disk, 4-class `0: D00, 1: D10, 2: D20, 3: D40`).
- [ ] Run `yolo26s.pt` training on RTX 5060 Ti (CUDA 12.8+, `batch=32`, `epochs=60`), evaluate on held-out `test.txt` + Indonesian road photos, export ONNX to `backend/models/yolo26.onnx` (~38 MB), and confirm `active_engine: "yolo26-onnx"`.
