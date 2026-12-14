# RiverShift
### Lower Brahmaputra Riverbank Monitoring & Erosion Analytics System

**An AI-powered geospatial platform for monitoring riverbank erosion, sediment accretion, and channel migration using multi-temporal satellite imagery.**

RiverShift is a geospatial monitoring and analytics system designed to study historical riverbank changes across three important reaches of the Lower Brahmaputra River in Assam, India: **Dhubri, Goalpara, and Guwahati**.

The system combines Sentinel-2 satellite imagery, a custom-trained six-band PyTorch U-Net segmentation model, and geospatial vector analytics to identify changes in river morphology over time. Its interactive web dashboard presents extracted banklines, erosion and accretion zones, displacement measurements, and erosion hotspots.

---

## 1. Project Overview

Riverbank erosion is a significant environmental challenge in the Brahmaputra basin. Continuous changes in river channels can affect settlements, agricultural land, infrastructure, and surrounding ecosystems.

Traditional monitoring methods often depend on field surveys and manual interpretation of satellite imagery. RiverShift explores an AI-assisted approach that combines remote sensing, semantic segmentation, and spatial analysis to make historical riverbank changes easier to examine.

### Study Areas

| Study Reach | Location |
|---|---|
| Dhubri | Dhuburir Char, Assam |
| Goalpara | Pancharatna, Assam |
| Guwahati | Saraighat–Pandu, Assam |

The study areas use defined reach boundaries for consistent satellite-image processing and spatial analysis.

### Key Capabilities

- Multi-temporal river monitoring using Sentinel-2 imagery.
- Six-band U-Net semantic segmentation.
- Three-class land-cover segmentation: Water, Exposed Sediment, and Surrounding Land.
- Historical riverbank extraction and comparison.
- Erosion and sediment accretion zone identification.
- Bank displacement measurement using geospatial transects.
- Erosion hotspot identification and ranking.
- Interactive GIS visualization and downloadable reports.

---

## 2. Technical Approach

RiverShift follows a modular geospatial machine-learning workflow.

### 2.1 Satellite Data Acquisition

Sentinel-2 Surface Reflectance imagery is used as the primary satellite data source.

The model uses six input channels:

| Channel | Description |
|---|---|
| B2 | Blue |
| B3 | Green |
| B4 | Red |
| B8 | Near Infrared |
| B11 | Short-wave Infrared |
| NDWI | Normalized Difference Water Index |

The imagery is processed to prepare consistent multi-band inputs for model training and inference.

### 2.2 Data Preparation

The preprocessing pipeline includes:

- Study-area boundary selection and clipping.
- Satellite-image preprocessing and normalization.
- Water and land-cover mask preparation.
- Three-class label remapping.
- Morphological cleanup of segmentation masks.
- Extraction of 256 × 256 training patches.
- Dataset validation and integrity auditing.

The segmentation classes are:

1. **Water** – River water bodies.
2. **Exposed Sediment** – Sandbars and exposed sediment surfaces.
3. **Land** – Surrounding terrestrial areas.

NoData pixels are represented separately during mask preparation.

### 2.3 Deep Learning Model

RiverShift uses a custom six-band **PyTorch U-Net** architecture for semantic segmentation.

| Model Specification | Configuration |
|---|---|
| Architecture | U-Net |
| Framework | PyTorch |
| Input channels | 6 |
| Output classes | 3 |
| Input patch size | 256 × 256 |
| Loss function | Hybrid Cross-Entropy + Dice Loss |
| Evaluation metric | Mean Intersection over Union (mIoU) |

The trained model generates pixel-level predictions that are subsequently used in the geospatial analytics pipeline.

### 2.4 Riverbank Change Analytics

The predicted segmentation outputs are used to derive water boundaries and compare river conditions across selected years.

The analytics pipeline includes:

- Water-boundary and bankline extraction.
- Historical bankline comparison.
- Erosion and accretion zone delineation.
- Transect-based displacement measurement.
- Hotspot identification and ranking.
- Area and displacement calculations in a projected coordinate system.

Spatial measurements use **UTM Zone 46N** to support metric-based calculations.

**Important:** Erosion and accretion measurements are derived from geospatial comparisons of historical water and non-water regions. They should be interpreted as changes detected between the selected observation dates, rather than as direct measurements of sediment volume.

---

## 3. Model Performance

The following results are the reported test-set evaluation metrics for the trained U-Net model.

### U-Net Test Performance

| Metric | Score |
|---|---:|
| Mean IoU (mIoU) | **88.73%** |
| Mean Dice (mDice) | **93.87%** |

### Class-wise Performance

| Class | IoU | Dice | Precision | Recall |
|---|---:|---:|---:|---:|
| Water | 89.30% | 94.35% | 93.25% | 95.47% |
| Exposed Sediment | 79.71% | 88.71% | 90.26% | 87.21% |
| Land | 97.17% | 98.56% | 98.75% | 98.38% |

### Comparison with NDWI Baseline

| Metric | U-Net (Water) | NDWI Baseline |
|---|---:|---:|
| IoU | 89.30% | 72.25% |
| Dice | 94.35% | 83.89% |
| Precision | 93.25% | 99.05% |
| Recall | 95.47% | 72.75% |

The U-Net achieves higher water-class IoU, Dice, and recall than the reported NDWI baseline on the test set. These results indicate improved water-region segmentation under the evaluated conditions.

*Note: These are the project's reported evaluation results. They should not be interpreted as a guarantee of equivalent performance across all locations, seasons, or satellite-image conditions.*

---

## 4. Project Architecture

```text
RiverShift/
│
├── data/
│   ├── aoi_boundaries/           # Study-area boundary polygons
│   ├── audit_previews/           # Data integrity audit sheets and CSVs
│   ├── processed_patches/        # Dataset manifests and normalization stats
│   └── analytics_results/        # Banklines, erosion/accretion layers and hotspots
│
├── models/
│   ├── rivershift_unet_best.pth  # Trained six-band U-Net weights
│   ├── test_metrics.json         # Model evaluation metrics
│   └── evaluation_report.png     # Training curves and prediction visualizations
│
├── src/
│   ├── extract_gee_data.py       # Module 1: Satellite data acquisition
│   ├── audit_and_remap_masks.py  # Module 2A: Data auditing and label remapping
│   ├── create_training_patches.py# Module 2B/2C: Mask cleanup and patch creation
│   ├── unet_model.py             # Module 3A: U-Net architecture and loss
│   ├── train_and_evaluate.py     # Module 3B: Model training and evaluation
│   ├── run_full_inference.py     # Module 4A: Full-scene model inference
│   ├── erosion_analytics.py      # Module 4B: Riverbank change analytics
│   └── api_server.py             # Module 5: FastAPI backend
│
├── frontend/                    # Module 6: React GIS dashboard
│
├── .gitignore
└── README.md
```

---

## 5. Web Application

The frontend is built using React and Vite, with Leaflet providing interactive geospatial visualization.

### Dashboard Modules

| Module | Description |
|---|---|
| Overview | Summary metrics, study-area selection, and reach comparison |
| GIS Explorer | Interactive map with historical banklines, erosion zones, accretion zones, and hotspots |
| Temporal Analysis | Comparison of river conditions between selected years |
| AI Model | Model architecture, evaluation metrics, and NDWI comparison |
| Hotspots | Ranked erosion hotspots and their geographic locations |
| Reports | Downloadable analytical reports and GeoJSON layers |

### Technology Stack

**Machine Learning and Geospatial Processing**
- Python
- PyTorch
- Google Earth Engine
- Rasterio
- GeoPandas
- Shapely
- SciPy
- NumPy
- Matplotlib

**Backend**
- FastAPI
- Uvicorn
- GeoJSON

**Frontend**
- React
- Vite
- JavaScript
- Tailwind CSS
- Leaflet
- React-Leaflet
- Lucide React
- Recharts

---

## 6. Installation and Setup

### Prerequisites

Ensure that the following tools are installed:

- Git
- Python 3.10
- Conda or Miniconda
- Node.js and npm

### Step 1: Clone the Repository

```bash
git clone https://github.com/ruknabh/RiverShift.git
cd RiverShift
```

### Step 2: Create the Python Environment

```bash
conda create -n rivershift python=3.10 -y
conda activate rivershift
```

Install the geospatial dependencies:

```bash
conda install -c conda-forge earthengine-api rasterio geopandas shapely scipy matplotlib -y
```

Install the machine-learning and backend dependencies:

```bash
pip install torch torchvision fastapi uvicorn numpy
```

If you are using a GPU, install the PyTorch build compatible with your CUDA version by following the official PyTorch installation instructions.

### Step 3: Start the Backend

From the repository root, run:

```bash
python -m uvicorn api_server:app --app-dir src --reload --port 8000
```

The backend will be available at:

- API: `http://127.0.0.1:8000`
- Interactive API documentation: `http://127.0.0.1:8000/docs`

### Step 4: Start the Frontend

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local development URL displayed by Vite, normally:

```text
http://localhost:5173
```

The frontend uses the Vite development-server proxy to communicate with the FastAPI backend.

---

## 7. API Reference

The FastAPI backend exposes the following endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Check backend availability |
| GET | `/api/metadata` | Retrieve study areas, supported years, and model metrics |
| GET | `/api/analyze` | Retrieve analytical results for a selected reach and year pair |
| GET | `/api/layers/{reach}/{year_a}/{year_b}` | Retrieve GeoJSON map layers |
| GET | `/api/export/geojson/{reach}/{year_a}/{year_b}/{layer_name}` | Export a selected GeoJSON layer |
| GET | `/api/export/report/{reach}/{year_a}/{year_b}` | Download an analytical report |

### Supported Study Areas

```text
dhubri
goalpara
guwahati
```

### Supported Observation Years

```text
2018
2021
2023
2025
```

### Example Analysis Request

```text
GET /api/analyze?reach=dhubri&year_a=2021&year_b=2025
```

The analysis endpoint returns available measurements such as:

- Water extent for both observation years.
- Erosion area.
- Accretion area.
- Net water extent change.
- Average bank displacement.
- Maximum bank displacement.
- Ranked erosion hotspots.

The availability of a particular year pair depends on the corresponding processed prediction and analytics files being present.

---

## 8. Data Availability

Large satellite datasets and intermediate machine-learning files are not intended to be committed to Git.

The project separates data into:

- **Shared or externally stored data:** Raw multi-band satellite GeoTIFF scenes and training patches.
- **Repository data:** Model weights, evaluation metrics, study-area boundaries, and precomputed analytical outputs, subject to the files included in the repository.

For a complete local deployment, ensure that the required processed rasters, prediction outputs, and analytics files are available in their expected directories.

**Note:** The web application serves precomputed model predictions and geospatial analytics through the API. Starting the backend does not automatically download satellite scenes or run model inference. Missing prediction or analytics files may result in unavailable layers or analysis requests.

Google Earth Engine authentication and access are required if you intend to execute the satellite-data acquisition pipeline.

---

## 9. Current Scope and Limitations

RiverShift currently focuses on historical riverbank change analysis across three selected reaches of the Lower Brahmaputra.

The current system:
- Compares selected observation years rather than providing continuous real-time monitoring.
- Uses precomputed segmentation and analytics outputs for dashboard visualization.
- Reports historical spatial changes and displacement-based hotspots.
- Does not provide a live satellite-data ingestion service or an operational early-warning system.
- Does not directly estimate sediment volume or predict future erosion with a validated forecasting model.

These distinctions are important when interpreting the results and considering future extensions.

---

## 10. Future Enhancements

Potential future development directions include:

- Automated satellite-data ingestion and scheduled monitoring.
- Expansion to additional reaches of the Brahmaputra basin.
- Integration of rainfall, discharge, elevation, and hydrological datasets.
- Explainable AI for geospatial segmentation and erosion analysis.
- Spatiotemporal machine-learning models for future bankline forecasting.
- Uncertainty estimation and confidence-aware hotspot mapping.
- Automated monitoring reports and alert generation.

---

## 11. Contributors

Developed as an academic and research-oriented geospatial machine-learning project.

**Repository:** [RiverShift – GitHub](https://github.com/ruknabh/RiverShift.git)

---

## 12. Acknowledgements

RiverShift builds upon open satellite remote-sensing data, open-source geospatial libraries, and deep-learning frameworks.

- [Google Earth Engine](https://earthengine.google.com/)
- [Copernicus Sentinel-2](https://dataspace.copernicus.eu/)
- [PyTorch](https://pytorch.org/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [React](https://react.dev/)
- [Leaflet](https://leafletjs.com/)

---

**RiverShift — Understanding the changing course of the Brahmaputra through AI and geospatial intelligence.**
