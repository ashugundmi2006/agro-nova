"""Train Stage 2 per-crop MobileNetV2 disease classifier (tomato, paddy, maize, banana)."""

import argparse
import json
from pathlib import Path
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

HASAN_PADDY_CLASS_MAP = {
    "Healthy Rice Leaf": "Paddy___healthy",
    "Leaf Blast": "Paddy___Blast",
    "Brown Spot": "Paddy___Brown_Spot",
    "Bacterial Leaf Blight": "Paddy___Bacterial_Blight",
}
SETHY_PADDY_CLASS_MAP = {
    "Bacterialblight": "Paddy___Bacterial_Blight",
    "Bacterial Blight": "Paddy___Bacterial_Blight",
    "Blast": "Paddy___Blast",
    "Brownspot": "Paddy___Brown_Spot",
    "Brown Spot": "Paddy___Brown_Spot",
    "Tungro": "Paddy___Tungro",
}


def collect_crop_disease_samples(
    crop: str,
    plantvillage_dir: Path,
    paddy_sethy_dir: Path,
    paddy_hasan_dir: Path,
    banana_dir: Path,
    seed: int = 42,
) -> tuple[
    list[str],
    list[tuple[Path, int, str]],
    list[tuple[Path, int, str]],
    list[tuple[Path, int, str]],
    dict[str, int],
]:
    """Collect real disease images for a crop; fail if required data is missing."""
    raw_items: list[tuple[Path, str, str]] = []

    if crop == "tomato":
        dirs = sorted(d for d in plantvillage_dir.iterdir() if d.is_dir() and d.name.startswith("Tomato")) if plantvillage_dir.exists() else []
        for d in dirs:
            for p in list_images(d):
                raw_items.append((p, d.name, "plantvillage"))
    elif crop == "maize":
        dirs = sorted(d for d in plantvillage_dir.iterdir() if d.is_dir() and d.name.startswith("Corn")) if plantvillage_dir.exists() else []
        for d in dirs:
            for p in list_images(d):
                raw_items.append((p, d.name, "plantvillage"))
    elif crop == "banana":
        if banana_dir.exists():
            for d in sorted(p for p in banana_dir.iterdir() if p.is_dir()):
                for p in list_images(d):
                    if "aug" not in p.as_posix().lower():
                        raw_items.append((p, f"Banana___{d.name}", "bananalsd_orig"))
    elif crop == "paddy":
        if paddy_sethy_dir.exists():
            for d in sorted(p for p in paddy_sethy_dir.iterdir() if p.is_dir()):
                canonical = SETHY_PADDY_CLASS_MAP.get(d.name)
                if canonical:
                    for p in list_images(d):
                        raw_items.append((p, canonical, "sethy"))
        if paddy_hasan_dir.exists():
            for d in sorted(p for p in paddy_hasan_dir.iterdir() if p.is_dir()):
                canonical = HASAN_PADDY_CLASS_MAP.get(d.name)
                if canonical:
                    for p in list_images(d):
                        if "aug" not in p.stem.lower():
                            raw_items.append((p, canonical, "hasan"))
    else:
        raise ValueError(f"Unsupported crop: {crop}")

    if not raw_items:
        raise FileNotFoundError(f"No real dataset images found for crop '{crop}'.")

    class_names = sorted({lbl for _, lbl, _ in raw_items})
    class_to_idx = {c: i for i, c in enumerate(class_names)}
    indexed = [(p, class_to_idx[lbl], src) for p, lbl, src in raw_items]
    train_items, val_items, test_items, dedup_stats = group_aware_split(
        indexed, seed=seed, deduplicate_by_hash=True
    )
    return class_names, train_items, val_items, test_items, dedup_stats


def main() -> None:
    ml_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Train Stage 2 per-crop MobileNetV2 disease classifier")
    parser.add_argument("--crop", required=True, choices=["tomato", "paddy", "maize", "banana"])
    parser.add_argument("--plantvillage-dir", type=Path, default=ml_dir / "datasets" / "plantvillage" / "raw" / "color")
    parser.add_argument("--paddy-sethy-dir", type=Path, default=ml_dir / "datasets" / "paddy_sethy")
    parser.add_argument("--paddy-hasan-dir", type=Path, default=ml_dir / "datasets" / "paddy_hasan" / "Original")
    parser.add_argument("--banana-dir", type=Path, default=ml_dir / "datasets" / "banana_lsd" / "Original Set")
    parser.add_argument("--output-dir", type=Path, default=ml_dir / "models")
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[{args.crop}] Using device: {device}", flush=True)

    try:
        class_names, train_items, val_items, test_items, dedup_stats = collect_crop_disease_samples(
            args.crop,
            args.plantvillage_dir,
            args.paddy_sethy_dir,
            args.paddy_hasan_dir,
            args.banana_dir,
            seed=args.seed,
        )
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)

    print(
        f"[{args.crop}] Classes ({len(class_names)}): {class_names}\n"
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

    model = build_mobilenet_v2(len(class_names)).to(device)
    x_train, y_train = extract_backbone_features(model.features, train_loader, device, f"{args.crop}:train")
    x_val, y_val = extract_backbone_features(model.features, val_loader, device, f"{args.crop}:val")
    x_test, y_test = extract_backbone_features(model.features, test_loader, device, f"{args.crop}:test")

    class_weights = compute_class_weights(y_train, len(class_names)).to(device)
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
        print(f"[{args.crop}] Epoch {epoch}/{args.epochs} val_accuracy={val_acc:.4f}", flush=True)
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

    passed, val_thresh_stats, sweep = tune_threshold_on_val(
        val_probs, val_true, max_false_accept=MAX_FALSE_ACCEPT_RATE, reject_class_idx=None
    )
    chosen_threshold = val_thresh_stats["threshold"]
    test_thresh_stats = eval_threshold_stats(
        test_probs, test_true, chosen_threshold, reject_class_idx=None
    )

    report = classification_report(test_true, test_preds, target_names=class_names, output_dict=True, zero_division=0)
    cm = confusion_matrix(test_true, test_preds).tolist()

    source_breakdown: dict[str, dict[str, float | int]] = {}
    test_sources = np.array([src for _, _, src in test_items])
    for src in sorted(set(test_sources)):
        mask = test_sources == src
        src_acc = float((test_preds[mask] == test_true[mask]).mean())
        source_breakdown[src] = {"count": int(mask.sum()), "accuracy": round(src_acc, 4)}

    healthy_recall = None
    for cls in class_names:
        if cls.lower().endswith("healthy"):
            healthy_recall = round(report[cls]["recall"], 4)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    metrics = {
        "stage": "crop_disease",
        "crop": args.crop,
        "classes": class_names,
        "splits": {"train": len(train_items), "val": len(val_items), "test": len(test_items)},
        "dedup_stats": dedup_stats,
        "best_val_accuracy": round(best_val_acc, 4),
        "test_accuracy": round(test_acc, 4),
        "healthy_recall": healthy_recall,
        "accuracy_by_source": source_breakdown,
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
            for cls in class_names
        },
        "confusion_matrix": cm,
    }
    metrics_path = args.output_dir / f"disease_{args.crop}_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(f"\n[{args.crop}] Test Accuracy: {test_acc:.4f}", flush=True)
    if healthy_recall is not None:
        print(f"[{args.crop}] Healthy Recall: {healthy_recall:.4f}", flush=True)
    if len(source_breakdown) > 1:
        print(f"[{args.crop}] Accuracy by source: {source_breakdown}", flush=True)
    print(classification_report(test_true, test_preds, target_names=class_names, digits=4, zero_division=0), flush=True)
    print(f"Confusion Matrix:\n{np.array(cm)}", flush=True)

    if not passed:
        print(
            f"THRESHOLD CHECK FAILED for {args.crop}: No threshold in [0.50..0.95] achieved "
            f"val false_accept_rate <= {MAX_FALSE_ACCEPT_RATE}. Model NOT saved for production.",
            file=sys.stderr,
            flush=True,
        )
        sys.exit(1)

    model_path = args.output_dir / f"disease_{args.crop}_mobilenetv2.pth"
    torch.save(
        {
            "state_dict": model.state_dict(),
            "class_names": class_names,
            "crop": args.crop,
            "image_size": 224,
            "confidence_threshold": chosen_threshold,
            "val_accuracy": round(best_val_acc, 4),
            "test_accuracy": round(test_acc, 4),
        },
        model_path,
    )
    print(f"Saved Stage 2 model to {model_path} (threshold={chosen_threshold})", flush=True)


if __name__ == "__main__":
    main()
