import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import json
import base64
import pathlib
from typing import Dict, Any
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse

# Import live geospatial analytics engine from Module 4B
from erosion_analytics import (
    PRED_DIR,
    ANALYTICS_DIR,
    REACHES,
    YEARS,
    load_pred_in_utm,
    extract_main_river_mask,
    analyze_reach_pair,
    save_change_map_png,
)

# ==============================================================================
# FASTAPI APP INITIALIZATION
# ==============================================================================
app = FastAPI(
    title="RiverShift Geospatial AI API",
    description="Backend API for Lower Brahmaputra Riverbank Monitoring & Erosion Analytics",
    version="1.0.0",
)

# Enable CORS so React / HTML frontend can communicate smoothly
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

REACH_CENTERS = {
    "dhubri": {"name": "Dhubri Reach (Dhuburir Char)", "lat": 26.057444, "lon": 89.974746, "zoom": 11},
    "goalpara": {"name": "Goalpara Reach (Pancharatna)", "lat": 26.200000, "lon": 90.550000, "zoom": 11},
    "guwahati": {"name": "Guwahati Reach (Saraighat-Pandu)", "lat": 26.185000, "lon": 91.680000, "zoom": 11},
}

# In-memory UTM raster cache for fast on-demand custom year comparisons
CACHED_UTM: Dict[tuple, Any] = {}


def get_cached_utm_for_pair(reach: str, year_a: int, year_b: int):
    """Loads and caches reprojected UTM 46N prediction rasters on demand."""
    for yr in (year_a, year_b):
        if (reach, yr) not in CACHED_UTM:
            tif_path = PRED_DIR / f"{reach}_PRED_{yr}.tif"
            if not tif_path.exists():
                raise HTTPException(status_code=404, detail=f"Prediction raster missing for {reach} {yr}")
            CACHED_UTM[(reach, yr)] = load_pred_in_utm(tif_path)
    return CACHED_UTM


def validate_inputs(reach: str, year_a: int, year_b: int) -> str:
    """Validates reach identifier and observation years."""
    reach = reach.lower().strip()
    if reach not in REACHES:
        raise HTTPException(status_code=400, detail=f"Invalid reach '{reach}'. Choose from {REACHES}")
    if year_a not in YEARS or year_b not in YEARS:
        raise HTTPException(status_code=400, detail=f"Invalid years. Choose from {YEARS}")
    if year_a == year_b:
        raise HTTPException(status_code=400, detail="Year A and Year B must be different for change detection.")
    return reach


def read_geojson_safe(path: pathlib.Path) -> dict:
    """Safely reads a GeoJSON file or returns an empty FeatureCollection."""
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"type": "FeatureCollection", "features": []}


# ==============================================================================
# API ENDPOINTS
# ==============================================================================
@app.get("/api/health")
def health_check():
    """Service liveness endpoint."""
    return {"status": "online", "service": "RiverShift Backend API", "reaches": REACHES, "years": YEARS}


@app.get("/api/metadata")
def get_metadata():
    """Returns study area coordinates, available years, and U-Net vs NDWI test benchmark."""
    metrics_path = pathlib.Path("models/test_metrics.json")
    model_metrics = {}
    if metrics_path.exists():
        with open(metrics_path, "r", encoding="utf-8") as f:
            model_metrics = json.load(f)

    return {
        "reaches": REACH_CENTERS,
        "years": YEARS,
        "model_benchmark": model_metrics,
    }


@app.get("/api/analyze")
def analyze_erosion(
    reach: str = Query(..., description="Reach name: dhubri, goalpara, or guwahati"),
    year_a: int = Query(..., description="Baseline year (e.g., 2021)"),
    year_b: int = Query(..., description="Comparison year (e.g., 2025)"),
):
    """Returns erosion, accretion, and bankline displacement metrics for (reach, year_a, year_b)."""
    reach = validate_inputs(reach, year_a, year_b)
    pair_dir = ANALYTICS_DIR / f"{reach}_{year_a}_vs_{year_b}"
    stats_file = pair_dir / "summary_stats.json"

    if stats_file.exists():
        with open(stats_file, "r", encoding="utf-8") as f:
            return json.load(f)

    # Run live UTM 46N computation if custom year pair wasn't precomputed
    cache = get_cached_utm_for_pair(reach, year_a, year_b)
    summary = analyze_reach_pair(reach, year_a, year_b, cache)
    return summary


@app.get("/api/layers/{reach}/{year_a}/{year_b}")
def get_map_layers(reach: str, year_a: int, year_b: int):
    """Returns all vector GeoJSON layers (banklines, erosion, accretion, hotspots) for Leaflet."""
    reach = validate_inputs(reach, year_a, year_b)
    pair_dir = ANALYTICS_DIR / f"{reach}_{year_a}_vs_{year_b}"

    # Ensure pair analytics exist
    if not (pair_dir / "summary_stats.json").exists():
        cache = get_cached_utm_for_pair(reach, year_a, year_b)
        analyze_reach_pair(reach, year_a, year_b, cache)

    banklines_dir = ANALYTICS_DIR / "banklines"
    bank_a_path = banklines_dir / f"{reach}_bankline_{year_a}.geojson"
    bank_b_path = banklines_dir / f"{reach}_bankline_{year_b}.geojson"

    return {
        "reach": reach,
        "year_a": year_a,
        "year_b": year_b,
        "bankline_a": read_geojson_safe(bank_a_path),
        "bankline_b": read_geojson_safe(bank_b_path),
        "erosion_zones": read_geojson_safe(pair_dir / "erosion_zones.geojson"),
        "accretion_zones": read_geojson_safe(pair_dir / "accretion_zones.geojson"),
        "hotspots": read_geojson_safe(pair_dir / "erosion_hotspots.geojson"),
    }


@app.get("/api/export/geojson/{reach}/{year_a}/{year_b}/{layer_name}")
def download_geojson_file(reach: str, year_a: int, year_b: int, layer_name: str):
    """Direct file download endpoint for GeoJSON spatial layers."""
    reach = validate_inputs(reach, year_a, year_b)
    pair_dir = ANALYTICS_DIR / f"{reach}_{year_a}_vs_{year_b}"
    file_map = {
        "erosion": pair_dir / "erosion_zones.geojson",
        "accretion": pair_dir / "accretion_zones.geojson",
        "hotspots": pair_dir / "erosion_hotspots.geojson",
        "bankline_a": ANALYTICS_DIR / "banklines" / f"{reach}_bankline_{year_a}.geojson",
        "bankline_b": ANALYTICS_DIR / "banklines" / f"{reach}_bankline_{year_b}.geojson",
    }
    target = file_map.get(layer_name)
    if not target or not target.exists():
        raise HTTPException(status_code=404, detail="Requested GeoJSON layer not found.")
    return FileResponse(
        path=target,
        filename=f"RiverShift_{reach}_{year_a}_{year_b}_{layer_name}.geojson",
        media_type="application/geo+json",
    )


@app.get("/api/export/report/{reach}/{year_a}/{year_b}", response_class=HTMLResponse)
def generate_printable_report(reach: str, year_a: int, year_b: int):
    """Generates an executive analytical report with map visual, stats, and hotspot table."""
    reach = validate_inputs(reach, year_a, year_b)
    pair_dir = ANALYTICS_DIR / f"{reach}_{year_a}_vs_{year_b}"
    stats_file = pair_dir / "summary_stats.json"

    if not stats_file.exists():
        cache = get_cached_utm_for_pair(reach, year_a, year_b)
        stats = analyze_reach_pair(reach, year_a, year_b, cache)
    else:
        with open(stats_file, "r", encoding="utf-8") as f:
            stats = json.load(f)

    # Ensure change map PNG exists for this pair
    png_path = pair_dir / f"change_map_{reach}_{year_a}_{year_b}.png"
    if not png_path.exists():
        cache = get_cached_utm_for_pair(reach, year_a, year_b)
        utm_a, _ = cache[(reach, year_a)]
        utm_b, _ = cache[(reach, year_b)]
        valid_both = (utm_a != 255) & (utm_b != 255)
        ra = extract_main_river_mask(utm_a) & valid_both
        rb = extract_main_river_mask(utm_b) & valid_both
        save_change_map_png(
            ra, rb, (~ra) & rb & valid_both, ra & (~rb) & valid_both,
            reach, year_a, year_b, stats, png_path
        )

    img_b64 = ""
    if png_path.exists():
        img_b64 = base64.b64encode(png_path.read_bytes()).decode("utf-8")

    hotspot_rows = "".join([
        f"<tr><td>#{h['transect_id']}</td><td>{h['bank_side']}</td><td><strong>{h['max_erosion_m']} m</strong></td><td>{h['lat']}, {h['lon']}</td></tr>"
        for h in stats.get("top_hotspots", [])
    ])

    html = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8"/>
  <title>RiverShift Report — {reach.upper()} ({year_a} vs {year_b})</title>
  <style>
    body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #1e293b; max-width: 960px; margin: 30px auto; padding: 0 20px; }}
    .header {{ border-bottom: 3px solid #0284c7; padding-bottom: 12px; margin-bottom: 24px; }}
    .header h1 {{ margin: 0; color: #0f172a; font-size: 24px; }}
    .header p {{ margin: 4px 0 0; color: #475569; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 24px; }}
    .kpi {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px; }}
    .kpi .label {{ font-size: 12px; text-transform: uppercase; color: #64748b; }}
    .kpi .val {{ font-size: 22px; font-weight: 700; margin-top: 4px; color: #0f172a; }}
    .erosion {{ color: #dc2626 !important; }}
    .accretion {{ color: #16a34a !important; }}
    .map-box {{ text-align: center; margin: 20px 0; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; }}
    .map-box img {{ max-width: 100%; height: auto; border-radius: 4px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 10px; text-align: left; font-size: 14px; }}
    th {{ background: #f1f5f9; }}
    @media print {{ .no-print {{ display: none; }} }}
  </style>
</head>
<body>
  <div class="header">
    <h1>RiverShift — Lower Brahmaputra Morphological Analysis Report</h1>
    <p>Study Reach: <strong>{REACH_CENTERS[reach]['name']}</strong> | Observation Window: <strong>Oct–Nov {year_a} vs Oct–Nov {year_b}</strong> | CRS: UTM Zone 46N (EPSG:32646)</p>
    <button class="no-print" onclick="window.print()" style="margin-top:10px;padding:8px 16px;background:#0284c7;color:#fff;border:none;border-radius:6px;cursor:pointer;">Print / Save as PDF</button>
  </div>
  <div class="kpi-grid">
    <div class="kpi"><div class="label">Estimated Erosion</div><div class="val erosion">{stats['erosion_area_km2']} km²</div></div>
    <div class="kpi"><div class="label">Estimated Accretion</div><div class="val accretion">{stats['accretion_area_km2']} km²</div></div>
    <div class="kpi"><div class="label">Avg Bankline Shift</div><div class="val">{stats['avg_displacement_m']} m</div></div>
    <div class="kpi"><div class="label">Max Measured Shift</div><div class="val">{stats['max_displacement_m']} m</div></div>
  </div>
  <div class="map-box">
    <img src="data:image/png;base64,{img_b64}" alt="Change Detection Map"/>
  </div>
  <h3>Top Measured Riverbank Erosion Hotspots</h3>
  <table>
    <thead><tr><th>Transect</th><th>Affected Bank</th><th>Measured Shift</th><th>Coordinates (Lat, Lon)</th></tr></thead>
    <tbody>{hotspot_rows}</tbody>
  </table>
</body>
</html>"""
    return HTMLResponse(content=html)