---
description: JalanSiaga project ruleset, approved tech stack, architecture boundaries, and domain conventions.
---

# JalanSiaga Project Ruleset

## 0. Mandatory Plan Alignment
- **Always read [PLAN.md](file:///c:/code/college/ai/jalansiaga/PLAN.md) at the start of every task/session** before planning, editing, or scaffolding code in this repository, so architecture, database schemas, API contracts, and milestones remain strictly consistent.
- Whenever a major architectural decision, schema, or milestone status changes, update `PLAN.md` to keep it accurate.

## 1. Project Identity & Goal
- **Project:** JalanSiaga — AI-powered road damage detection and preventive maintenance prioritization web application (PBL Artificial Intelligence, aligned with SDG 9).
- **Hardware Split:**
  - **Training:** Executed separately on a desktop GPU (**RTX 5060 Ti**, PyTorch with CUDA 13.2+ for Blackwell `sm_120`) using the **RDD2022** dataset.
  - **Runtime / Demo:** Runs locally on a **laptop (CPU-only)** with zero mandatory cloud or paid hosting dependencies.

## 2. Approved Tech Stack
- **Frontend (`frontend/`):** **Svelte 5 + Vite + TypeScript + Tailwind CSS + Leaflet** (OpenStreetMap).
  - Pure client-side SPA; **do not** introduce Next.js or SSR frameworks.
  - Production builds (`frontend/dist/`) may be served statically by FastAPI so demos can run as a single local process.
- **Backend (`backend/`):** **Python + FastAPI + SQLite + SQLModel/SQLAlchemy** (managed with `uv`).
  - Persist data in a local SQLite database (`backend/jalansiaga.db`) and uploaded photos in `backend/uploads/`.
- **AI Inference Engine (`backend/app/engine/`):** **ONNX Runtime (`onnxruntime`)** on CPU, targeting **YOLO26** (`yolo26n` / `yolo26s`) exported as NMS-free ONNX (`format="onnx", nms=False`).
  - Keep the web backend free of heavy PyTorch/CUDA runtime requirements where possible; inference relies on `.onnx` weights placed in `backend/models/`.

## 3. Architectural Boundaries
- **Swappable AI Engine:** All routes and services must interact with the detector exclusively through the `RoadDamageDetector` interface (`MockDetector` when developing/testing without weights, `Yolo26OnnxDetector` when `.onnx` weights are loaded, controlled by `ENGINE_MODE`).
- **Human-in-the-Loop:** AI detection and priority scores are decision-support recommendations. Officers must always be able to verify, adjust, or reject detected damage and hold final authority over repair actions and statuses.
- **Offline-Resilient Local Demo:** Core workflows (image upload, AI inference, SQLite persistence, priority scoring, verification, re-inspection scheduling) must work fully offline on localhost. Only map tiles depend on network access, with graceful UI handling if offline.

## 4. Domain Standards (Proposal Alignment)
- **RDD2022 Damage Classes (4 Classes):**
  - `D00` — Longitudinal Crack (*Retak Memanjang*)
  - `D10` — Transverse Crack (*Retak Melintang*)
  - `D20` — Alligator Crack (*Retak Kulit Buaya*)
  - `D40` — Pothole (*Lubang Jalan*)
- **Maintenance Priority Factors:**
  1. **Damage Severity ($S$):** Derived from damage class, bounding-box coverage/count, and officer-verified severity (`Rendah` / `Sedang` / `Berat`).
  2. **Traffic Intensity ($T$):** Road/traffic level (`Rendah` / `Sedang` / `Tinggi`).
  3. **Time Unaddressed ($A$):** Days elapsed while the report remains unresolved.
  - Priority weights ($w_S, w_T, w_A$) must remain configurable and persisted so they can be calibrated and evaluated with officer feedback.
- **Report Lifecycle Statuses:**
  - `Pending Verification` → `Verified` → `Scheduled` → `In Progress` → `Resolved` (or `Rejected`).
- **Language Convention:**
  - User-facing UI copy, labels, and seeded sample descriptions should use clear **Indonesian** (matching the proposal and local users/officers), unless explicitly requested otherwise.
  - Source code identifiers, database columns, and API JSON keys should use consistent **English** `snake_case` / `camelCase`.

## 5. Code Quality & Workflow Rules
- Keep training scripts (`training/`) decoupled from the web app (`frontend/` and `backend/`).
- Validate both backend API logic and frontend build/runtime behavior after changes; never mock away real integration boundaries during verification without stating scope clearly.
- Preserve existing comments/docstrings unrelated to changes.
