# RiverShift â€” Lower Brahmaputra Riverbank Monitoring & Erosion Analytics System

An AI-powered geospatial web application that uses multi-temporal Sentinel-2 satellite imagery, a custom-trained 6-band PyTorch U-Net segmentation model (`88.73%` test mIoU), and UTM Zone 46N vector analytics to monitor historical riverbank erosion, sediment accretion, and channel migration across **Dhubri**, **Goalpara**, and **Guwahati** (Assam, India).

---

## Project Architecture

```text
RiverShift/
â”œâ”€â”€ data/
â”‚   â”œâ”€â”€ aoi_boundaries/       # 15 km study reach polygons (GeoJSON)
â”‚   â”œâ”€â”€ audit_previews/       # Visual data integrity audit sheets & CSVs
â”‚   â”œâ”€â”€ processed_patches/    # Normalization stats & dataset manifest
â”‚   â””â”€â”€ analytics_results/    # Precomputed banklines, erosion/accretion GeoJSONs & hotspots
â”œâ”€â”€ models/
â”‚   â”œâ”€â”€ rivershift_unet_best.pth   # Trained 6-band U-Net weights
â”‚   â”œâ”€â”€ test_metrics.json          # U-Net vs. NDWI benchmark results
â”‚   â””â”€â”€ evaluation_report.png      # Training curves & test prediction visual
â”œâ”€â”€ src/
â”‚   â”œâ”€â”€ extract_gee_data.py        # Module 1: Google Earth Engine Sentinel-2 & DW pipeline
â”‚   â”œâ”€â”€ audit_and_remap_masks.py   # Module 2A: Data integrity audit & 3-class remapping
â”‚   â”œâ”€â”€ create_training_patches.py # Module 2B/2C: Morphological cleanup & 256x256 slicing
â”‚   â”œâ”€â”€ unet_model.py              # Module 3A: 6-band U-Net & Hybrid CE+Dice loss
â”‚   â”œâ”€â”€ train_and_evaluate.py      # Module 3B: Training loop & NDWI baseline evaluation
â”‚   â”œâ”€â”€ run_full_inference.py      # Module 4A: Overlapping sliding-window full-scene inference
â”‚   â”œâ”€â”€ erosion_analytics.py       # Module 4B: UTM 46N banklines, transects & hotspot engine
â”‚   â””â”€â”€ api_server.py              # Module 5: FastAPI REST & GeoJSON backend
â””â”€â”€ frontend/                      # Module 6: React + Vite + Tailwind + Leaflet Web Dashboard
```

---

## Quick Start for Team Members

### 1. Clone the Repository
```bash
git clone https://github.com/<YOUR-USERNAME>/RiverShift.git
cd RiverShift
```

### 2. Backend Setup (Python + Conda)
```bash
conda create -n rivershift python=3.10 -y
conda activate rivershift
conda install -c conda-forge earthengine-api rasterio geopandas shapely scipy matplotlib -y
pip install torch torchvision fastapi uvicorn
```

Start the FastAPI backend server on `http://127.0.0.1:8000`:
```bash
python -m uvicorn api_server:app --app-dir src --reload --port 8000
```

### 3. Frontend Setup (React + Vite + Leaflet)
Open a second terminal:
```bash
cd frontend
npm install
npm run dev
```
Open **`http://localhost:5173`** in your browser to launch the interactive RiverShift dashboard.

*(Note: Raw multi-band `.tif` satellite scenes and `.npy` training patches are excluded from Git via `.gitignore` and stored in our shared Google Drive folder. All precomputed GeoJSON layers, trained `.pth` model weights, and analytics JSONs are included directly in this repository so the web application runs out-of-the-box!)*
