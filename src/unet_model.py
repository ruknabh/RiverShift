import json
import pathlib
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader


# ==============================================================================
# 1. PYTORCH DATASET WITH SPECTRAL NORMALIZATION & GEOMETRIC AUGMENTATION
# ==============================================================================
class RiverShiftDataset(Dataset):
    """
    Loads 256x256 6-band Sentinel-2 patches (.npy) and 3-class masks (.npy).
    Applies channel-wise Z-score normalization computed strictly from the train split,
    plus random dihedral (90-deg rotations + flips) augmentations during training.
    """

    def __init__(self, split: str, patch_root: str = 'data/processed_patches', augment: bool = False):
        self.patch_root = pathlib.Path(patch_root)
        self.split = split
        self.augment = augment

        self.img_dir = self.patch_root / split / 'images'
        self.mask_dir = self.patch_root / split / 'masks'
        self.img_files = sorted(self.img_dir.glob('*.npy'))

        if not self.img_files:
            raise FileNotFoundError(f"No .npy patches found in {self.img_dir}")

        # Load channel-wise mean and std from dataset_stats.json
        stats_path = self.patch_root / 'dataset_stats.json'
        with open(stats_path, 'r', encoding='utf-8') as f:
            stats = json.load(f)

        self.mean = np.array(stats['mean'], dtype=np.float32).reshape(6, 1, 1)
        self.std = np.array(stats['std'], dtype=np.float32).reshape(6, 1, 1)
        self.ignore_index = int(stats.get('ignore_index', 255))

    def __len__(self) -> int:
        return len(self.img_files)

    def __getitem__(self, idx: int):
        img_path = self.img_files[idx]
        mask_path = self.mask_dir / img_path.name

        # Load arrays: img is (6, 256, 256) float32, mask is (256, 256) uint8
        img = np.load(img_path).astype(np.float32)
        mask = np.load(mask_path).astype(np.int64)

        # Normalize spectral bands
        img = (img - self.mean) / (self.std + 1e-6)

        # Apply random dihedral augmentations (rotations & flips) during training
        if self.augment:
            k = np.random.randint(0, 4)  # 0, 90, 180, 270 degrees
            if k > 0:
                img = np.rot90(img, k, axes=(1, 2)).copy()
                mask = np.rot90(mask, k, axes=(0, 1)).copy()
            if np.random.rand() < 0.5:
                img = np.flip(img, axis=2).copy()
                mask = np.flip(mask, axis=1).copy()
            if np.random.rand() < 0.5:
                img = np.flip(img, axis=1).copy()
                mask = np.flip(mask, axis=0).copy()

        return torch.from_numpy(img), torch.from_numpy(mask)


# ==============================================================================
# 2. MULTISPECTRAL U-NET ARCHITECTURE (6 INPUT BANDS -> 3 SEGMENTATION CLASSES)
# ==============================================================================
class DoubleConv(nn.Module):
    """Two consecutive (Conv2d -> BatchNorm2d -> ReLU) blocks."""

    def __init__(self, in_channels: int, out_channels: int, dropout_p: float = 0.0):
        super().__init__()
        layers = [
            nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
        ]
        if dropout_p > 0.0:
            layers.append(nn.Dropout2d(p=dropout_p))
        layers.extend([
            nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
        ])
        self.net = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class RiverShiftUNet(nn.Module):
    """
    Standard 4-level Encoder-Decoder U-Net tailored for 6-band multispectral
    Sentinel-2 imagery (B2, B3, B4, B8, B11, NDWI) predicting 3 classes:
      0 = Water | 1 = Exposed Sediment / Sandbars | 2 = Surrounding Land
    """

    def __init__(self, in_channels: int = 6, num_classes: int = 3, base_filters: int = 32):
        super().__init__()
        f = base_filters

        # Encoder (Contracting Path)
        self.enc1 = DoubleConv(in_channels, f)
        self.pool1 = nn.MaxPool2d(2)

        self.enc2 = DoubleConv(f, f * 2)
        self.pool2 = nn.MaxPool2d(2)

        self.enc3 = DoubleConv(f * 2, f * 4)
        self.pool3 = nn.MaxPool2d(2)

        self.enc4 = DoubleConv(f * 4, f * 8, dropout_p=0.1)
        self.pool4 = nn.MaxPool2d(2)

        # Bottleneck
        self.bottleneck = DoubleConv(f * 8, f * 16, dropout_p=0.2)

        # Decoder (Expanding Path)
        self.up4 = nn.ConvTranspose2d(f * 16, f * 8, kernel_size=2, stride=2)
        self.dec4 = DoubleConv(f * 16, f * 8)

        self.up3 = nn.ConvTranspose2d(f * 8, f * 4, kernel_size=2, stride=2)
        self.dec3 = DoubleConv(f * 8, f * 4)

        self.up2 = nn.ConvTranspose2d(f * 4, f * 2, kernel_size=2, stride=2)
        self.dec2 = DoubleConv(f * 4, f * 2)

        self.up1 = nn.ConvTranspose2d(f * 2, f, kernel_size=2, stride=2)
        self.dec1 = DoubleConv(f * 2, f)

        # Final 1x1 pixel-wise classification head
        self.out_conv = nn.Conv2d(f, num_classes, kernel_size=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        e1 = self.enc1(x)
        e2 = self.enc2(self.pool1(e1))
        e3 = self.enc3(self.pool2(e2))
        e4 = self.enc4(self.pool3(e3))

        b = self.bottleneck(self.pool4(e4))

        d4 = self.dec4(torch.cat([self.up4(b), e4], dim=1))
        d3 = self.dec3(torch.cat([self.up3(d4), e3], dim=1))
        d2 = self.dec2(torch.cat([self.up2(d3), e2], dim=1))
        d1 = self.dec1(torch.cat([self.up1(d2), e1], dim=1))

        return self.out_conv(d1)


# ==============================================================================
# 3. HYBRID LOSS: CLASS-WEIGHTED CROSS-ENTROPY + MULTI-CLASS SOFT DICE LOSS
# ==============================================================================
class HybridSegmentationLoss(nn.Module):
    """
    Combines Class-Weighted Cross-Entropy (to handle class imbalance where Sandbars
    are ~6% of pixels) with Multi-Class Soft Dice Loss (to sharpen boundary IoU).
    """

    def __init__(self, class_weights: list = None, ignore_index: int = 255, dice_weight: float = 0.5):
        super().__init__()
        weight_tensor = torch.tensor(class_weights, dtype=torch.float32) if class_weights is not None else None
        self.ce = nn.CrossEntropyLoss(weight=weight_tensor, ignore_index=ignore_index)
        self.ignore_index = ignore_index
        self.dice_weight = dice_weight

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        # 1. Weighted Cross-Entropy Loss
        ce_loss = self.ce(logits, targets)

        # 2. Multi-Class Soft Dice Loss (masking out ignore_index pixels)
        valid_mask = (targets != self.ignore_index)
        if not torch.any(valid_mask):
            return ce_loss

        probs = F.softmax(logits, dim=1)  # (B, C, H, W)
        num_classes = logits.shape[1]

        # Safely clamp targets before one_hot encoding
        safe_targets = targets.clone()
        safe_targets[~valid_mask] = 0
        one_hot = F.one_hot(safe_targets, num_classes=num_classes).permute(0, 3, 1, 2).float()

        valid_mask_4d = valid_mask.unsqueeze(1).float()
        probs = probs * valid_mask_4d
        one_hot = one_hot * valid_mask_4d

        dims = (0, 2, 3)
        intersection = torch.sum(probs * one_hot, dim=dims)
        cardinality = torch.sum(probs + one_hot, dim=dims)
        dice_per_class = (2.0 * intersection + 1e-6) / (cardinality + 1e-6)
        dice_loss = 1.0 - torch.mean(dice_per_class)

        return (1.0 - self.dice_weight) * ce_loss + self.dice_weight * dice_loss


# ==============================================================================
# 4. SELF-TEST & HARDWARE VERIFICATION
# ==============================================================================
if __name__ == '__main__':
    print("=" * 72)
    print("RIVERSHIFT MODULE 3A: PYTORCH U-NET & DATASET VERIFICATION")
    print("=" * 72)

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Compute Device : {device}")
    if device.type == 'cuda':
        print(f"GPU Name       : {torch.cuda.get_device_name(0)}")

    train_ds = RiverShiftDataset(split='train', augment=True)
    val_ds = RiverShiftDataset(split='val', augment=False)
    test_ds = RiverShiftDataset(split='test', augment=False)
    print(f"Dataset Sizes  : Train={len(train_ds)} | Val={len(val_ds)} | Test={len(test_ds)}")

    loader = DataLoader(train_ds, batch_size=8, shuffle=True)
    imgs, masks = next(iter(loader))

    model = RiverShiftUNet(in_channels=6, num_classes=3, base_filters=32).to(device)
    total_params = sum(p.numel() for p in model.parameters())
    print(f"U-Net Params   : {total_params:,} trainable parameters")

    # Class weights inversely scaled to boost Sandbar (class 1) sensitivity:
    # Water (~20%): 1.2 | Sediment (~6.4%): 2.5 | Land (~73.7%): 0.6
    criterion = HybridSegmentationLoss(class_weights=[1.2, 2.5, 0.6]).to(device)

    imgs, masks = imgs.to(device), masks.to(device)
    logits = model(imgs)
    loss = criterion(logits, masks)

    print(f"Input Batch    : {tuple(imgs.shape)} (Batch, Bands, H, W)")
    print(f"Output Logits  : {tuple(logits.shape)} (Batch, Classes, H, W)")
    print(f"Initial Loss   : {loss.item():.4f} (Hybrid Weighted CE + Dice)")
    print("=" * 72)
    print("Part 3A Self-Test PASSED! Ready for Part 3B (Training & Evaluation).")
    print("=" * 72)