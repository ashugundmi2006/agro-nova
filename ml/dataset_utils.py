"""Shared dataset, deduplication, and validation threshold utilities for Phase B."""

from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import random
import re

import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms
from torchvision.models import MobileNet_V2_Weights

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]
MAX_FALSE_ACCEPT_RATE = 0.05
THRESHOLD_GRID = [round(0.50 + 0.05 * i, 2) for i in range(10)]


class LabeledImageDataset(Dataset):
    """Dataset of (path, label_idx) pairs with optional source metadata."""

    def __init__(self, samples: list[tuple[Path, int]], transform: transforms.Compose) -> None:
        self.samples = samples
        self.transform = transform

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, int]:
        path, label = self.samples[idx]
        with Image.open(path) as img:
            rgb = img.convert("RGB")
        return self.transform(rgb), label


def list_images(folder: Path) -> list[Path]:
    """Return sorted image file paths recursively under folder."""
    if not folder.exists():
        return []
    return sorted(
        p for p in folder.rglob("*")
        if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    )


def compute_dhash(path: Path, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (dHash) to group near-duplicate/augmented images."""
    with Image.open(path) as img:
        gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
        pixels = np.asarray(gray, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bits = "".join("1" if b else "0" for b in diff.flatten())
    return f"{int(bits, 2):016x}"


def normalize_stem(path: Path) -> str:
    """Strip common augmentation suffixes so augmented copies group with their original."""
    stem = path.stem.lower()
    stem = re.sub(r"(_aug|_flip|_rot|_blur|_crop|_copy|_v\d+|\(\d+\))+$", "", stem)
    return stem


def group_aware_split(
    items: list[tuple[Path, int, str]],
    seed: int = 42,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    deduplicate_by_hash: bool = True,
) -> tuple[
    list[tuple[Path, int, str]],
    list[tuple[Path, int, str]],
    list[tuple[Path, int, str]],
    dict[str, int],
]:
    """Split (path, label_idx, source) items by label while keeping duplicate/stem groups together."""
    rng = random.Random(seed)
    by_label: dict[int, list[tuple[Path, int, str]]] = defaultdict(list)
    for item in items:
        by_label[item[1]].append(item)

    train_out: list[tuple[Path, int, str]] = []
    val_out: list[tuple[Path, int, str]] = []
    test_out: list[tuple[Path, int, str]] = []
    exact_dups_removed = 0
    groups_merged = 0

    for label_idx in sorted(by_label):
        label_items = by_label[label_idx]
        seen_sha: set[str] = set()
        groups: dict[str, list[tuple[Path, int, str]]] = defaultdict(list)

        for path, lbl, src in label_items:
            if deduplicate_by_hash:
                digest = sha256(path.read_bytes()).hexdigest()
                if digest in seen_sha:
                    exact_dups_removed += 1
                    continue
                seen_sha.add(digest)
                dhash = compute_dhash(path)
                group_key = f"{src}:{dhash[:12]}:{normalize_stem(path)}"
            else:
                group_key = f"{src}:{path.as_posix()}"
            groups[group_key].append((path, lbl, src))

        group_list = list(groups.values())
        groups_merged += sum(1 for g in group_list if len(g) > 1)
        rng.shuffle(group_list)

        total = sum(len(g) for g in group_list)
        n_train_target = int(total * train_ratio)
        n_val_target = int(total * val_ratio)

        count = 0
        for g in group_list:
            if count < n_train_target:
                train_out.extend(g)
            elif count < n_train_target + n_val_target:
                val_out.extend(g)
            else:
                test_out.extend(g)
            count += len(g)

    stats = {
        "exact_duplicates_removed": exact_dups_removed,
        "multi_item_groups_kept_together": groups_merged,
    }
    return train_out, val_out, test_out, stats


def build_mobilenet_v2(num_classes: int) -> nn.Module:
    """Create a frozen-backbone MobileNetV2 with a trainable linear classifier head."""
    model = models.mobilenet_v2(weights=MobileNet_V2_Weights.DEFAULT)
    for param in model.features.parameters():
        param.requires_grad = False
    in_features = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(in_features, num_classes)
    return model


def extract_backbone_features(
    backbone: nn.Module,
    loader: DataLoader,
    device: torch.device,
    split_name: str,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Extract pooled MobileNetV2 feature vectors once for fast classifier training."""
    backbone.eval()
    feats: list[torch.Tensor] = []
    labels: list[torch.Tensor] = []
    with torch.no_grad():
        for step, (images, batch_labels) in enumerate(loader, start=1):
            images = images.to(device)
            feat = backbone(images)
            feat = nn.functional.adaptive_avg_pool2d(feat, (1, 1)).flatten(1)
            feats.append(feat.cpu())
            labels.append(batch_labels)
            if step % 50 == 0 or step == len(loader):
                print(f"[{split_name}] Extracted features {step}/{len(loader)}", flush=True)
    return torch.cat(feats, dim=0), torch.cat(labels, dim=0)


def compute_class_weights(y_train: torch.Tensor, num_classes: int) -> torch.Tensor:
    """Inverse-frequency class weights normalized to mean 1.0."""
    counts = torch.bincount(y_train, minlength=num_classes).float().clamp(min=1.0)
    weights = counts.sum() / (num_classes * counts)
    return weights / weights.mean()


def eval_threshold_stats(
    probs: np.ndarray,
    y_true: np.ndarray,
    threshold: float,
    reject_class_idx: int | None = None,
) -> dict[str, float]:
    """Compute false-accept rate and valid-leaf rejection rate at a given threshold.

    - If reject_class_idx is set (Stage 1 crop gate):
        false_accept_rate = fraction of `not_supported` samples predicted as a supported crop with conf >= threshold.
        valid_rejection_rate = fraction of supported-crop samples predicted as `not_supported` OR with conf < threshold.
    - If reject_class_idx is None (Stage 2 disease classifier):
        false_accept_rate = fraction of all samples accepted (conf >= threshold) with a WRONG disease prediction.
        valid_rejection_rate = fraction of all samples rejected (conf < threshold) as uncertain.
    """
    preds = probs.argmax(axis=1)
    confs = probs.max(axis=1)

    if reject_class_idx is not None:
        neg_mask = y_true == reject_class_idx
        pos_mask = ~neg_mask
        neg_total = int(neg_mask.sum())
        pos_total = int(pos_mask.sum())

        false_accepts = int(((preds != reject_class_idx) & (confs >= threshold) & neg_mask).sum())
        valid_rejects = int((((preds == reject_class_idx) | (confs < threshold)) & pos_mask).sum())

        return {
            "threshold": threshold,
            "false_accept_rate": round(false_accepts / neg_total, 4) if neg_total else 1.0,
            "valid_rejection_rate": round(valid_rejects / pos_total, 4) if pos_total else 0.0,
        }

    total = len(y_true)
    accepted_wrong = int(((confs >= threshold) & (preds != y_true)).sum())
    rejected = int((confs < threshold).sum())
    return {
        "threshold": threshold,
        "false_accept_rate": round(accepted_wrong / total, 4) if total else 1.0,
        "valid_rejection_rate": round(rejected / total, 4) if total else 0.0,
    }


def tune_threshold_on_val(
    val_probs: np.ndarray,
    val_true: np.ndarray,
    max_false_accept: float = MAX_FALSE_ACCEPT_RATE,
    reject_class_idx: int | None = None,
) -> tuple[bool, dict[str, float], list[dict[str, float]]]:
    """Select the lowest threshold in THRESHOLD_GRID with val false_accept_rate <= max_false_accept.

    Returns (passed, selected_stats, all_sweep_stats). Never picks a failing threshold.
    """
    sweep = [
        eval_threshold_stats(val_probs, val_true, t, reject_class_idx=reject_class_idx)
        for t in THRESHOLD_GRID
    ]
    passing = [row for row in sweep if row["false_accept_rate"] <= max_false_accept]
    if not passing:
        return False, sweep[-1], sweep
    return True, passing[0], sweep
