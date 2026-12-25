"""Train Stage 1 MobileNetV2 Crop Gate (tomato, paddy, maize, banana, not_supported)."""

import argparse
import json
from pathlib import Path
import random
import sys

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from torchvision import transforms

from dataset_utils import (
    IMAGENET_MEAN,
    IMAGENET_STD,
    MAX_FALSE_ACCEPT_RATE,
    LabeledImageDataset,
    build_mobilenet_v2,
    compute_class_weights,
    eval_threshold_stats,
    extract_backbone_features,
    group_aware_split,
    list_images,
    tune_threshold_on_val,
)

CROP_GATE_CLASSES = ["tomato", "paddy", "maize", "banana", "not_supported"]


def collect_gate_samples(
    plantvillage_dir: Path,
    paddy_sethy_dir: Path,
    paddy_hasan_dir: Path,
    banana_dir: Path,
    not_leaf_dir: Path,
    max_per_crop: int = 2500,
    seed: int = 42,
) -> tuple[
    list[tuple[Path, int, str]],
    list[tuple[Path, int, str]],
    list[tuple[Path, int, str]],
    dict[str, int],
]:
    """Collect real images for Stage 1 crop gate; fail if any required dataset is missing."""
    rng = random.Random(seed)
    all_items: list[tuple[Path, int, str]] = []

    tomato_dirs = sorted(d for d in plantvillage_dir.iterdir() if d.is_dir() and d.name.startswith("Tomato")) if plantvillage_dir.exists() else []
    maize_dirs = sorted(d for d in plantvillage_dir.iterdir() if d.is_dir() and d.name.startswith("Corn")) if plantvillage_dir.exists() else []
    other_pv_dirs = sorted(
        d for d in plantvillage_dir.iterdir()
        if d.is_dir() and not d.name.startswith("Tomato") and not d.name.startswith("Corn")
    ) if plantvillage_dir.exists() else []

    tomato_files = [p for d in tomato_dirs for p in list_images(d)]
    maize_files = [p for d in maize_dirs for p in list_images(d)]
    paddy_files = [(p, "sethy") for p in list_images(paddy_sethy_dir)] + [
        (p, "hasan") for p in list_images(paddy_hasan_dir) if "aug" not in p.stem.lower()
    ]
    banana_files = [p for p in list_images(banana_dir) if "aug" not in p.as_posix().lower()]
    not_leaf_files = list_images(not_leaf_dir)

    missing = []
    if not tomato_files:
        missing.append(f"tomato ({plantvillage_dir})")
    if not maize_files:
        missing.append(f"maize ({plantvillage_dir})")
    if not paddy_files:
        missing.append(f"paddy ({paddy_sethy_dir} / {paddy_hasan_dir})")
    if not banana_files:
        missing.append(f"banana ({banana_dir})")
    if not other_pv_dirs and not not_leaf_files:
        missing.append(f"not_supported ({plantvillage_dir} / {not_leaf_dir})")

    if missing:
        raise FileNotFoundError(
            "Missing required real dataset(s) for Stage 1 crop gate:\n  - " + "\n  - ".join(missing)
        )

    def sample_cap(files: list[Path], cap: int) -> list[Path]:
        shuffled = list(files)
        rng.shuffle(shuffled)
        return shuffled[:cap]

    for p in sample_cap(tomato_files, max_per_crop):
        all_items.append((p, CROP_GATE_CLASSES.index("tomato"), "plantvillage"))
    for p in sample_cap(maize_files, max_per_crop):
        all_items.append((p, CROP_GATE_CLASSES.index("maize"), "plantvillage"))

    rng.shuffle(paddy_files)
    for p, src in paddy_files[:max_per_crop]:
        all_items.append((p, CROP_GATE_CLASSES.index("paddy"), src))

    for p in sample_cap(banana_files, max_per_crop):
        all_items.append((p, CROP_GATE_CLASSES.index("banana"), "bananalsd"))

    other_pv_files: list[Path] = []
    if other_pv_dirs:
        per_dir = max(1, (max_per_crop - min(len(not_leaf_files), 600)) // len(other_pv_dirs))
        for d in other_pv_dirs:
            other_pv_files.extend(sample_cap(list_images(d), per_dir))

    not_supported_items = [(p, "plantvillage_other") for p in other_pv_files] + [
        (p, "not_leaf") for p in not_leaf_files
    ]
    rng.shuffle(not_supported_items)
    for p, src in not_supported_items[:max_per_crop]:
        all_items.append((p, CROP_GATE_CLASSES.index("not_supported"), src))

    return group_aware_split(all_items, seed=seed, deduplicate_by_hash=True)


def main() -> None:
    ml_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Train Stage 1 MobileNetV2 Crop Gate")
    parser.add_argument("--plantvillage-dir", type=Path, default=ml_dir / "datasets" / "plantvillage" / "raw" / "color")
    parser.add_argument("--paddy-sethy-dir", type=Path, default=ml_dir / "datasets" / "paddy_sethy")
    parser.add_argument("--paddy-hasan-dir", type=Path, default=ml_dir / "datasets" / "paddy_hasan" / "Original")
    parser.add_argument("--banana-dir", type=Path, default=ml_dir / "datasets" / "banana_lsd" / "Original Set")
    parser.add_argument("--not-leaf-dir", type=Path, default=ml_dir / "data" / "not_leaf")
    parser.add_argument("--output-dir", type=Path, default=ml_dir / "models")
    parser.add_argument("--max-per-crop", type=int, default=2500)
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}", flush=True)

    try:
        train_items, val_items, test_items, dedup_stats = collect_gate_samples(
            args.plantvillage_dir,
            args.paddy_sethy_dir,
            args.paddy_hasan_dir,
            args.banana_dir,
            args.not_leaf_dir,
            max_per_crop=args.max_per_crop,
            seed=args.seed,
        )
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)

    print(
        f"Classes: {CROP_GATE_CLASSES}\n"
        f"Train: {len(train_items)} | Val: {len(val_items)} | Test: {len(test_items)}\n"
        f"Dedup stats: {dedup_stats}",
        flush=True,
    )

    eval_tf = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])

    train_loader = DataLoader(LabeledImageDataset([(p, lbl) for p, lbl, _ in train_items], eval_tf), batch_size=args.batch_size, shuffle=False)
    val_loader = DataLoader(LabeledImageDataset([(p, lbl) for p, lbl, _ in val_items], eval_tf), batch_size=args.batch_size, shuffle=False)
    test_loader = DataLoader(LabeledImageDataset([(p, lbl) for p, lbl, _ in test_items], eval_tf), batch_size=args.batch_size, shuffle=False)

    model = build_mobilenet_v2(len(CROP_GATE_CLASSES)).to(device)
    x_train, y_train = extract_backbone_features(model.features, train_loader, device, "train")
    x_val, y_val = extract_backbone_features(model.features, val_loader, device, "val")
    x_test, y_test = extract_backbone_features(model.features, test_loader, device, "test")

    class_weights = compute_class_weights(y_train, len(CROP_GATE_CLASSES)).to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    classifier = model.classifier.to(device)
    optimizer = torch.optim.Adam(classifier.parameters(), lr=args.lr)
    feat_train_loader = DataLoader(TensorDataset(x_train, y_train), batch_size=128, shuffle=True)

    best_val_acc = 0.0
    best_head_state = None
    for epoch in range(1, args.epochs + 1):
        classifier.train()
        for feats, labels in feat_train_loader:
            optimizer.zero_grad()
            loss = criterion(classifier(feats.to(device)), labels.to(device))
            loss.backward()
            optimizer.step()

        classifier.eval()
        with torch.no_grad():
            val_preds = classifier(x_val.to(device)).argmax(dim=1).cpu()
        val_acc = float((val_preds == y_val).float().mean().item())
        print(f"Epoch {epoch}/{args.epochs} val_accuracy={val_acc:.4f}", flush=True)
        if val_acc >= best_val_acc:
            best_val_acc = val_acc
            best_head_state = {k: v.cpu().clone() for k, v in classifier.state_dict().items()}

    assert best_head_state is not None
    classifier.load_state_dict(best_head_state)
    classifier.eval()
    model.classifier.load_state_dict(best_head_state)

    with torch.no_grad():
        val_probs = torch.softmax(classifier(x_val.to(device)), dim=1).cpu().numpy()
        test_probs = torch.softmax(classifier(x_test.to(device)), dim=1).cpu().numpy()

    val_true = y_val.numpy()
    test_true = y_test.numpy()
    test_preds = test_probs.argmax(axis=1)
    test_acc = float((test_preds == test_true).mean())

    reject_idx = CROP_GATE_CLASSES.index("not_supported")
    passed, val_thresh_stats, sweep = tune_threshold_on_val(
        val_probs, val_true, max_false_accept=MAX_FALSE_ACCEPT_RATE, reject_class_idx=reject_idx
    )
    chosen_threshold = val_thresh_stats["threshold"]
    test_thresh_stats = eval_threshold_stats(
        test_probs, test_true, chosen_threshold, reject_class_idx=reject_idx
    )

    report = classification_report(test_true, test_preds, target_names=CROP_GATE_CLASSES, output_dict=True, zero_division=0)
    cm = confusion_matrix(test_true, test_preds).tolist()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    metrics = {
        "stage": "crop_gate",
        "classes": CROP_GATE_CLASSES,
        "splits": {"train": len(train_items), "val": len(val_items), "test": len(test_items)},
        "dedup_stats": dedup_stats,
        "best_val_accuracy": round(best_val_acc, 4),
        "test_accuracy": round(test_acc, 4),
        "threshold_rule": f"lowest t in [0.50..0.95] with val false_accept_rate <= {MAX_FALSE_ACCEPT_RATE}",
        "threshold_passed": passed,
        "confidence_threshold": chosen_threshold if passed else None,
        "val_threshold_stats": val_thresh_stats,
        "test_threshold_stats": test_thresh_stats if passed else None,
        "val_threshold_sweep": sweep,
        "per_class": {
            cls: {
                "precision": round(report[cls]["precision"], 4),
                "recall": round(report[cls]["recall"], 4),
                "f1": round(report[cls]["f1-score"], 4),
                "support": int(report[cls]["support"]),
            }
            for cls in CROP_GATE_CLASSES
        },
        "confusion_matrix": cm,
    }
    metrics_path = args.output_dir / "crop_gate_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(f"\nTest Accuracy: {test_acc:.4f}", flush=True)
    print(classification_report(test_true, test_preds, target_names=CROP_GATE_CLASSES, digits=4, zero_division=0), flush=True)
    print(f"Confusion Matrix:\n{np.array(cm)}", flush=True)
    print(f"Saved metrics to {metrics_path}", flush=True)

    if not passed:
        print(
            f"THRESHOLD CHECK FAILED: No threshold in [0.50..0.95] achieved val false_accept_rate <= {MAX_FALSE_ACCEPT_RATE}. "
            "Model NOT saved for production.",
            file=sys.stderr,
            flush=True,
        )
        sys.exit(1)

    model_path = args.output_dir / "crop_gate_mobilenetv2.pth"
    torch.save(
        {
            "state_dict": model.state_dict(),
            "class_names": CROP_GATE_CLASSES,
            "image_size": 224,
            "confidence_threshold": chosen_threshold,
            "val_accuracy": round(best_val_acc, 4),
            "test_accuracy": round(test_acc, 4),
        },
        model_path,
    )
    print(
        f"Saved Stage 1 model to {model_path} (threshold={chosen_threshold}, "
        f"val_false_accept={val_thresh_stats['false_accept_rate']:.4f}, "
        f"val_valid_reject={val_thresh_stats['valid_rejection_rate']:.4f})",
        flush=True,
    )


if __name__ == "__main__":
    main()
