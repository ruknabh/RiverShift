import json
import time
import pathlib
import numpy as np
import torch
from torch.utils.data import DataLoader
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

# Import dataset, U-Net architecture, and hybrid loss from Part 3A
from unet_model import RiverShiftDataset, RiverShiftUNet, HybridSegmentationLoss

# ==============================================================================
# CONFIGURATION
# ==============================================================================
PATCH_ROOT = pathlib.Path('data/processed_patches')
MODEL_DIR = pathlib.Path('models')
BEST_WEIGHTS_PATH = MODEL_DIR / 'rivershift_unet_best.pth'
METRICS_JSON_PATH = MODEL_DIR / 'test_metrics.json'
REPORT_PLOT_PATH = MODEL_DIR / 'evaluation_report.png'

# Optimized for fast, accurate local CPU training (~12-15 mins for 20 epochs)
BATCH_SIZE = 16
EPOCHS = 20
LEARNING_RATE = 1e-3
WEIGHT_DECAY = 1e-4
BASE_FILTERS = 24
NUM_CLASSES = 3
IGNORE_INDEX = 255
CLASS_NAMES = ['Water', 'Sediment', 'Land']


# ==============================================================================
# METRICS COMPUTATION (IoU, DICE, PRECISION, RECALL)
# ==============================================================================
def compute_confusion_counts(preds: np.ndarray, targets: np.ndarray, num_classes: int = 3):
    """Accumulates TP, FP, FN per class while ignoring mask index 255."""
    valid = (targets != IGNORE_INDEX)
    preds = preds[valid]
    targets = targets[valid]

    tp = np.zeros(num_classes, dtype=np.int64)
    fp = np.zeros(num_classes, dtype=np.int64)
    fn = np.zeros(num_classes, dtype=np.int64)

    for c in range(num_classes):
        p_c = (preds == c)
        t_c = (targets == c)
        tp[c] = np.sum(p_c & t_c)
        fp[c] = np.sum(p_c & (~t_c))
        fn[c] = np.sum((~p_c) & t_c)

    return tp, fp, fn


def summarize_metrics(tp: np.ndarray, fp: np.ndarray, fn: np.ndarray) -> dict:
    """Computes per-class and macro-averaged IoU, Dice (F1), Precision, and Recall."""
    eps = 1e-6
    iou = tp / (tp + fp + fn + eps)
    dice = (2 * tp) / (2 * tp + fp + fn + eps)
    precision = tp / (tp + fp + eps)
    recall = tp / (tp + fn + eps)

    results = {
        'mIoU': round(float(np.mean(iou)) * 100, 2),
        'mDice': round(float(np.mean(dice)) * 100, 2),
        'per_class': {}
    }
    for idx, name in enumerate(CLASS_NAMES):
        results['per_class'][name] = {
            'IoU': round(float(iou[idx]) * 100, 2),
            'Dice': round(float(dice[idx]) * 100, 2),
            'Precision': round(float(precision[idx]) * 100, 2),
            'Recall': round(float(recall[idx]) * 100, 2)
        }
    return results


# ==============================================================================
# TRAINING & VALIDATION EPOCH LOOPS
# ==============================================================================
def train_one_epoch(model, loader, optimizer, criterion, device):
    model.train()
    running_loss = 0.0
    for imgs, masks in loader:
        imgs, masks = imgs.to(device), masks.to(device)
        optimizer.zero_grad()
        logits = model(imgs)
        loss = criterion(logits, masks)
        loss.backward()
        optimizer.step()
        running_loss += loss.item() * imgs.size(0)
    return running_loss / len(loader.dataset)


@torch.no_grad()
def evaluate_model(model, loader, criterion, device):
    model.eval()
    running_loss = 0.0
    total_tp = np.zeros(NUM_CLASSES, dtype=np.int64)
    total_fp = np.zeros(NUM_CLASSES, dtype=np.int64)
    total_fn = np.zeros(NUM_CLASSES, dtype=np.int64)

    for imgs, masks in loader:
        imgs, masks = imgs.to(device), masks.to(device)
        logits = model(imgs)
        loss = criterion(logits, masks)
        running_loss += loss.item() * imgs.size(0)

        preds = torch.argmax(logits, dim=1).cpu().numpy()
        targets = masks.cpu().numpy()
        tp, fp, fn = compute_confusion_counts(preds, targets, NUM_CLASSES)
        total_tp += tp
        total_fp += fp
        total_fn += fn

    avg_loss = running_loss / len(loader.dataset)
    metrics = summarize_metrics(total_tp, total_fp, total_fn)
    return avg_loss, metrics


# ==============================================================================
# CLASSICAL NDWI BASELINE BENCHMARK ON UNSEEN TEST SET
# ==============================================================================
def evaluate_ndwi_baseline(test_ds: RiverShiftDataset) -> dict:
    """
    Evaluates traditional remote-sensing threshold (NDWI > 0.0 -> Water) on the
    exact same unseen 2025 test patches for a direct apples-to-apples comparison.
    """
    ndwi_mean = float(test_ds.mean[5, 0, 0])
    ndwi_std = float(test_ds.std[5, 0, 0])

    w_tp = w_fp = w_fn = 0
    for idx in range(len(test_ds)):
        img_norm, mask_t = test_ds[idx]
        # Un-normalize Band 5 (NDWI) back to physical [-1, 1] scale
        ndwi_raw = img_norm[5].numpy() * (ndwi_std + 1e-6) + ndwi_mean
        target = mask_t.numpy()

        valid = (target != IGNORE_INDEX)
        pred_water = (ndwi_raw > 0.0) & valid
        true_water = (target == 0) & valid

        w_tp += int(np.sum(pred_water & true_water))
        w_fp += int(np.sum(pred_water & (~true_water)))
        w_fn += int(np.sum((~pred_water) & true_water))

    eps = 1e-6
    iou = w_tp / (w_tp + w_fp + w_fn + eps)
    dice = (2 * w_tp) / (2 * w_tp + w_fp + w_fn + eps)
    prec = w_tp / (w_tp + w_fp + eps)
    rec = w_tp / (w_tp + w_fn + eps)

    return {
        'Water_IoU': round(iou * 100, 2),
        'Water_Dice': round(dice * 100, 2),
        'Water_Precision': round(prec * 100, 2),
        'Water_Recall': round(rec * 100, 2)
    }


# ==============================================================================
# VISUAL EVALUATION REPORT GENERATOR
# ==============================================================================
@torch.no_grad()
def save_evaluation_report(model, test_ds, history, device):
    """Generates training curves + 4 qualitative test predictions (RGB | Ground Truth | U-Net)."""
    model.eval()
    cmap = ListedColormap(['#1f77b4', '#f4d03f', '#27ae60', '#111111'])

    # Select 4 diverse test patches containing substantial river & sandbar morphology
    chosen_indices = []
    for i in range(len(test_ds)):
        _, msk = test_ds[i]
        m_np = msk.numpy()
        water_frac = np.mean(m_np == 0)
        sand_frac = np.mean(m_np == 1)
        if water_frac > 0.15 and sand_frac > 0.05:
            chosen_indices.append(i)
        if len(chosen_indices) == 4:
            break
    if len(chosen_indices) < 4:
        chosen_indices = list(range(min(4, len(test_ds))))

    fig = plt.figure(figsize=(15, 12), dpi=140)
    gs = fig.add_gridspec(4, 4, width_ratios=[1.3, 1, 1, 1])

    # Left column: Loss & Validation mIoU curves
    ax_loss = fig.add_subplot(gs[:2, 0])
    epochs_x = range(1, len(history['train_loss']) + 1)
    ax_loss.plot(epochs_x, history['train_loss'], label='Train Loss', marker='o', markersize=3)
    ax_loss.plot(epochs_x, history['val_loss'], label='Val Loss', marker='s', markersize=3)
    ax_loss.set_title("Training & Validation Loss", fontweight='bold')
    ax_loss.set_xlabel("Epoch")
    ax_loss.set_ylabel("Hybrid Loss")
    ax_loss.grid(True, alpha=0.3)
    ax_loss.legend()

    ax_iou = fig.add_subplot(gs[2:, 0])
    ax_iou.plot(epochs_x, history['val_miou'], label='Val Mean IoU (%)', color='#2ca02c', marker='o', markersize=3)
    ax_iou.plot(epochs_x, history['val_water_iou'], label='Val Water IoU (%)', color='#1f77b4', linestyle='--')
    ax_iou.plot(epochs_x, history['val_sand_iou'], label='Val Sandbar IoU (%)', color='#d4ac0d', linestyle='--')
    ax_iou.set_title("Validation Segmentation IoU", fontweight='bold')
    ax_iou.set_xlabel("Epoch")
    ax_iou.set_ylabel("IoU (%)")
    ax_iou.grid(True, alpha=0.3)
    ax_iou.legend()

    # Right 3 columns: Qualitative 2025 Test Predictions
    mean_rgb = test_ds.mean[:3].reshape(3, 1, 1)
    std_rgb = test_ds.std[:3].reshape(3, 1, 1)

    for row_idx, ds_idx in enumerate(chosen_indices):
        img_norm, gt_t = test_ds[ds_idx]
        pred_logits = model(img_norm.unsqueeze(0).to(device))
        pred_np = torch.argmax(pred_logits, dim=1).squeeze(0).cpu().numpy()
        gt_np = gt_t.numpy()

        # Reconstruct stretched RGB for visualization
        raw_bgr = img_norm[:3].numpy() * (std_rgb + 1e-6) + mean_rgb
        rgb = np.stack([raw_bgr[2], raw_bgr[1], raw_bgr[0]], axis=-1)
        p2, p98 = np.percentile(rgb[rgb > 0], (2, 98)) if np.any(rgb > 0) else (0.0, 0.3)
        rgb_vis = np.clip((rgb - p2) / (p98 - p2 + 1e-6), 0.0, 1.0)

        gt_vis = gt_np.copy()
        gt_vis[gt_vis == IGNORE_INDEX] = 3
        pred_vis = pred_np.copy()
        pred_vis[gt_np == IGNORE_INDEX] = 3

        ax1 = fig.add_subplot(gs[row_idx, 1])
        ax2 = fig.add_subplot(gs[row_idx, 2])
        ax3 = fig.add_subplot(gs[row_idx, 3])

        ax1.imshow(rgb_vis)
        ax2.imshow(gt_vis, cmap=cmap, vmin=0, vmax=3, interpolation='nearest')
        ax3.imshow(pred_vis, cmap=cmap, vmin=0, vmax=3, interpolation='nearest')

        if row_idx == 0:
            ax1.set_title("2025 Test RGB", fontweight='bold')
            ax2.set_title("Ground Truth Mask", fontweight='bold')
            ax3.set_title("U-Net Prediction", fontweight='bold')

        for ax in (ax1, ax2, ax3):
            ax.axis('off')

    fig.suptitle("RiverShift Module 3B — U-Net Training & Unseen 2025 Test Evaluation", fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(REPORT_PLOT_PATH, bbox_inches='tight')
    plt.close(fig)


# ==============================================================================
# MAIN EXECUTION
# ==============================================================================
def main():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    print("=" * 80)
    print(f"RIVERSHIFT MODULE 3B: U-NET TRAINING & BENCHMARKING (Device: {device})")
    print("=" * 80)

    train_ds = RiverShiftDataset(split='train', patch_root=str(PATCH_ROOT), augment=True)
    val_ds = RiverShiftDataset(split='val', patch_root=str(PATCH_ROOT), augment=False)
    test_ds = RiverShiftDataset(split='test', patch_root=str(PATCH_ROOT), augment=False)

    train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)

    model = RiverShiftUNet(in_channels=6, num_classes=NUM_CLASSES, base_filters=BASE_FILTERS).to(device)
    criterion = HybridSegmentationLoss(class_weights=[1.2, 2.5, 0.6], ignore_index=IGNORE_INDEX).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=EPOCHS, eta_min=1e-5)

    best_val_miou = -1.0
    history = {'train_loss': [], 'val_loss': [], 'val_miou': [], 'val_water_iou': [], 'val_sand_iou': []}

    start_time = time.time()
    for epoch in range(1, EPOCHS + 1):
        ep_start = time.time()
        train_loss = train_one_epoch(model, train_loader, optimizer, criterion, device)
        val_loss, val_metrics = evaluate_model(model, val_loader, criterion, device)
        scheduler.step()

        val_miou = val_metrics['mIoU']
        w_iou = val_metrics['per_class']['Water']['IoU']
        s_iou = val_metrics['per_class']['Sediment']['IoU']

        history['train_loss'].append(train_loss)
        history['val_loss'].append(val_loss)
        history['val_miou'].append(val_miou)
        history['val_water_iou'].append(w_iou)
        history['val_sand_iou'].append(s_iou)

        saved_flag = ""
        if val_miou > best_val_miou:
            best_val_miou = val_miou
            torch.save({
                'epoch': epoch,
                'model_state_dict': model.state_dict(),
                'base_filters': BASE_FILTERS,
                'val_miou': val_miou
            }, BEST_WEIGHTS_PATH)
            saved_flag = "  <-- [SAVED BEST]"

        print(
            f"Epoch {epoch:02d}/{EPOCHS:02d} ({time.time()-ep_start:4.1f}s) | "
            f"Train Loss: {train_loss:.4f} | Val Loss: {val_loss:.4f} | "
            f"Val mIoU: {val_miou:5.2f}% (Water: {w_iou:5.2f}%, Sand: {s_iou:5.2f}%){saved_flag}"
        )

    total_mins = (time.time() - start_time) / 60.0
    print("=" * 80)
    print(f"Training completed in {total_mins:.1f} minutes. Best Val mIoU: {best_val_miou:.2f}%")
    print("=" * 80)

    # Load best checkpoint and run final evaluation on completely unseen 2025 TEST SET
    checkpoint = torch.load(BEST_WEIGHTS_PATH, map_location=device, weights_only=True)
    model.load_state_dict(checkpoint['model_state_dict'])
    _, test_metrics = evaluate_model(model, test_loader, criterion, device)
    ndwi_baseline = evaluate_ndwi_baseline(test_ds)

    print("\nFINAL UNSEEN 2025 TEST SET RESULTS (360 PATCHES ACROSS ALL 3 REACHES)")
    print("-" * 80)
    print(f"U-Net Overall Mean IoU : {test_metrics['mIoU']:.2f}% | Mean Dice: {test_metrics['mDice']:.2f}%")
    for cls_name, m in test_metrics['per_class'].items():
        print(
            f"  Class [{cls_name:8s}] -> IoU: {m['IoU']:5.2f}% | Dice: {m['Dice']:5.2f}% | "
            f"Precision: {m['Precision']:5.2f}% | Recall: {m['Recall']:5.2f}%"
        )
    print("-" * 80)
    print("BASELINE COMPARISON (WATER EXTRACTION ON UNSEEN 2025 TEST SET)")
    print(
        f"  Classical NDWI (>0.0) -> Water IoU: {ndwi_baseline['Water_IoU']:5.2f}% | "
        f"Water Dice: {ndwi_baseline['Water_Dice']:5.2f}% | "
        f"Prec: {ndwi_baseline['Water_Precision']:5.2f}% | Rec: {ndwi_baseline['Water_Recall']:5.2f}%"
    )
    w_unet = test_metrics['per_class']['Water']
    print(
        f"  RiverShift U-Net      -> Water IoU: {w_unet['IoU']:5.2f}% | "
        f"Water Dice: {w_unet['Dice']:5.2f}% | "
        f"Prec: {w_unet['Precision']:5.2f}% | Rec: {w_unet['Recall']:5.2f}%"
    )
    print("=" * 80)

    # Save metrics JSON and visual evaluation report
    final_report = {
        'best_epoch': checkpoint['epoch'],
        'best_val_miou': best_val_miou,
        'unet_test_metrics': test_metrics,
        'ndwi_baseline_test_metrics': ndwi_baseline
    }
    with open(METRICS_JSON_PATH, 'w', encoding='utf-8') as f:
        json.dump(final_report, f, indent=2)

    save_evaluation_report(model, test_ds, history, device)
    print(f"Saved best model weights to : {BEST_WEIGHTS_PATH}")
    print(f"Saved test metrics JSON to  : {METRICS_JSON_PATH}")
    print(f"Saved evaluation report to  : {REPORT_PLOT_PATH}")


if __name__ == '__main__':
    main()