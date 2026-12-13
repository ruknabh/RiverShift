import json
import pathlib
import ee

# ==============================================================================
# 1. INITIALIZE GOOGLE EARTH ENGINE
# ==============================================================================
# Replace with your actual Google Cloud Project ID
GEE_PROJECT_ID = 'rivershift-516615'

ee.Initialize(project=GEE_PROJECT_ID)
print(f"Initialized GEE with project: {GEE_PROJECT_ID}")

# ==============================================================================
# 2. LOAD EXACT DHUBRI 15KM AOI BOUNDARY
# ==============================================================================
aoi_path = pathlib.Path('data/aoi_boundaries/dhubri_15km.geojson')
with open(aoi_path, 'r', encoding='utf-8') as f:
    geojson_data = json.load(f)

dhubri_aoi = ee.Geometry(geojson_data['features'][0]['geometry'])
DRIVE_FOLDER = 'RiverShift_Exports'
OPTICAL_BANDS = ['B2', 'B3', 'B4', 'B8', 'B11']


def mask_s2_scl(image: ee.Image) -> ee.Image:
    """Identical SCL cloud & shadow mask used in the main extraction script."""
    scl = image.select('SCL')
    valid_mask = (scl.neq(0)
                  .And(scl.neq(1))
                  .And(scl.neq(3))
                  .And(scl.neq(7))
                  .And(scl.neq(8))
                  .And(scl.neq(9))
                  .And(scl.neq(10))
                  .And(scl.neq(11)))
    optical = image.select(OPTICAL_BANDS).multiply(0.0001)
    return optical.updateMask(valid_mask).copyProperties(image, ['system:time_start'])


def main():
    # --------------------------------------------------------------------------
    # TASK 1: Export missing dhubri_JRC_occurrence.tif
    # --------------------------------------------------------------------------
    jrc = ee.Image('JRC/GSW1_4/GlobalSurfaceWater').select('occurrence')
    task_jrc = ee.batch.Export.image.toDrive(
        image=jrc.clip(dhubri_aoi).toFloat(),
        description='dhubri_JRC_occurrence',
        folder=DRIVE_FOLDER,
        fileNamePrefix='dhubri_JRC_occurrence',
        region=dhubri_aoi,
        scale=30,
        crs='EPSG:4326',
        maxPixels=1e13
    )
    task_jrc.start()
    print("[QUEUED] Missing file 1/2 -> dhubri_JRC_occurrence.tif")

    # --------------------------------------------------------------------------
    # TASK 2: Export missing dhubri_S2_2021.tif
    # --------------------------------------------------------------------------
    s2_col = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
              .filterBounds(dhubri_aoi)
              .filterDate('2021-10-01', '2021-11-30')
              .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 35))
              .map(mask_s2_scl))

    count = s2_col.size().getInfo()
    print(f"Found {count} Sentinel-2 scenes for Dhubri (Oct-Nov 2021)")

    if count > 0:
        median_s2 = s2_col.median()
        ndwi = median_s2.normalizedDifference(['B3', 'B8']).rename('NDWI')
        s2_final = median_s2.addBands(ndwi).clip(dhubri_aoi).toFloat()

        task_s2 = ee.batch.Export.image.toDrive(
            image=s2_final,
            description='dhubri_S2_2021',
            folder=DRIVE_FOLDER,
            fileNamePrefix='dhubri_S2_2021',
            region=dhubri_aoi,
            scale=10,
            crs='EPSG:4326',
            maxPixels=1e13
        )
        task_s2.start()
        print("[QUEUED] Missing file 2/2 -> dhubri_S2_2021.tif")
    else:
        print("[WARNING] 0 scenes found with <35% cloud cover. Tell me and we will widen the date window!")

    print("\nCheck progress at: https://code.earthengine.google.com/tasks")


if __name__ == '__main__':
    main()