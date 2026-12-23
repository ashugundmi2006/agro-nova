"""Train a MobileNetV2 transfer-learning model on PlantVillage tomato classes + not_tomato."""

import argparse
import json
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from torch.utils.data import DataLoader, Dataset, TensorDataset
from torchvision import models, transforms
from torchvision.models import MobileNet_V2_Weights

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]
NOT_TOMATO_LABEL = "not_tomato"


class LeafDataset(Dataset):
    def __init__(self, samples: list[tuple[Path, int]], transform) -> None:
        self.samples = samples
        self.transform = transform

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int):
        path, label = self.samples[idx]
        with Image.open(path) as img:
            rgb = img.convert("RGB")
        return self.transform(rgb), label


def _list_images(folder: Path) -> list[Path]:
    if not folder.exists():
        return []
    return sorted(
        p for p in folder.rglob("*")
        if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    )


def collect_tomato_splits(
    data_dir: Path,
    not_leaf_dir: Path | None = None,
    max_not_tomato: int = 2500,
    seed: int = 42,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
) -> tuple[list[str], list[tuple[Path, int]], list[tuple[Path, int]], list[tuple[Path, int]]]:
    """Discover Tomato___* folders + 11th 'not_tomato' class and create train/val/test splits."""
    tomato_dirs = sorted(
        d for d in data_dir.iterdir() if d.is_dir() and d.name.startswith("Tomato")
    )
    if not tomato_dirs:
        raise ValueError(f"No Tomato* class folders found in {data_dir}")

    other_crop_dirs = sorted(
        d for d in data_dir.iterdir() if d.is_dir() and not d.name.startswith("Tomato")
    )

    rng = random.Random(seed)
    class_names = [d.name for d in tomato_dirs]
    train_samples: list[tuple[Path, int]] = []
    val_samples: list[tuple[Path, int]] = []
    test_samples: list[tuple[Path, int]] = []

    def add_split(files: list[Path], label_idx: int) -> None:
        rng.shuffle(files)
        n = len(files)
        n_train = int(n * train_ratio)
        n_val = int(n * val_ratio)
        train_samples.extend((p, label_idx) for p in files[:n_train])
        val_samples.extend((p, label_idx) for p in files[n_train : n_train + n_val])
        test_samples.extend((p, label_idx) for p in files[n_train + n_val :])

    for label_idx, class_dir in enumerate(tomato_dirs):
        add_split(_list_images(class_dir), label_idx)

    # Build 11th 'not_tomato' class from non-tomato PlantVillage crops + ml/data/not_leaf
    not_leaf_files = _list_images(not_leaf_dir) if not_leaf_dir else []
    other_crop_files: list[Path] = []
    if other_crop_dirs:
        per_crop_cap = max(1, (max_not_tomato - min(len(not_leaf_files), 600)) // len(other_crop_dirs))
        for crop_dir in other_crop_dirs:
            crop_imgs = _list_images(crop_dir)
            rng.shuffle(crop_imgs)
            other_crop_files.extend(crop_imgs[:per_crop_cap])

    rng.shuffle(not_leaf_files)
    not_tomato_files = other_crop_files + not_leaf_files
    if not_tomato_files:
        if len(not_tomato_files) > max_not_tomato:
            rng.shuffle(not_tomato_files)
            not_tomato_files = not_tomato_files[:max_not_tomato]
        class_names.append(NOT_TOMATO_LABEL)
        add_split(not_tomato_files, len(class_names) - 1)
    else:
        print(
            "Warning: No non-tomato crops or not_leaf photos found; training 10 tomato classes only.",
            flush=True,
        )

    return class_names, train_samples, val_samples, test_samples


def build_model(num_classes: int) -> nn.Module:
    model = models.mobilenet_v2(weights=MobileNet_V2_Weights.DEFAULT)
    for param in model.features.parameters():
        param.requires_grad = False
    in_features = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(in_features, num_classes)
    return model


def extract_features(
    backbone: nn.Module,
    loader: DataLoader,
    device: torch.device,
    name: str,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Extract pooled MobileNetV2 feature vectors once for fast CPU transfer learning."""
    backbone.eval()
    feats_list: list[torch.Tensor] = []
    labels_list: list[torch.Tensor] = []
    with torch.no_grad():
        for step, (images, labels) in enumerate(loader, start=1):
            images = images.to(device)
            feat = backbone(images)
            feat = nn.functional.adaptive_avg_pool2d(feat, (1, 1)).flatten(1)
            feats_list.append(feat.cpu())
            labels_list.append(labels)
            if step % 50 == 0 or step == len(loader):
                print(f"[{name}] Extracted features {step}/{len(loader)}", flush=True)
    return torch.cat(feats_list, dim=0), torch.cat(labels_list, dim=0)


def main() -> None:
    ml_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Train MobileNetV2 on PlantVillage tomato classes + not_tomato")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=ml_dir / "datasets" / "plantvillage" / "raw" / "color",
    )
    parser.add_argument(
        "--not-leaf-dir",
        type=Path,
        default=ml_dir / "data" / "not_leaf",
    )
    parser.add_argument("--max-not-tomato", type=int, default=2500)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ml_dir / "models",
    )
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}", flush=True)

    class_names, train_samples, val_samples, test_samples = collect_tomato_splits(
        args.data_dir,
        not_leaf_dir=args.not_leaf_dir,
        max_not_tomato=args.max_not_tomato,
        seed=args.seed,
    )
    print(
        f"Classes ({len(class_names)}): {class_names}\n"
        f"Train: {len(train_samples)} | Val: {len(val_samples)} | Test: {len(test_samples)}",
        flush=True,
    )

    eval_tf = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])

    train_loader = DataLoader(LeafDataset(train_samples, eval_tf), batch_size=args.batch_size, shuffle=False, num_workers=0)
    val_loader = DataLoader(LeafDataset(val_samples, eval_tf), batch_size=args.batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(LeafDataset(test_samples, eval_tf), batch_size=args.batch_size, shuffle=False, num_workers=0)

    model = build_model(len(class_names)).to(device)
    x_train, y_train = extract_features(model.features, train_loader, device, "train")
    x_val, y_val = extract_features(model.features, val_loader, device, "val")
    x_test, y_test = extract_features(model.features, test_loader, device, "test")

    feat_train_loader = DataLoader(TensorDataset(x_train, y_train), batch_size=128, shuffle=True)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.classifier.parameters(), lr=args.lr, weight_decay=1e-4)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    model_path = args.output_dir / "tomato_mobilenetv2.pth"
    best_val_acc = -1.0

    for epoch in range(1, args.epochs + 1):
        model.classifier.train()
        for feats, labels in feat_train_loader:
            feats, labels = feats.to(device), labels.to(device)
            optimizer.zero_grad()
            logits = model.classifier(feats)
            loss = criterion(logits, labels)
            loss.backward()
            optimizer.step()

        model.classifier.eval()
        with torch.no_grad():
            val_preds = model.classifier(x_val.to(device)).argmax(dim=1).cpu().tolist()
        val_acc = accuracy_score(y_val.tolist(), val_preds)
        print(f"Epoch {epoch}/{args.epochs} val_accuracy={val_acc:.4f}", flush=True)

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save(
                {
                    "state_dict": model.state_dict(),
                    "class_names": class_names,
                    "image_size": 224,
                    "confidence_threshold": 0.65,
                },
                model_path,
            )

    checkpoint = torch.load(model_path, map_location=device, weights_only=True)
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    with torch.no_grad():
        test_preds = model.classifier(x_test.to(device)).argmax(dim=1).cpu().tolist()
    test_true = y_test.tolist()
    test_acc = accuracy_score(test_true, test_preds)

    report_dict = classification_report(
        test_true,
        test_preds,
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )
    cm = confusion_matrix(test_true, test_preds).tolist()

    not_tomato_summary = {}
    if NOT_TOMATO_LABEL in class_names:
        nt_idx = class_names.index(NOT_TOMATO_LABEL)
        nt_row = cm[nt_idx]
        nt_total = sum(nt_row)
        false_tomato = nt_total - nt_row[nt_idx]
        not_tomato_summary = {
            "not_tomato_test_total": nt_total,
            "wrongly_called_tomato": false_tomato,
            "wrongly_called_tomato_rate": round(false_tomato / nt_total, 4) if nt_total else 0.0,
        }

    metrics = {
        "classes": class_names,
        "splits": {
            "train": len(train_samples),
            "val": len(val_samples),
            "test": len(test_samples),
        },
        "best_val_accuracy": round(best_val_acc, 4),
        "test_accuracy": round(test_acc, 4),
        "not_tomato_error_analysis": not_tomato_summary,
        "per_class": {
            cls: {
                "precision": round(report_dict[cls]["precision"], 4),
                "recall": round(report_dict[cls]["recall"], 4),
                "f1": round(report_dict[cls]["f1-score"], 4),
                "support": int(report_dict[cls]["support"]),
            }
            for cls in class_names
        },
        "confusion_matrix": cm,
    }

    metrics_path = args.output_dir / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(f"\nTest Accuracy: {test_acc:.4f} ({test_acc * 100:.2f}%)", flush=True)
    if not_tomato_summary:
        print(
            f"Non-tomato wrongly called tomato: "
            f"{not_tomato_summary['wrongly_called_tomato']}/{not_tomato_summary['not_tomato_test_total']} "
            f"({not_tomato_summary['wrongly_called_tomato_rate'] * 100:.2f}%)",
            flush=True,
        )
    print(classification_report(test_true, test_preds, target_names=class_names, digits=4, zero_division=0), flush=True)
    print(f"Confusion Matrix:\n{np.array(cm)}", flush=True)
    print(f"Saved model to {model_path}", flush=True)
    print(f"Saved metrics to {metrics_path}", flush=True)


if __name__ == "__main__":
    main()
