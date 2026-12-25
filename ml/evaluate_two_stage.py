"""Evaluate the end-to-end two-stage pipeline on held-out test data and ml/data/field_test."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix
import torch
from torchvision import models, transforms

from dataset_utils import IMAGENET_MEAN, IMAGENET_STD, list_images
from train_crop_disease import collect_crop_disease_samples
from train_crop_gate import collect_gate_samples

SUPPORTED_CROPS = ("tomato", "paddy", "maize", "banana")


def load_stage_model(path: Path, device: torch.device) -> tuple[torch.nn.Module, list[str], float]:
    checkpoint = torch.load(path, map_location=device, weights_only=True)
    class_names = list(checkpoint["class_names"])
    threshold = float(checkpoint["confidence_threshold"])
    model = models.mobilenet_v2(weights=None)
    in_features = model.classifier[1].in_features
    model.classifier[1] = torch.nn.Linear(in_features, len(class_names))
    model.load_state_dict(checkpoint["state_dict"])
    model.to(device).eval()
    return model, class_names, threshold


def predict_two_stage(
    image_path: Path,
    gate_model: torch.nn.Module,
    gate_classes: list[str],
    gate_threshold: float,
    disease_models: dict[str, tuple[torch.nn.Module, list[str], float]],
    tf: transforms.Compose,
    device: torch.device,
) -> str:
    with Image.open(image_path) as img:
        tensor = tf(img.convert("RGB")).unsqueeze(0).to(device)
    with torch.no_grad():
        gate_probs = torch.softmax(gate_model(tensor), dim=1)[0]
        gate_conf, gate_idx = torch.max(gate_probs, dim=0)
    crop = gate_classes[int(gate_idx.item())]
    if crop == "not_supported" or float(gate_conf.item()) < gate_threshold:
        return "not_supported"

    d_model, d_classes, d_threshold = disease_models[crop]
    with torch.no_grad():
        d_probs = torch.softmax(d_model(tensor), dim=1)[0]
        d_conf, d_idx = torch.max(d_probs, dim=0)
    if float(d_conf.item()) < d_threshold:
        return "uncertain"
    return d_classes[int(d_idx.item())]


def main() -> None:
    ml_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="End-to-end two-stage evaluation")
    parser.add_argument("--models-dir", type=Path, default=ml_dir / "models")
    parser.add_argument("--plantvillage-dir", type=Path, default=ml_dir / "datasets" / "plantvillage" / "raw" / "color")
    parser.add_argument("--paddy-sethy-dir", type=Path, default=ml_dir / "datasets" / "paddy_sethy")
    parser.add_argument("--paddy-hasan-dir", type=Path, default=ml_dir / "datasets" / "paddy_hasan" / "Original")
    parser.add_argument("--banana-dir", type=Path, default=ml_dir / "datasets" / "banana_lsd" / "Original Set")
    parser.add_argument("--not-leaf-dir", type=Path, default=ml_dir / "data" / "not_leaf")
    parser.add_argument("--field-test-dir", type=Path, default=ml_dir / "data" / "field_test")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    required_paths = [args.models_dir / "crop_gate_mobilenetv2.pth"] + [
        args.models_dir / f"disease_{crop}_mobilenetv2.pth" for crop in SUPPORTED_CROPS
    ]
    missing = [str(p) for p in required_paths if not p.exists()]
    if missing:
        print("ERROR: Missing required model file(s):\n  - " + "\n  - ".join(missing), file=sys.stderr, flush=True)
        sys.exit(1)

    gate_model, gate_classes, gate_threshold = load_stage_model(required_paths[0], device)
    disease_models = {
        crop: load_stage_model(args.models_dir / f"disease_{crop}_mobilenetv2.pth", device)
        for crop in SUPPORTED_CROPS
    }

    tf = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])

    eval_samples: list[tuple[Path, str]] = []
    for crop in SUPPORTED_CROPS:
        class_names, _, _, test_items, _ = collect_crop_disease_samples(
            crop, args.plantvillage_dir, args.paddy_sethy_dir, args.paddy_hasan_dir, args.banana_dir, seed=args.seed
        )
        for path, lbl_idx, _ in test_items:
            eval_samples.append((path, class_names[lbl_idx]))

    _, _, gate_test_items, _ = collect_gate_samples(
        args.plantvillage_dir, args.paddy_sethy_dir, args.paddy_hasan_dir, args.banana_dir, args.not_leaf_dir, seed=args.seed
    )
    not_sup_idx = gate_classes.index("not_supported")
    for path, lbl_idx, _ in gate_test_items:
        if lbl_idx == not_sup_idx:
            eval_samples.append((path, "not_supported"))

    y_true = [lbl for _, lbl in eval_samples]
    y_pred = [
        predict_two_stage(p, gate_model, gate_classes, gate_threshold, disease_models, tf, device)
        for p, _ in eval_samples
    ]
    labels = sorted(set(y_true) | set(y_pred))
    acc = float(np.mean([t == p for t, p in zip(y_true, y_pred)]))

    field_images = list_images(args.field_test_dir)
    if not field_images:
        field_result: dict[str, object] = {
            "field_accuracy": None,
            "message": "Field accuracy is unknown (ml/data/field_test is empty).",
        }
        print("\nField accuracy is unknown (ml/data/field_test is empty).", flush=True)
    else:
        field_true = [p.parent.name for p in field_images]
        field_pred = [
            predict_two_stage(p, gate_model, gate_classes, gate_threshold, disease_models, tf, device)
            for p in field_images
        ]
        field_acc = round(float(np.mean([t == p for t, p in zip(field_true, field_pred)])), 4)
        field_result = {"field_accuracy": field_acc, "count": len(field_images)}
        print(f"\nField Test Accuracy ({len(field_images)} images): {field_acc:.4f}", flush=True)

    summary = {
        "end_to_end_accuracy": round(acc, 4),
        "test_total": len(eval_samples),
        "labels": labels,
        "classification_report": classification_report(y_true, y_pred, labels=labels, output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        "field_test": field_result,
    }
    out_path = args.models_dir / "two_stage_eval.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"End-to-End Two-Stage Accuracy: {acc:.4f} ({len(eval_samples)} samples)", flush=True)
    print(f"Saved evaluation to {out_path}", flush=True)


if __name__ == "__main__":
    main()
