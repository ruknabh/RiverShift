import json
import pathlib
import ee

# ==============================================================================
# 1. INITIALIZE GOOGLE EARTH ENGINE
# ==============================================================================
# Replace 'your-gee-project-id' with your actual Google Cloud Project ID
GEE_PROJECT_ID = 'rivershift-516615'

try:
    ee.Initialize(project=GEE_PROJECT_ID)
    print(f"Successfully initialized GEE with project: {GEE_PROJECT_ID}")
except Exception as e:
    print("Initialization failed. Running authentication...")
    ee.Authenticate()
    ee.Initialize(project=GEE_PROJECT_ID)

# ==============================================================================
# 2. CONFIGURATION & PARAMETERS
# ==============================================================================
# Three Lower Brahmaputra study reaches with a 15 km radius buffer (30 km diameter)
# Using 15 km gives rich braided river coverage while keeping file sizes manageable (~150-250 MB each)
BUFFER_RADIUS_METERS = 15000

STUDY_LOCATIONS = {
    'dhubri': {'lon': 89.974746, 'lat': 26.057444},     # Dhuburir Char, Dhubri
    'goalpara': {'lon': 90.550000, 'lat': 26.200000},   # Goalpara / Pancharatna Reach
    'guwahati': {'lon': 91.680000, 'lat': 26.185000},   # Guwahati / Saraighat-Pandu Reach
}

# Post-monsoon historical years for consistent seasonal comparison
YEARS = [2018, 2021, 2023, 2025]
START_MONTH_DAY = '-10-01'  # October 1
END_MONTH_DAY = '-11-30'    # November 30
CLOUD_LIMIT = 35            # Pre-filter scene cloud cover before strict pixel-level SCL masking

DRIVE_FOLDER = 'RiverShift_Exports'
AOI_SAVE_DIR = pathlib.Path('data/aoi_boundaries')

# 5 Optical Bands + 1 Computed Index = 6 Total Bands:
# B2 (Blue), B3 (Green), B4 (Red), B8 (NIR), B11 (SWIR1 - separates wet sand from water)
OPTICAL_BANDS = ['B2', 'B3', 'B4', 'B8', 'B11']

# ==============================================================================
# 3. HELPER FUNCTIONS (SCL CLOUD MASKING, NDWI, & DYNAMIC WORLD AVERAGING)
# ==============================================================================
def create_study_aois() -> dict:
    """Creates 15 km circular buffers in GEE and saves local GeoJSON boundaries for team sync."""
    AOI_SAVE_DIR.mkdir(parents=True, exist_ok=True)
    aois = {}
    for name, coords in STUDY_LOCATIONS.items():
        point = ee.Geometry.Point([coords['lon'], coords['lat']])
        # .bounds() creates a clean bounding box around the 15 km buffer for crisp raster edges
        buffer_geom = point.buffer(BUFFER_RADIUS_METERS).bounds()
        aois[name] = buffer_geom

        # Save exact boundary locally so Modules 4, 5, and 6 use the exact same coordinates
        geojson_data = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {"reach": name, "radius_m": BUFFER_RADIUS_METERS},
                "geometry": buffer_geom.getInfo()
            }]
        }
        out_file = AOI_SAVE_DIR / f"{name}_15km.geojson"
        with open(out_file, 'w', encoding='utf-8') as f:
            json.dump(geojson_data, f, indent=2)

    print(f"Saved exact 15 km AOI GeoJSONs to: {AOI_SAVE_DIR}\n")
    return aois


def mask_s2_scl(image: ee.Image) -> ee.Image:
    """
    Superior Scene Classification Layer (SCL) cloud & shadow masking.
    Excludes: 0=NoData, 1=Saturated, 3=CloudShadow, 7=LowProbCloud,
              8=MedProbCloud, 9=HighProbCloud, 10=Cirrus, 11=Snow/Ice
    """
    scl = image.select('SCL')
    valid_mask = (scl.neq(0)
                  .And(scl.neq(1))
                  .And(scl.neq(3))
                  .And(scl.neq(7))
                  .And(scl.neq(8))
                  .And(scl.neq(9))
                  .And(scl.neq(10))
                  .And(scl.neq(11)))

    # Select the 5 core optical bands and scale reflectance from 0-10000 to 0.0-1.0
    optical = image.select(OPTICAL_BANDS).multiply(0.0001)
    return optical.updateMask(valid_mask).copyProperties(image, ['system:time_start'])


def create_dw_label(dw_col: ee.ImageCollection, aoi: ee.Geometry) -> ee.Image:
    """
    Averages Dynamic World class probabilities across the time window and extracts
    the highest-probability class label (0=Water, 1=Trees, 2=Grass, 3=FloodedVeg,
    4=Crops, 5=Shrub, 6=Built, 7=Bare/Sand, 8=Snow).
    Exports ONLY the single uint8 label band to keep file sizes small (~15 MB instead of 600 MB).
    """
    prob_bands = [
        'water', 'trees', 'grass', 'flooded_vegetation',
        'crops', 'shrub_and_scrub', 'built', 'bare', 'snow_and_ice'
    ]
    mean_probs = dw_col.select(prob_bands).mean().clip(aoi)
    label_band = (mean_probs
                  .toArray()
                  .arrayArgmax()
                  .arrayGet([0])
                  .rename('DW_Label')
                  .toUint8())
    return label_band


# ==============================================================================
# 4. MAIN EXTRACTION PIPELINE
# ==============================================================================
def main():
    aois = create_study_aois()

    # 4A. Export static JRC Global Surface Water Occurrence (30m) per reach
    jrc = ee.Image('JRC/GSW1_4/GlobalSurfaceWater').select('occurrence')
    for reach_name, aoi in aois.items():
        task_jrc = ee.batch.Export.image.toDrive(
            image=jrc.clip(aoi).toFloat(),
            description=f'{reach_name}_JRC_occurrence',
            folder=DRIVE_FOLDER,
            fileNamePrefix=f'{reach_name}_JRC_occurrence',
            region=aoi,
            scale=30,
            crs='EPSG:4326',
            maxPixels=1e13
        )
        task_jrc.start()
        print(f"[QUEUED] JRC Reference -> {reach_name}_JRC_occurrence.tif")

    print("-" * 65)

    # 4B. Export Sentinel-2 (6 bands) & Dynamic World (1 clean uint8 label band) per year
    for reach_name, aoi in aois.items():
        for year in YEARS:
            start_date = f'{year}{START_MONTH_DAY}'
            end_date = f'{year}{END_MONTH_DAY}'

            # --- Sentinel-2 Harmonized Surface Reflectance ---
            s2_col = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
                      .filterBounds(aoi)
                      .filterDate(start_date, end_date)
                      .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', CLOUD_LIMIT))
                      .map(mask_s2_scl))

            s2_count = s2_col.size().getInfo()
            if s2_count == 0:
                print(f"[WARNING] No Sentinel-2 scenes for {reach_name} in {year}. Skipping...")
                continue

            median_s2 = s2_col.median()
            ndwi = median_s2.normalizedDifference(['B3', 'B8']).rename('NDWI')

            # Final 6-band stack: B2, B3, B4, B8, B11, NDWI
            s2_final = median_s2.addBands(ndwi).clip(aoi).toFloat()

            s2_name = f'{reach_name}_S2_{year}'
            task_s2 = ee.batch.Export.image.toDrive(
                image=s2_final,
                description=s2_name,
                folder=DRIVE_FOLDER,
                fileNamePrefix=s2_name,
                region=aoi,
                scale=10,
                crs='EPSG:4326',
                maxPixels=1e13
            )
            task_s2.start()
            print(f"[QUEUED] Sentinel-2 ({s2_count:2d} scenes, 6 bands) -> {s2_name}.tif")

            # --- Dynamic World V1 (Clean Probability-Averaged Label) ---
            dw_col = (ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
                      .filterBounds(aoi)
                      .filterDate(start_date, end_date))

            dw_count = dw_col.size().getInfo()
            if dw_count > 0:
                dw_label = create_dw_label(dw_col, aoi)
                dw_name = f'{reach_name}_DW_{year}'
                task_dw = ee.batch.Export.image.toDrive(
                    image=dw_label,
                    description=dw_name,
                    folder=DRIVE_FOLDER,
                    fileNamePrefix=dw_name,
                    region=aoi,
                    scale=10,
                    crs='EPSG:4326',
                    maxPixels=1e13
                )
                task_dw.start()
                print(f"[QUEUED] Dynamic World ({dw_count:2d} scenes, 1 band) -> {dw_name}.tif")
            else:
                print(f"[WARNING] No Dynamic World scenes for {reach_name} in {year}.")

    print("\n" + "=" * 65)
    print("ALL EXPORT TASKS SUBMITTED TO GOOGLE EARTH ENGINE!")
    print("Monitor live progress at: https://code.earthengine.google.com/tasks")
    print("=" * 65)


if __name__ == '__main__':
    main()