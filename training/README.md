# JalanSiaga — YOLO26s Training & Handoff Plan

End-to-end guide to train a **4-class `yolo26s`** road damage detector (`D00`, `D10`, `D20`, `D40`) on an **RTX 5060 Ti 16 GB** using the **India + Japan + Czech** street-level subset of **RDD2022**, evaluate it on a held-out test split, and deploy the ONNX model onto a CPU-only demo laptop.

### At a Glance
- **Target model:** `yolo26s.pt` (~9.5M params, ~38 MB ONNX, ~110–160 ms/photo on laptop CPU — feels instant for single-photo uploads with noticeably stronger thin-crack detection than `yolo26n`)
- **Dataset:** RDD2022 India + Japan + Czech (~1.77 GB zips → ~2.3 GB extracted → ~14.5k–15.5k annotated images after 10% background cap)
- **Peak temporary disk space:** ~12–15 GB (reclaimed back down to ~38 MB after cleanup)
- **Estimated total time:** ~45–65 minutes end-to-end (~30–45 min training)

---

### Prerequisites (Check Once on Your Desktop)
- **NVIDIA Driver:** Current driver supporting **CUDA 13.2+** and RTX 5060 Ti / Blackwell `sm_120`. Verify `CUDA Version: 13.2` (or newer) in the top-right corner of `nvidia-smi`.
- **Disk free space:** ~12–15 GB free on the drive holding this repo.
- **Tools:** `uv` installed (`uv` will automatically fetch Python 3.12 even if your system uses a newer Python).

---

### Step 1 — Set Up Isolated Training Environment (~3–6 min, ~6–8 GB incl. `uv` cache)

Run inside `training/` (kept completely separate from `backend/`):

```powershell
cd training
uv venv --python 3.12
.\.venv\Scripts\Activate.ps1

# 1. Install PyTorch CUDA 13.2 FIRST (for RTX 5060 Ti / Blackwell sm_120)
uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cu132

# 2. Install Ultralytics + ONNX export/verification packages
uv pip install -r requirements.txt
```

*(On Linux/WSL2, activate with `source .venv/bin/activate`.)*

Verify CUDA **and** real `sm_120` kernel execution (also confirms `requirements.txt` did not replace CUDA PyTorch with a CPU wheel):

```powershell
python -c "import torch; x = torch.randn(2, device='cuda') * 2; print(torch.__version__, torch.version.cuda, torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0), x.device)"
```

Expected output: CUDA build `13.2` (or newer), `NVIDIA GeForce RTX 5060 Ti`, `(12, 0)`, `cuda:0`.

---

### Step 2 — Download & Prepare the Dataset (~5–10 min, ~4 GB peak → ~2.3 GB extracted)

1. From the official **RDD2022 Figshare release** (DOI: `10.6084/m9.figshare.21431547`), download **only these 3 per-country zips** (~1.77 GB total):
   - `RDD2022_Japan.zip` (~1.02 GB)
   - `RDD2022_India.zip` (~502 MB)
   - `RDD2022_Czech.zip` (~245 MB)

   Extract them into `training/data/raw/` so you have `data/raw/India/`, `data/raw/Japan/`, and `data/raw/Czech/`, then **delete the `.zip` files immediately**.

   > **Why these 3 zips instead of the master zip or random Kaggle YOLO zips?**
   > - Skips `Norway` (~9.9 GB alone) and `China_Drone` (aerial shots that mismatch street-level reports).
   > - Many Kaggle/HF YOLO zips flatten all countries into one `train/images/` folder, which bypasses folder-based `--skip-countries` filtering.
   > - `prepare_dataset.py` natively converts the raw Pascal VOC XMLs with guaranteed canonical `D00/D10/D20/D40` class IDs.

2. Run `prepare_dataset.py` with **no image cap (`--max-images 0`)** and **no lossy resizing** (Japan/Czech are already `600×600` and India is `720×720`):

```powershell
python prepare_dataset.py `
  --source data/raw `
  --max-images 0 `
  --background-ratio 0.10
```

What to expect:
- **Zero image duplication:** writes `data/prepared/train.txt`, `val.txt`, `test.txt` (`80% / 15% / 5%` split) and `data/prepared/rdd2022_light.yaml`.
- **Unannotated test skip is normal:** seeing `~5,000+ skipped (no annotation)` simply means the script skipped the unannotated competition `test/` folders inside the country zips.
- **Strict 4-class remap** matching `backend/app/engine/base.py`:
  - `0`: `D00` (*Retak Memanjang* / Longitudinal Crack)
  - `1`: `D10` (*Retak Melintang* / Transverse Crack)
  - `2`: `D20` (*Retak Kulit Buaya* / Alligator Crack)
  - `3`: `D40` (*Lubang Jalan* / Pothole)
- **Save the printed `Splits:` and `Total box counts:`** for your final report.

---

### Step 3 — Smoke Test (~1 min)

Confirm `yolo26s.pt` downloads cleanly and CUDA `sm_120` + dataloading work before starting the full run:

```powershell
python train_yolo26.py --model yolo26s.pt --smoke --batch 32
```

Confirm it prints `sm_120` and completes 2 epochs with no errors.

---

### Step 4 — Train `yolo26s` (~30–45 min)

```powershell
python train_yolo26.py `
  --model yolo26s.pt `
  --epochs 60 `
  --imgsz 640 `
  --batch 32 `
  --workers 4 `
  --name yolo26s_rdd_light
```

Notes:
- `--batch 32` avoids AutoBatch probing overhead and gives clean generalization on ~12k training images.
- If the Windows dataloader ever stalls or hits RAM limits, rerun with `--workers 2`.
- If interrupted, resume cleanly from the last checkpoint:
  ```powershell
  python train_yolo26.py --resume --model runs/yolo26s_rdd_light/weights/last.pt
  ```
- **Outputs to keep for your report/slides:**
  - `runs/yolo26s_rdd_light/weights/best.pt` (~19–20 MB)
  - `runs/yolo26s_rdd_light/results.png`
  - `runs/yolo26s_rdd_light/confusion_matrix.png`
  - `runs/yolo26s_rdd_light/BoxPR_curve.png`
  - `runs/yolo26s_rdd_light/val_batch0_pred.jpg`

---

### Step 5 — Evaluate on Held-Out Test Split (~20–30 sec)

Evaluate on `test.txt` (images never seen during training or validation):

```powershell
yolo detect val `
  model=runs/yolo26s_rdd_light/weights/best.pt `
  data=data/prepared/rdd2022_light.yaml `
  split=test `
  imgsz=640
```

Record overall and per-class (`D00`, `D10`, `D20`, `D40`) **mAP50**, **mAP50-95**, **Precision**, and **Recall** for your final report.

---

### Step 6 — Export ONNX & Verify Backend Contract (~30 sec)

Run `export_onnx.py` to export the NMS-free end-to-end model, verify compatibility with `backend/app/engine/onnx_detector.py`, benchmark CPU latency, and install into the backend:

```powershell
python export_onnx.py --weights runs/yolo26s_rdd_light/weights/best.pt --install
```

Confirm it prints:
- Output tensor shape `(1, 300, 6)`
- `OK: Output contract matches backend/app/engine/onnx_detector.py`
- File size (~38 MB) and avg CPU inference ms/image
- Installed to `backend/models/yolo26.onnx`

---

### Step 7 — Laptop Handoff, Live Verification & Cleanup (~5–10 min)

1. **Before cleaning up the desktop, copy off:**
   - `backend/models/yolo26.onnx` *(gitignored — transfer via USB/Drive/LAN into the laptop's `backend/models/yolo26.onnx`)*
   - `runs/yolo26s_rdd_light/weights/best.pt` *(optional backup)*
   - Report charts (`results.png`, `confusion_matrix.png`, `BoxPR_curve.png`, `val_batch0_pred.jpg`)
   - **5–8 demo photos** picked from `data/prepared/test.txt` + **2–3 real Indonesian road photos**

2. **On the demo laptop**, start the backend from `backend/` (default `ENGINE_MODE=auto` or explicit `ENGINE_MODE=onnx`) and verify:
   - `GET http://127.0.0.1:8000/api/health` → confirm `"active_engine": "yolo26-onnx"`
   - Open `/` and test your demo photos + run `/uji`

3. **Optional desktop cleanup** (once verified on the laptop — deactivate `.venv` first so Windows releases file locks):

```powershell
deactivate
Remove-Item -Recurse -Force data, runs, .venv
Remove-Item -ErrorAction SilentlyContinue yolo26*.pt
# Optional: also reclaim ~2.5 GB of cached PyTorch wheels
uv cache clean
```
