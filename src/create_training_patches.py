import csv
import json
import pathlib
import numpy as np
import rasterio
from scipy import ndimage
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

# ==============================================================================
# CONFIGURATION
# ==============================================================================
RAW_S2_DIR = pathlib.Path('data/raw_sentinel')
CLEAN_MASK_DIR = pathlib.Path('data/clean_masks')
PATCH_ROOT = pathlib.Path('data/processed_patches')

REACHES = ['dhubri', 'goalpara', 'guwahati']
YEARS = [2018, 2021, 2023, 2025]

# Strict Temporal Split (Prevents spatial data leakage across overlapping years)
SPLIT_MAP = {
    2018: 'train',
    2021: 'train',
    2023: 'val',
    2025: 'test'
}

PATCH_SIZE = 256
NODATA_VALUE = 255
MIN_ACTIVE_RIVER_PCT = 0.5   # Keep 100% of tiles with >= 0.5% Water or Sediment
BG_SAMPLE_RATE = 0.15        # Keep 15% of pure upland/land tiles as negative examples
RANDOM_SEED = 42


def refine_mask_morphology(mask: np.ndarray) -> np.ndarray:
    """
    Part 2B: Removes isolated single-pixel salt-and-pepper noise (< 4 connected pixels)
    from Water (0) and Sediment (1) classes while preserving real river channels and sandbars.
    """
    refined = mask.copy()
    structure = np.ones((3, 3), dtype=int)  # 8-connectivity

    for cls_id in [0, 1]:
        binary = (refined == cls_id)
        labeled, num_features = ndimage.label(binary, structure=structure)
        if num_features > 0:
            component_sizes = np.bincount(labeled.ravel())
            # Find components with fewer than 4 pixels (ignoring background label 0)
            small_labels = np.where((component_sizes < 4) & (np.arange(len(component_sizes)) > 0))[0]
            if len(small_labels) > 0:
                noise_mask = np.isin(labeled, small_labels)
                # Reassign tiny isolated speckles to surrounding Land (2)
                refined[noise_mask] = 2

    return refined


def save_sanity_grid(sample_records: list, out_path: pathlib.Path) -> None:
    """Renders a 4x2 visual sanity check of extracted 256x256 RGB + 3-Class Mask pairs."""
    if not sample_records:
        return

    n_samples = min(4, len(sample_records))
    cmap = ListedColormap(['#1f77b4', '#f4d03f', '#27ae60', '#111111'])

    fig, axes = plt.subplots(n_samples, 2, figsize=(8, 4 * n_samples), dpi=130)
    if n_samples == 1:
        axes = np.expand_dims(axes, axis=0)

    fig.suptitle("Module 2C Sanity Check: 256x256 Training Patches (RGB vs Refined Mask)", fontsize=12, fontweight='bold')

    for idx in range(n_samples):
        rec = sample_records[idx]
        img = np.load(rec['img_path'])    # (6, 256, 256)
        msk = np.load(rec['mask_path'])   # (256, 256)

        rgb = np.stack([img[2], img[1], img[0]], axis=-1)
        p2, p98 = np.percentile(rgb[rgb > 0], (2, 98)) if np.any(rgb > 0) else (0.0, 0.3)
        rgb_vis = np.clip((rgb - p2) / (p98 - p2 + 1e-6), 0.0, 1.0)

        vis_msk = msk.copy()
        vis_msk[vis_msk == NODATA_VALUE] = 3

        axes[idx, 0].imshow(rgb_vis)
        axes[idx, 0].set_title(f"{rec['patch_id']} ({rec['split'].upper()}) — RGB", fontsize=9)
        axes[idx, 0].axis('off')

        axes[idx, 1].imshow(vis_msk, cmap=cmap, vmin=0, vmax=3, interpolation='nearest')
        axes[idx, 1].set_title(f"Water: {rec['water_pct']}% | Sand: {rec['sediment_pct']}%", fontsize=9)
        axes[idx, 1].axis('off')

    plt.tight_layout()
    plt.savefig(out_path, bbox_inches='tight')
    plt.close(fig)


def main():
    rng = np.random.default_rng(RANDOM_SEED)

    # Create split directories
    for split in ['train', 'val', 'test']:
        (PATCH_ROOT / split / 'images').mkdir(parents=True, exist_ok=True)
        (PATCH_ROOT / split / 'masks').mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    sanity_samples = []

    # Running accumulators for channel-wise mean & std on TRAIN split only
    train_pixel_sum = np.zeros(6, dtype=np.float64)
    train_pixel_sq_sum = np.zeros(6, dtype=np.float64)
    train_pixel_count = 0

    print("=" * 78)
    print("RIVERSHIFT MODULE 2B & 2C: MASK REFINEMENT & 256x256 PATCH EXTRACTION")
    print("=" * 78)

    for reach in REACHES:
        for year in YEARS:
            split = SPLIT_MAP[year]
            s2_path = RAW_S2_DIR / f"{reach}_S2_{year}.tif"
            mask_path = CLEAN_MASK_DIR / f"{reach}_MASK3_{year}.tif"

            with rasterio.open(s2_path) as s2_src, rasterio.open(mask_path) as msk_src:
                s2_data = s2_src.read().astype(np.float32)  # (6, H, W)
                raw_mask = msk_src.read(1).astype(np.uint8) # (H, W)
                profile = msk_src.profile.copy()

            # Part 2B: Apply morphological speckle cleanup & save refined mask GeoTIFF
            refined_mask = refine_mask_morphology(raw_mask)
            with rasterio.open(mask_path, 'w', **profile) as dst:
                dst.write(refined_mask, 1)

            # Replace any residual NaNs in S2 bands with 0.0
            s2_data = np.nan_to_num(s2_data, nan=0.0, posinf=0.0, neginf=0.0)

            _, H, W = s2_data.shape
            n_rows = H // PATCH_SIZE
            n_cols = W // PATCH_SIZE

            kept_active = 0
            kept_bg = 0

            # Part 2C: Non-overlapping 256x256 grid slicing
            for r in range(n_rows):
                for c in range(n_cols):
                    y0, y1 = r * PATCH_SIZE, (r + 1) * PATCH_SIZE
                    x0, x1 = c * PATCH_SIZE, (c + 1) * PATCH_SIZE

                    img_patch = s2_data[:, y0:y1, x0:x1]
                    msk_patch = refined_mask[y0:y1, x0:x1]

                    valid_pixels = msk_patch[msk_patch != NODATA_VALUE]
                    if len(valid_pixels) < (PATCH_SIZE * PATCH_SIZE * 0.90):
                        continue  # Skip tiles with >10% NoData

                    n_val = len(valid_pixels)
                    water_pct = 100.0 * np.sum(valid_pixels == 0) / n_val
                    sediment_pct = 100.0 * np.sum(valid_pixels == 1) / n_val
                    land_pct = 100.0 * np.sum(valid_pixels == 2) / n_val
                    active_river_pct = water_pct + sediment_pct

                    # Balanced sampling filter
                    if active_river_pct >= MIN_ACTIVE_RIVER_PCT:
                        keep = True
                        kept_active += 1
                    elif rng.random() < BG_SAMPLE_RATE:
                        keep = True
                        kept_bg += 1
                    else:
                        keep = False

                    if not keep:
                        continue

                    patch_id = f"{reach}_{year}_r{r:02d}_c{c:02d}"
                    img_out = PATCH_ROOT / split / 'images' / f"{patch_id}.npy"
                    msk_out = PATCH_ROOT / split / 'masks' / f"{patch_id}.npy"

                    np.save(img_out, img_patch)
                    np.save(msk_out, msk_patch)

                    # Accumulate channel statistics strictly on TRAIN split
                    if split == 'train':
                        flat_bands = img_patch.reshape(6, -1).astype(np.float64)
                        train_pixel_sum += flat_bands.sum(axis=1)
                        train_pixel_sq_sum += (flat_bands ** 2).sum(axis=1)
                        train_pixel_count += flat_bands.shape[1]

                    rec = {
                        'patch_id': patch_id,
                        'split': split,
                        'reach': reach,
                        'year': year,
                        'row': r,
                        'col': c,
                        'water_pct': round(water_pct, 2),
                        'sediment_pct': round(sediment_pct, 2),
                        'land_pct': round(land_pct, 2),
                        'img_path': str(img_out),
                        'mask_path': str(msk_out)
                    }
                    manifest_rows.append(rec)

                    if active_river_pct > 25.0 and len(sanity_samples) < 4:
                        sanity_samples.append(rec)

            print(
                f"{reach:9s} | {year} [{split:5s}] | Grid: {n_rows}x{n_cols}={n_rows*n_cols:3d} | "
                f"Active River Patches: {kept_active:3d} | Background Patches: {kept_bg:2d}"
            )

    # Compute & save band normalization statistics (from TRAIN split only)
    band_means = (train_pixel_sum / train_pixel_count).tolist()
    band_stds = np.sqrt((train_pixel_sq_sum / train_pixel_count) - np.array(band_means) ** 2).tolist()

    norm_stats = {
        'band_names': ['B2_Blue', 'B3_Green', 'B4_Red', 'B8_NIR', 'B11_SWIR1', 'NDWI'],
        'mean': [round(x, 6) for x in band_means],
        'std': [round(x, 6) for x in band_stds],
        'num_classes': 3,
        'class_names': ['Water', 'Sediment', 'Land'],
        'ignore_index': NODATA_VALUE
    }
    stats_path = PATCH_ROOT / 'dataset_stats.json'
    with open(stats_path, 'w', encoding='utf-8') as f:
        json.dump(norm_stats, f, indent=2)

    # Save master CSV manifest
    manifest_path = PATCH_ROOT / 'patches_manifest.csv'
    with open(manifest_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=manifest_rows[0].keys())
        writer.writeheader()
        writer.writerows(manifest_rows)

    # Save visual sanity check PNG
    sanity_path = PATCH_ROOT / 'patch_sanity_check.png'
    save_sanity_grid(sanity_samples, sanity_path)

    # Print final summary across splits
    print("=" * 78)
    for sp in ['train', 'val', 'test']:
        sp_rows = [r for r in manifest_rows if r['split'] == sp]
        avg_w = np.mean([r['water_pct'] for r in sp_rows])
        avg_s = np.mean([r['sediment_pct'] for r in sp_rows])
        avg_l = np.mean([r['land_pct'] for r in sp_rows])
        print(
            f"SPLIT: {sp.upper():5s} | Total Patches: {len(sp_rows):3d} | "
            f"Avg Water: {avg_w:5.1f}% | Avg Sediment: {avg_s:5.1f}% | Avg Land: {avg_l:5.1f}%"
        )
    print("=" * 78)
    print(f"Saved normalization stats to: {stats_path}")
    print(f"Saved master manifest to:     {manifest_path}")
    print(f"Saved visual sanity check to: {sanity_path}")
    print("=" * 78)


if __name__ == '__main__':
    main()