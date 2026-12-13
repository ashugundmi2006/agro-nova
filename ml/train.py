"""Train a MobileNetV2 transfer-learning model on PlantVillage tomato classes."""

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


def collect_tomato_splits(
    data_dir: Path,
    seed: int = 42,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
) -> tuple[list[str], list[tuple[Path, int]], list[tuple[Path, int]], list[tuple[Path, int]]]:
    """Discover Tomato___* folders and create stratified train/val/test splits."""
    class_dirs = sorted(
        d for d in data_dir.iterdir() if d.is_dir() and d.name.startswith("Tomato")
    )
    if not class_dirs:
        raise ValueError(f"No Tomato* class folders found in {data_dir}")

    rng = random.Random(seed)
    class_names = [d.name for d in class_dirs]
    train_samples: list[tuple[Path, int]] = []
    val_samples: list[tuple[Path, int]] = []
    test_samples: list[tuple[Path, int]] = []

    for label_idx, class_dir in enumerate(class_dirs):
        files = sorted(
            p for p in class_dir.iterdir()
            if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
        )
        rng.shuffle(files)
        n = len(files)
        n_train = int(n * train_ratio)
        n_val = int(n * val_ratio)

        train_samples.extend((p, label_idx) for p in files[:n_train])
        val_samples.extend((p, label_idx) for p in files[n_train : n_train + n_val])
        test_samples.extend((p, label_idx) for p in files[n_train + n_val :])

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
    parser = argparse.ArgumentParser(description="Train MobileNetV2 on PlantVillage tomato classes")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "datasets" / "plantvillage" / "raw" / "color",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "models",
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
        args.data_dir, seed=args.seed
    )
    print(
        f"Classes: {len(class_names)} | "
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

    metrics = {
        "classes": class_names,
        "splits": {
            "train": len(train_samples),
            "val": len(val_samples),
            "test": len(test_samples),
        },
        "best_val_accuracy": round(best_val_acc, 4),
        "test_accuracy": round(test_acc, 4),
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
    print(classification_report(test_true, test_preds, target_names=class_names, digits=4, zero_division=0), flush=True)
    print(f"Saved model to {model_path}", flush=True)
    print(f"Saved metrics to {metrics_path}", flush=True)


if __name__ == "__main__":
    main()
