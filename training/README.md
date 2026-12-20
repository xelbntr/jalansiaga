# JalanSiaga — Lightweight YOLO26 Training Guide

Fastest, smallest, and simplest path to train a **4-class YOLO26n** road damage detector (`D00`, `D10`, `D20`, `D40`) on your **RTX 5060 Ti** and drop it into `backend/models/yolo26.onnx`.

- **Peak disk usage:** ~6–12 GB temporary (delete `data/`, `runs/`, and `.venv/` after export)
- **Final file kept for the web app:** `backend/models/yolo26.onnx` (~6–10 MB)
- **Estimated training time:** ~20–45 minutes (`yolo26n`, 60 epochs, ~10k–12k images)

---

## Step 1 — Environment Setup (One-time, ~4–6 GB)

Run inside `training/` (kept completely separate from `backend/`):

```powershell
cd training
uv venv --python 3.12
.\.venv\Scripts\Activate.ps1

# 1. Install PyTorch with CUDA 12.8 FIRST (required for RTX 5060 Ti / Blackwell sm_120)
uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128

# 2. Install Ultralytics + ONNX export tools
uv pip install -r requirements.txt
```

*(On Linux/WSL2, activate with `source .venv/bin/activate`.)*

---

## Step 2 — Get a Small RDD2022 Dataset (~2–4 GB)

Pick whichever is easiest for you:
- **Option A (Simplest — Kaggle / Hugging Face YOLO format):** Download a pre-converted **RDD2022 YOLO** dataset (for example `"RDD2022 YOLO"` on Kaggle or `"rdd2022-yolo"` on Hugging Face), extract it into `training/data/raw/`, and **delete the `.zip` immediately** after extracting.
- **Option B (Raw RDD2022, 1–3 countries only):** Download/extract just **India** + **Japan** (and optionally **Czech**) into `training/data/raw/` — skip `Norway` and `China_Drone` to save space and speed up training.

Then run the zero-copy preparer (writes `train.txt` / `val.txt` / `test.txt` without duplicating images):

```powershell
python prepare_dataset.py --source data/raw --max-images 12000 --resize-inplace 640
```

This strictly remaps all labels to match `backend/app/engine/base.py`:
- `0`: `D00` (*Retak Memanjang* / Longitudinal Crack)
- `1`: `D10` (*Retak Melintang* / Transverse Crack)
- `2`: `D20` (*Retak Kulit Buaya* / Alligator Crack)
- `3`: `D40` (*Lubang Jalan* / Pothole)

---

## Step 3 — Smoke Test & Train (~20–45 min)

Quick ~1–2 minute sanity check (verifies CUDA 12.8 + dataset wiring):

```powershell
python train_yolo26.py --smoke
```

Full lightweight training run:

```powershell
python train_yolo26.py
```

*(Want slightly higher accuracy later? Run `python train_yolo26.py --model yolo26s.pt --name yolo26s_rdd_light`.)*

---

## Step 4 — Export to ONNX & Install Into Backend

```powershell
python export_onnx.py --weights runs/yolo26n_rdd_light/weights/best.pt --install
```

This exports the NMS-free end-to-end model, checks that the output shape matches `(1, N, 6)` for `Yolo26OnnxDetector`, benchmarks CPU latency, and copies it straight to `backend/models/yolo26.onnx`.

---

## Step 5 — Verify in JalanSiaga & Reclaim Disk Space

Start the backend from `backend/` (with default `ENGINE_MODE=auto` or explicit `ENGINE_MODE=onnx`) and open `http://127.0.0.1:8000/api/health` — confirm `"active_engine": "yolo26-onnx"`.

Once you're happy with the model (keep `best.pt` if you ever want to fine-tune again), you can delete the temporary training files to reclaim almost all disk space:

```powershell
Remove-Item -Recurse -Force data, runs, .venv
```
