import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import json
import pathlib
import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.warp import calculate_default_transform, reproject, Resampling
from scipy import ndimage
import geopandas as gpd
from shapely.geometry import shape, LineString, Point, MultiPolygon
from shapely.ops import unary_union
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

# ==============================================================================
# CONFIGURATION
# ==============================================================================
PRED_DIR = pathlib.Path('data/unet_predictions')
ANALYTICS_DIR = pathlib.Path('data/analytics_results')

REACHES = ['dhubri', 'goalpara', 'guwahati']
YEARS = [2018, 2021, 2023, 2025]

# Key historical pairs to precompute (including 2021 vs 2025 for final demo)
COMPARISON_PAIRS = [
    (2018, 2021),
    (2021, 2023),
    (2023, 2025),
    (2021, 2025),
    (2018, 2025),
]

UTM_CRS = 'EPSG:32646'   # WGS 84 / UTM Zone 46N (exact metric CRS for Lower Assam)
WEB_CRS = 'EPSG:4326'    # Standard WGS84 Lat/Lon for GeoJSON & Leaflet web maps
MIN_CHANNEL_AREA_M2 = 150_000  # 0.15 km² minimum connected component to filter tiny inland ponds
NUM_TRANSECTS = 50


# ==============================================================================
# 1. REPROJECT RASTER TO METRIC UTM ZONE 46N (10M PIXELS)
# ==============================================================================
def load_pred_in_utm(tif_path: pathlib.Path):
    """Reprojects a WGS84 prediction GeoTIFF to metric UTM Zone 46N at 10m resolution."""
    with rasterio.open(tif_path) as src:
        transform, width, height = calculate_default_transform(
            src.crs, UTM_CRS, src.width, src.height, *src.bounds, resolution=10.0
        )
        utm_array = np.full((height, width), 255, dtype=np.uint8)
        reproject(
            source=rasterio.band(src, 1),
            destination=utm_array,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=transform,
            dst_crs=UTM_CRS,
            resampling=Resampling.nearest
        )
    return utm_array, transform


# ==============================================================================
# 2. CLEAN MAIN BRAHMAPUTRA CHANNEL & EXTRACT VECTOR BANKLINES
# ==============================================================================
def extract_main_river_mask(utm_pred: np.ndarray, largest_only: bool = False) -> np.ndarray:
    """
    Isolates the main Brahmaputra river water channels (Class 0).
    - If largest_only=False: keeps all connected river channels >= 0.15 km² (filters tiny ponds).
    - If largest_only=True: keeps ONLY the single largest connected main Brahmaputra channel
      so floodplain lakes (like Deepor Beel) do not skew outer bankline transect distances.
    """
    water_bin = (utm_pred == 0)
    labeled, num_features = ndimage.label(water_bin, structure=np.ones((3, 3), dtype=int))
    if num_features == 0:
        return water_bin

    counts = np.bincount(labeled.ravel())
    counts[0] = 0  # Ignore background label 0

    if largest_only:
        main_label = int(np.argmax(counts))
        return (labeled == main_label)

    min_pixels = int(MIN_CHANNEL_AREA_M2 / 100.0)  # Each pixel is 10m x 10m = 100 m²
    valid_labels = np.where(counts >= min_pixels)[0]
    clean_river = np.isin(labeled, valid_labels)
    return clean_river


def raster_mask_to_gdf(binary_mask: np.ndarray, transform, simplify_m: float = 15.0) -> gpd.GeoDataFrame:
    """Vectorizes a binary UTM raster mask into clean, simplified Shapely polygons."""
    mask_u8 = binary_mask.astype(np.uint8)
    geoms = []
    for geom_dict, val in shapes(mask_u8, mask=(mask_u8 == 1), transform=transform):
        if val == 1:
            poly = shape(geom_dict).buffer(0)
            if not poly.is_empty and poly.area >= 2500:  # >= 0.0025 km² (25 pixels)
                geoms.append(poly.simplify(simplify_m, preserve_topology=True))

    if not geoms:
        return gpd.GeoDataFrame(geometry=[], crs=UTM_CRS)
    return gpd.GeoDataFrame(geometry=geoms, crs=UTM_CRS)


def extract_banklines_geojson(river_gdf_utm: gpd.GeoDataFrame, reach: str, year: int, out_path: pathlib.Path):
    """Extracts vector riverbank boundary lines from water polygons and saves as WGS84 GeoJSON."""
    if river_gdf_utm.empty:
        return
    merged_poly = unary_union(river_gdf_utm.geometry)
    bankline_geom = merged_poly.boundary.simplify(15.0, preserve_topology=True)
    bank_gdf = gpd.GeoDataFrame(
        [{'reach': reach, 'year': year, 'water_area_km2': round(merged_poly.area / 1e6, 3)}],
        geometry=[bankline_geom],
        crs=UTM_CRS
    ).to_crs(WEB_CRS)
    bank_gdf.to_file(out_path, driver='GeoJSON')


# ==============================================================================
# 3. PERPENDICULAR TRANSECTS & BANKLINE DISPLACEMENT ANALYTICS
# ==============================================================================
def compute_transect_displacements(river_a_utm: gpd.GeoDataFrame, river_b_utm: gpd.GeoDataFrame):
    """
    Casts N=50 cross-river North-South transects across the main river corridor
    (Brahmaputra flows East-West across all 3 reaches) to measure northern & southern
    outer bankline shifts in meters and identify top erosion hotspots.
    """
    if river_a_utm.empty or river_b_utm.empty:
        return 0.0, 0.0, [], gpd.GeoDataFrame(geometry=[], crs=WEB_CRS)

    union_a = unary_union(river_a_utm.geometry)
    union_b = unary_union(river_b_utm.geometry)
    combined_bounds = unary_union([union_a, union_b]).bounds  # (minx, miny, maxx, maxy)
    minx, miny, maxx, maxy = combined_bounds

    # Sample 50 cross-sections evenly from West (minx) to East (maxx), trimming 5% edge buffer
    margin_x = (maxx - minx) * 0.05
    xs = np.linspace(minx + margin_x, maxx - margin_x, NUM_TRANSECTS)

    displacements = []
    transect_records = []

    for idx, x in enumerate(xs):
        cross_line = LineString([(x, miny - 500), (x, maxy + 500)])
        inter_a = cross_line.intersection(union_a)
        inter_b = cross_line.intersection(union_b)

        if inter_a.is_empty or inter_b.is_empty:
            continue

        # Outer northern bank = max Y; outer southern bank = min Y
        _, miny_a, _, maxy_a = inter_a.bounds
        _, miny_b, _, maxy_b = inter_b.bounds

        # Positive shift means river bank moved outward into land (erosion)
        north_erosion_m = max(0.0, maxy_b - maxy_a)
        south_erosion_m = max(0.0, miny_a - miny_b)

        # Skip rare side-chute cutoff jumps > 2,500 m so outer bank shift stays physically valid
        if north_erosion_m > 2500.0 or south_erosion_m > 2500.0:
            continue

        north_shift_signed = maxy_b - maxy_a
        south_shift_signed = miny_a - miny_b

        max_local_erosion = max(north_erosion_m, south_erosion_m)
        avg_abs_shift = 0.5 * (abs(north_shift_signed) + abs(south_shift_signed))
        displacements.append(avg_abs_shift)

        # Hotspot coordinate is located at whichever bank experienced larger erosion
        if north_erosion_m >= south_erosion_m:
            hotspot_pt = Point(x, maxy_b)
            bank_side = 'North Bank'
        else:
            hotspot_pt = Point(x, miny_b)
            bank_side = 'South Bank'

        transect_records.append({
            'transect_id': idx + 1,
            'bank_side': bank_side,
            'max_erosion_m': round(float(max_local_erosion), 1),
            'avg_shift_m': round(float(avg_abs_shift), 1),
            'geometry': hotspot_pt
        })

    if not displacements:
        return 0.0, 0.0, [], gpd.GeoDataFrame(geometry=[], crs=WEB_CRS)

    avg_disp = float(np.mean(displacements))
    max_disp = float(np.max([r['max_erosion_m'] for r in transect_records]))

    # Sort hotspots by maximum measured bank erosion
    sorted_records = sorted(transect_records, key=lambda r: r['max_erosion_m'], reverse=True)
    top_hotspots_gdf = gpd.GeoDataFrame(sorted_records[:5], crs=UTM_CRS).to_crs(WEB_CRS)
    top_hotspots_gdf['lon'] = top_hotspots_gdf.geometry.x.round(5)
    top_hotspots_gdf['lat'] = top_hotspots_gdf.geometry.y.round(5)

    hotspots_list = top_hotspots_gdf[['transect_id', 'bank_side', 'max_erosion_m', 'lat', 'lon']].to_dict(orient='records')
    return round(avg_disp, 1), round(max_disp, 1), hotspots_list, top_hotspots_gdf


# ==============================================================================
# 4. VISUAL CHANGE MAP GENERATOR (FOR PRESENTATION & REPORTS)
# ==============================================================================
def save_change_map_png(
    river_a: np.ndarray,
    river_b: np.ndarray,
    erosion_mask: np.ndarray,
    accretion_mask: np.ndarray,
    reach: str,
    year_a: int,
    year_b: int,
    stats: dict,
    out_png: pathlib.Path
):
    """Renders a high-contrast historical river change map (Stable Water, Erosion, Accretion)."""
    # Subsample by 2x for fast, clean plotting
    ra = river_a[::2, ::2]
    rb = river_b[::2, ::2]
    er = erosion_mask[::2, ::2]
    ac = accretion_mask[::2, ::2]

    canvas = np.zeros((*ra.shape, 3), dtype=np.float32)
    canvas[:, :] = [0.93, 0.94, 0.92]          # Background Land (Soft Off-White/Grey)
    canvas[ra & rb] = [0.12, 0.47, 0.71]       # Persistent River Channel (Deep Blue)
    canvas[er] = [0.89, 0.15, 0.17]            # Erosion: Land -> Water (Crimson Red)
    canvas[ac] = [0.17, 0.63, 0.35]            # Accretion: Water -> Land/Sand (Emerald Green)

    fig, ax = plt.subplots(figsize=(10, 9), dpi=150)
    ax.imshow(canvas)
    ax.set_title(
        f"RiverShift Change Detection — {reach.upper()} ({year_a} vs {year_b})\n"
        f"Erosion: {stats['erosion_area_km2']} km² | Accretion: {stats['accretion_area_km2']} km² | "
        f"Avg Shift: {stats['avg_displacement_m']} m (Max: {stats['max_displacement_m']} m)",
        fontsize=11, fontweight='bold'
    )
    ax.axis('off')

    legend_handles = [
        mpatches.Patch(color='#1f78b4', label=f'Persistent River Channel ({year_a} & {year_b})'),
        mpatches.Patch(color='#e3262b', label=f'Bank/Island Erosion (Land → Water: {stats["erosion_area_km2"]} km²)'),
        mpatches.Patch(color='#2ca059', label=f'Sediment Accretion (Water → Land: {stats["accretion_area_km2"]} km²)'),
        mpatches.Patch(color='#edece8', label='Unchanged Surrounding Land'),
    ]
    ax.legend(handles=legend_handles, loc='lower right', frameon=True, fontsize=9)

    plt.tight_layout()
    plt.savefig(out_png, bbox_inches='tight')
    plt.close(fig)


# ==============================================================================
# 5. MAIN ANALYTICS PIPELINE
# ==============================================================================
def analyze_reach_pair(reach: str, year_a: int, year_b: int, cached_utm: dict) -> dict:
    """Runs full erosion, accretion, and displacement comparison for any (reach, year_a, year_b)."""
    utm_a, transform = cached_utm[(reach, year_a)]
    utm_b, _ = cached_utm[(reach, year_b)]

    valid_both = (utm_a != 255) & (utm_b != 255)

    # Clean main Brahmaputra river water masks
    river_a = extract_main_river_mask(utm_a) & valid_both
    river_b = extract_main_river_mask(utm_b) & valid_both

    # Erosion = Was Non-Water (Land/Sand) in Year A, became Active River Water in Year B
    erosion_mask = (~river_a) & river_b & valid_both

    # Accretion = Was Active River Water in Year A, became Non-Water (Land/Sand) in Year B
    accretion_mask = river_a & (~river_b) & valid_both

    # Exact metric area calculations (each pixel in UTM 46N is 10m x 10m = 100 m² = 0.0001 km²)
    pixel_area_km2 = 100.0 / 1e6
    water_a_km2 = round(float(np.sum(river_a) * pixel_area_km2), 2)
    water_b_km2 = round(float(np.sum(river_b) * pixel_area_km2), 2)
    erosion_km2 = round(float(np.sum(erosion_mask) * pixel_area_km2), 2)
    accretion_km2 = round(float(np.sum(accretion_mask) * pixel_area_km2), 2)
    net_change_km2 = round(erosion_km2 - accretion_km2, 2)

    # Vectorize polygons for displacement transects & web GeoJSON export
    # Use largest_only=True for transects so isolated floodplain lakes don't distort bank shift
    main_a_gdf = raster_mask_to_gdf(extract_main_river_mask(utm_a, largest_only=True) & valid_both, transform)
    main_b_gdf = raster_mask_to_gdf(extract_main_river_mask(utm_b, largest_only=True) & valid_both, transform)
    avg_disp_m, max_disp_m, hotspots, hotspots_gdf = compute_transect_displacements(main_a_gdf, main_b_gdf)

    pair_dir = ANALYTICS_DIR / f"{reach}_{year_a}_vs_{year_b}"
    pair_dir.mkdir(parents=True, exist_ok=True)

    # Save GeoJSON vector layers for Leaflet map rendering
    erosion_gdf = raster_mask_to_gdf(erosion_mask, transform, simplify_m=15.0)
    if not erosion_gdf.empty:
        erosion_gdf['change_type'] = 'erosion'
        erosion_gdf.to_crs(WEB_CRS).to_file(pair_dir / 'erosion_zones.geojson', driver='GeoJSON')

    accretion_gdf = raster_mask_to_gdf(accretion_mask, transform, simplify_m=15.0)
    if not accretion_gdf.empty:
        accretion_gdf['change_type'] = 'accretion'
        accretion_gdf.to_crs(WEB_CRS).to_file(pair_dir / 'accretion_zones.geojson', driver='GeoJSON')

    if not hotspots_gdf.empty:
        hotspots_gdf.to_file(pair_dir / 'erosion_hotspots.geojson', driver='GeoJSON')

    summary = {
        'reach': reach,
        'year_a': year_a,
        'year_b': year_b,
        'water_extent_year_a_km2': water_a_km2,
        'water_extent_year_b_km2': water_b_km2,
        'erosion_area_km2': erosion_km2,
        'accretion_area_km2': accretion_km2,
        'net_water_gain_km2': net_change_km2,
        'avg_displacement_m': avg_disp_m,
        'max_displacement_m': max_disp_m,
        'top_hotspots': hotspots
    }

    with open(pair_dir / 'summary_stats.json', 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2)

    # Save visual PNG map for the primary 2021 vs 2025 comparison
    if (year_a, year_b) == (2021, 2025):
        save_change_map_png(
            river_a, river_b, erosion_mask, accretion_mask,
            reach, year_a, year_b, summary, pair_dir / f"change_map_{reach}_2021_2025.png"
        )

    return summary


def main():
    ANALYTICS_DIR.mkdir(parents=True, exist_ok=True)
    banklines_dir = ANALYTICS_DIR / 'banklines'
    banklines_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 84)
    print("RIVERSHIFT MODULE 4B: BANKLINE EXTRACTION & EROSION/ACCRETION ANALYTICS (UTM 46N)")
    print("=" * 84)

    # 1. Pre-load & reproject all 12 prediction rasters to UTM Zone 46N and export banklines
    cached_utm = {}
    for reach in REACHES:
        for year in YEARS:
            tif_path = PRED_DIR / f"{reach}_PRED_{year}.tif"
            utm_arr, transform = load_pred_in_utm(tif_path)
            cached_utm[(reach, year)] = (utm_arr, transform)

            river_mask = extract_main_river_mask(utm_arr)
            river_gdf = raster_mask_to_gdf(river_mask, transform)
            bank_out = banklines_dir / f"{reach}_bankline_{year}.geojson"
            extract_banklines_geojson(river_gdf, reach, year, bank_out)

    print(f"Exported 12 vector riverbank GeoJSONs to: {banklines_dir}\n")

    # 2. Run historical erosion, accretion & displacement analytics across all pairs
    all_summaries = []
    for reach in REACHES:
        for (ya, yb) in COMPARISON_PAIRS:
            stats = analyze_reach_pair(reach, ya, yb, cached_utm)
            all_summaries.append(stats)
            print(
                f"{reach:9s} | {ya}->{yb} | "
                f"Erosion: {stats['erosion_area_km2']:6.2f} km² | "
                f"Accretion: {stats['accretion_area_km2']:6.2f} km² | "
                f"Avg Shift: {stats['avg_displacement_m']:5.1f} m | "
                f"Max Shift: {stats['max_displacement_m']:6.1f} m"
            )

    master_json = ANALYTICS_DIR / 'all_comparisons_summary.json'
    with open(master_json, 'w', encoding='utf-8') as f:
        json.dump(all_summaries, f, indent=2)

    print("=" * 84)
    print(f"All vector GeoJSON layers, hotspots & change maps saved to: {ANALYTICS_DIR}")
    print("=" * 84)


if __name__ == '__main__':
    main()