import csv
import pathlib
import numpy as np
import rasterio
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

# ==============================================================================
# CONFIGURATION
# ==============================================================================
RAW_S2_DIR = pathlib.Path('data/raw_sentinel')
REF_MASK_DIR = pathlib.Path('data/reference_masks')
CLEAN_MASK_DIR = pathlib.Path('data/clean_masks')
AUDIT_IMG_DIR = pathlib.Path('data/audit_previews')

REACHES = ['dhubri', 'goalpara', 'guwahati']
YEARS = [2018, 2021, 2023, 2025]

# RiverShift Standardized 3-Class Schema:
# 0 = Water
# 1 = Exposed Sediment / Sandbars (chars)
# 2 = Surrounding Land (vegetation, crops, urban/built)
# 255 = NoData / Masked Cloud Pixels
NODATA_VALUE = 255


def remap_dw_to_rivershift(dw_array: np.ndarray, valid_s2_mask: np.ndarray) -> np.ndarray:
    """
    Remaps raw Dynamic World classes (0-8) into RiverShift's 3-class schema:
      - DW 0 (water) -> 0 (Water)
      - DW 7 (bare)  -> 1 (Exposed Sediment / Sandbars)
      - DW 1,2,3,4,5,6,8 -> 2 (Surrounding Land)
    Any pixel invalid in Sentinel-2 (cloud-masked NaN) is assigned 255 (Ignore Index).
    """
    remapped = np.full(dw_array.shape, 2, dtype=np.uint8)
    remapped[dw_array == 0] = 0
    remapped[dw_array == 7] = 1
    remapped[~valid_s2_mask] = NODATA_VALUE
    return remapped


def save_audit_preview(
    s2_data: np.ndarray,
    clean_mask: np.ndarray,
    reach: str,
    year: int,
    out_path: pathlib.Path
) -> None:
    """
    Generates a high-resolution 3-panel visual inspection sheet:
      Panel 1: True Color RGB (Bands B4, B3, B2)
      Panel 2: NDWI Water Index (Band 6)
      Panel 3: Remapped 3-Class Mask (Water=Blue, Sediment=Sand/Yellow, Land=Green)
    """
    # Downsample by 2x for fast, crisp preview rendering
    s2_sub = s2_data[:, ::2, ::2]
    mask_sub = clean_mask[::2, ::2]

    # Stack RGB (B4=idx 2, B3=idx 1, B2=idx 0) and apply 2-98% contrast stretch
    rgb = np.stack([s2_sub[2], s2_sub[1], s2_sub[0]], axis=-1)
    rgb = np.nan_to_num(rgb, nan=0.0)
    p2, p98 = np.percentile(rgb[rgb > 0], (2, 98)) if np.any(rgb > 0) else (0.0, 0.3)
    rgb_stretched = np.clip((rgb - p2) / (p98 - p2 + 1e-6), 0.0, 1.0)

    ndwi = np.nan_to_num(s2_sub[5], nan=0.0)

    # Custom discrete colormap: 0=Blue (Water), 1=Gold (Sediment), 2=ForestGreen (Land), 255=Black (NoData)
    vis_mask = mask_sub.copy()
    vis_mask[vis_mask == NODATA_VALUE] = 3
    cmap = ListedColormap(['#1f77b4', '#f4d03f', '#27ae60', '#111111'])

    fig, axes = plt.subplots(1, 3, figsize=(18, 6), dpi=150)
    fig.suptitle(f"RiverShift Module 2A Audit — {reach.upper()} ({year})", fontsize=14, fontweight='bold')

    axes[0].imshow(rgb_stretched)
    axes[0].set_title("Sentinel-2 True Color (RGB)")
    axes[0].axis('off')

    im_ndwi = axes[1].imshow(ndwi, cmap='BrBG', vmin=-0.5, vmax=0.5)
    axes[1].set_title("NDWI (Green - NIR) / (Green + NIR)")
    axes[1].axis('off')
    plt.colorbar(im_ndwi, ax=axes[1], fraction=0.046, pad=0.04)

    axes[2].imshow(vis_mask, cmap=cmap, vmin=0, vmax=3, interpolation='nearest')
    axes[2].set_title("3-Class Mask (Blue=Water, Yellow=Sand, Green=Land)")
    axes[2].axis('off')

    plt.tight_layout()
    plt.savefig(out_path, bbox_inches='tight')
    plt.close(fig)


def main():
    CLEAN_MASK_DIR.mkdir(parents=True, exist_ok=True)
    AUDIT_IMG_DIR.mkdir(parents=True, exist_ok=True)

    report_rows = []
    print("=" * 75)
    print("RIVERSHIFT MODULE 2A: DATA INTEGRITY AUDIT & 3-CLASS MASK GENERATION")
    print("=" * 75)

    for reach in REACHES:
        for year in YEARS:
            s2_path = RAW_S2_DIR / f"{reach}_S2_{year}.tif"
            dw_path = REF_MASK_DIR / f"{reach}_DW_{year}.tif"

            if not s2_path.exists() or not dw_path.exists():
                print(f"[ERROR] Missing file pair for {reach} {year}!")
                continue

            with rasterio.open(s2_path) as s2_src, rasterio.open(dw_path) as dw_src:
                # 1. Verify exact spatial & dimensional alignment
                assert s2_src.shape == dw_src.shape, f"Shape mismatch: {s2_src.shape} vs {dw_src.shape}"
                assert s2_src.crs == dw_src.crs, f"CRS mismatch: {s2_src.crs} vs {dw_src.crs}"

                s2_data = s2_src.read()       # Shape: (6, H, W)
                dw_data = dw_src.read(1)      # Shape: (H, W)
                profile = dw_src.profile.copy()

            # 2. Identify valid pixels (no NaN or Inf across all 6 Sentinel-2 bands)
            valid_s2_mask = np.all(np.isfinite(s2_data), axis=0)
            total_pixels = valid_s2_mask.size
            nan_pct = 100.0 * (1.0 - np.sum(valid_s2_mask) / total_pixels)

            # 3. Remap Dynamic World into 3-Class Mask (0=Water, 1=Sediment, 2=Land, 255=NoData)
            clean_mask = remap_dw_to_rivershift(dw_data, valid_s2_mask)

            # 4. Save georeferenced 3-class mask for QGIS inspection & patch slicing
            clean_mask_path = CLEAN_MASK_DIR / f"{reach}_MASK3_{year}.tif"
            profile.update(dtype=rasterio.uint8, count=1, nodata=NODATA_VALUE, compress='lzw')
            with rasterio.open(clean_mask_path, 'w', **profile) as dst:
                dst.write(clean_mask, 1)

            # 5. Compute class distribution statistics
            valid_classes = clean_mask[clean_mask != NODATA_VALUE]
            n_valid = max(len(valid_classes), 1)
            water_pct = 100.0 * np.sum(valid_classes == 0) / n_valid
            sediment_pct = 100.0 * np.sum(valid_classes == 1) / n_valid
            land_pct = 100.0 * np.sum(valid_classes == 2) / n_valid

            print(
                f"{reach:9s} | {year} | NaN/Cloud: {nan_pct:5.2f}% | "
                f"Water: {water_pct:5.1f}% | Sediment: {sediment_pct:5.1f}% | Land: {land_pct:5.1f}%"
            )

            report_rows.append({
                'reach': reach,
                'year': year,
                'shape': f"{s2_data.shape[1]}x{s2_data.shape[2]}",
                'nan_cloud_pct': round(nan_pct, 2),
                'water_pct': round(water_pct, 2),
                'sediment_pct': round(sediment_pct, 2),
                'land_pct': round(land_pct, 2)
            })

            # 6. Render visual audit preview
            preview_path = AUDIT_IMG_DIR / f"audit_{reach}_{year}.png"
            save_audit_preview(s2_data, clean_mask, reach, year, preview_path)

    # Save CSV summary report
    csv_path = AUDIT_IMG_DIR / "dataset_audit_summary.csv"
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=report_rows[0].keys())
        writer.writeheader()
        writer.writerows(report_rows)

    print("=" * 75)
    print(f"Saved 12 georeferenced 3-class masks to: {CLEAN_MASK_DIR}")
    print(f"Saved 12 visual audit PNGs & CSV report to: {AUDIT_IMG_DIR}")
    print("=" * 75)


if __name__ == '__main__':
    main()