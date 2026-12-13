import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import json
import time
import pathlib
import numpy as np
import rasterio
import torch
import torch.nn.functional as F
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

from unet_model import RiverShiftUNet

# ==============================================================================
# CONFIGURATION
# ==============================================================================
RAW_S2_DIR = pathlib.Path('data/raw_sentinel')
PATCH_STATS_PATH = pathlib.Path('data/processed_patches/dataset_stats.json')
WEIGHTS_PATH = pathlib.Path('models/rivershift_unet_best.pth')
OUT_PRED_DIR = pathlib.Path('data/unet_predictions')

REACHES = ['dhubri', 'goalpara', 'guwahati']
YEARS = [2018, 2021, 2023, 2025]

PATCH_SIZE = 256
STRIDE = 128          # 50% overlap eliminates tile-edge grid seams
NODATA_VALUE = 255


def predict_full_scene(
    model: torch.nn.Module,
    s2_data: np.ndarray,
    mean: np.ndarray,
    std: np.ndarray,
    device: torch.device
) -> np.ndarray:
    """
    Runs overlapping sliding-window U-Net probability averaging across an entire
    (6, H, W) satellite scene and returns a clean (H, W) uint8 class map:
      0 = Water | 1 = Exposed Sediment | 2 = Surrounding Land | 255 = NoData
    """
    valid_mask = np.all(np.isfinite(s2_data), axis=0)
    s2_clean = np.nan_to_num(s2_data, nan=0.0, posinf=0.0, neginf=0.0)

    # Normalize bands using training set statistics
    norm_img = (s2_clean - mean) / (std + 1e-6)
    _, H, W = norm_img.shape

    # Pad image so sliding window covers every border pixel cleanly
    pad_h = (STRIDE - (H - PATCH_SIZE) % STRIDE) % STRIDE
    pad_w = (STRIDE - (W - PATCH_SIZE) % STRIDE) % STRIDE
    padded = np.pad(norm_img, ((0, 0), (0, pad_h), (0, pad_w)), mode='reflect')
    _, pH, pW = padded.shape

    prob_accum = np.zeros((3, pH, pW), dtype=np.float32)
    weight_accum = np.zeros((1, pH, pW), dtype=np.float32)

    # Smooth 2D cosine/tent window weights so tile centers blend seamlessly
    win_1d = np.hanning(PATCH_SIZE) + 0.1
    win_2d = np.outer(win_1d, win_1d).astype(np.float32)

    patches = []
    coords = []
    for y in range(0, pH - PATCH_SIZE + 1, STRIDE):
        for x in range(0, pW - PATCH_SIZE + 1, STRIDE):
            patches.append(padded[:, y:y + PATCH_SIZE, x:x + PATCH_SIZE])
            coords.append((y, x))

    batch_size = 16
    model.eval()
    with torch.no_grad():
        for i in range(0, len(patches), batch_size):
            batch_np = np.stack(patches[i:i + batch_size], axis=0)
            batch_t = torch.from_numpy(batch_np).to(device)
            probs = F.softmax(model(batch_t), dim=1).cpu().numpy()

            for j, (y, x) in enumerate(coords[i:i + batch_size]):
                prob_accum[:, y:y + PATCH_SIZE, x:x + PATCH_SIZE] += probs[j] * win_2d
                weight_accum[:, y:y + PATCH_SIZE, x:x + PATCH_SIZE] += win_2d

    avg_probs = prob_accum[:, :H, :W] / np.maximum(weight_accum[:, :H, :W], 1e-6)
    pred_mask = np.argmax(avg_probs, axis=0).astype(np.uint8)
    pred_mask[~valid_mask] = NODATA_VALUE
    return pred_mask


def save_scene_comparison(s2_data: np.ndarray, pred_mask: np.ndarray, reach: str, year: int, out_png: pathlib.Path):
    """Saves a side-by-side full-scene RGB vs U-Net Prediction PNG."""
    s2_sub = s2_data[:, ::2, ::2]
    pred_sub = pred_mask[::2, ::2].copy()
    pred_sub[pred_sub == NODATA_VALUE] = 3

    rgb = np.stack([s2_sub[2], s2_sub[1], s2_sub[0]], axis=-1)
    rgb = np.nan_to_num(rgb, nan=0.0)
    p2, p98 = np.percentile(rgb[rgb > 0], (2, 98)) if np.any(rgb > 0) else (0.0, 0.3)
    rgb_vis = np.clip((rgb - p2) / (p98 - p2 + 1e-6), 0.0, 1.0)

    cmap = ListedColormap(['#1f77b4', '#f4d03f', '#27ae60', '#111111'])
    fig, axes = plt.subplots(1, 2, figsize=(12, 6), dpi=140)
    axes[0].imshow(rgb_vis)
    axes[0].set_title(f"{reach.upper()} ({year}) — Sentinel-2 RGB")
    axes[0].axis('off')

    axes[1].imshow(pred_sub, cmap=cmap, vmin=0, vmax=3, interpolation='nearest')
    axes[1].set_title(f"{reach.upper()} ({year}) — U-Net 3-Class Map")
    axes[1].axis('off')

    plt.tight_layout()
    plt.savefig(out_png, bbox_inches='tight')
    plt.close(fig)


def main():
    OUT_PRED_DIR.mkdir(parents=True, exist_ok=True)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    with open(PATCH_STATS_PATH, 'r', encoding='utf-8') as f:
        stats = json.load(f)
    mean = np.array(stats['mean'], dtype=np.float32).reshape(6, 1, 1)
    std = np.array(stats['std'], dtype=np.float32).reshape(6, 1, 1)

    ckpt = torch.load(WEIGHTS_PATH, map_location=device, weights_only=True)
    base_filters = ckpt.get('base_filters', 24)
    model = RiverShiftUNet(in_channels=6, num_classes=3, base_filters=base_filters).to(device)
    model.load_state_dict(ckpt['model_state_dict'])

    print("=" * 78)
    print(f"RIVERSHIFT MODULE 4A: FULL-SCENE U-NET INFERENCE (Device: {device})")
    print("=" * 78)

    for reach in REACHES:
        for year in YEARS:
            t0 = time.time()
            s2_path = RAW_S2_DIR / f"{reach}_S2_{year}.tif"
            out_tif = OUT_PRED_DIR / f"{reach}_PRED_{year}.tif"

            with rasterio.open(s2_path) as src:
                s2_data = src.read().astype(np.float32)
                profile = src.profile.copy()

            pred_mask = predict_full_scene(model, s2_data, mean, std, device)

            profile.update(dtype=rasterio.uint8, count=1, nodata=NODATA_VALUE, compress='lzw')
            with rasterio.open(out_tif, 'w', **profile) as dst:
                dst.write(pred_mask, 1)

            w_pct = 100.0 * np.mean(pred_mask == 0)
            s_pct = 100.0 * np.mean(pred_mask == 1)
            l_pct = 100.0 * np.mean(pred_mask == 2)
            print(
                f"{reach:9s} | {year} ({time.time()-t0:4.1f}s) -> Saved {out_tif.name} | "
                f"Water: {w_pct:5.1f}% | Sand: {s_pct:5.1f}% | Land: {l_pct:5.1f}%"
            )

            # Save full-scene visual PNG for the unseen 2025 test year
            if year == 2025:
                save_scene_comparison(s2_data, pred_mask, reach, year, OUT_PRED_DIR / f"preview_{reach}_2025.png")

    print("=" * 78)
    print(f"All 12 georeferenced U-Net GeoTIFF predictions saved to: {OUT_PRED_DIR}")
    print("=" * 78)


if __name__ == '__main__':
    main()