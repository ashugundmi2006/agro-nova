"""Two-stage crop gate + per-crop MobileNetV2 disease predictor (no mock fallback)."""

from dataclasses import dataclass
from io import BytesIO
import logging
from pathlib import Path
from typing import Literal, Protocol

from PIL import Image

from app.schemas import CropStatus

logger = logging.getLogger(__name__)

ConfidenceLevel = Literal["high", "medium", "low"]
SUPPORTED_CROPS = ("tomato", "paddy", "maize", "banana")
MODELS_DIR = Path(__file__).resolve().parent.parent.parent / "ml" / "models"

CLASS_DETAILS: dict[str, tuple[str, CropStatus, str]] = {
    # Tomato
    "Tomato___healthy": ("Healthy tomato leaves", "good", "Your tomato leaves look green and healthy."),
    "Tomato___Bacterial_spot": ("Tomato leaf problem: Bacterial spot", "act_now", "Dark spots seen on the tomato leaf."),
    "Tomato___Early_blight": ("Tomato leaf problem: Early blight", "watch", "Brown ring spots seen on the tomato leaf."),
    "Tomato___Late_blight": ("Tomato leaf problem: Late blight", "act_now", "Large dark patches seen on the tomato leaf."),
    "Tomato___Leaf_Mold": ("Tomato leaf problem: Leaf mold", "watch", "Yellow spots and mold seen on the tomato leaf."),
    "Tomato___Septoria_leaf_spot": ("Tomato leaf problem: Septoria leaf spot", "watch", "Small circular spots seen on the tomato leaf."),
    "Tomato___Spider_mites Two-spotted_spider_mite": ("Tomato leaf problem: Spider mites", "watch", "Tiny speckles seen on the tomato leaf."),
    "Tomato___Target_Spot": ("Tomato leaf problem: Target spot", "watch", "Target-shaped spots seen on the tomato leaf."),
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": ("Tomato leaf problem: Yellow leaf curl", "act_now", "Leaf yellowing and curling seen on the tomato leaf."),
    "Tomato___Tomato_mosaic_virus": ("Tomato leaf problem: Mosaic virus", "act_now", "Light and dark patterns seen on the tomato leaf."),
    # Paddy
    "Paddy___healthy": ("Healthy paddy leaves", "good", "Your paddy leaves look green and healthy."),
    "Paddy___Bacterial_Blight": ("Paddy leaf problem: Bacterial blight", "act_now", "Streaks or yellowing seen on the paddy leaf."),
    "Paddy___Blast": ("Paddy leaf problem: Leaf blast", "act_now", "Spindle-shaped spots seen on the paddy leaf."),
    "Paddy___Brown_Spot": ("Paddy leaf problem: Brown spot", "watch", "Brown oval spots seen on the paddy leaf."),
    "Paddy___Tungro": ("Paddy leaf problem: Tungro", "act_now", "Yellow-orange discoloration seen on the paddy leaf."),
    # Maize
    "Corn_(maize)___healthy": ("Healthy maize leaves", "good", "Your maize leaves look green and healthy."),
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot": ("Maize leaf problem: Gray leaf spot", "watch", "Gray rectangular spots seen on the maize leaf."),
    "Corn_(maize)___Common_rust_": ("Maize leaf problem: Common rust", "watch", "Rust-colored spots seen on the maize leaf."),
    "Corn_(maize)___Northern_Leaf_Blight": ("Maize leaf problem: Northern leaf blight", "act_now", "Long gray-green lesions seen on the maize leaf."),
    # Banana
    "Banana___Healthy": ("Healthy banana leaves", "good", "Your banana leaves look green and healthy."),
    "Banana___Sigatoka": ("Banana leaf problem: Sigatoka", "act_now", "Yellow or brown streaks seen on the banana leaf."),
    "Banana___Cordana": ("Banana leaf problem: Cordana leaf spot", "watch", "Oval brown spots seen on the banana leaf."),
    "Banana___Pestalotiopsis": ("Banana leaf problem: Pestalotiopsis", "watch", "Dry brown patches seen on the banana leaf."),
}


@dataclass(frozen=True)
class PredictionResult:
    label: str
    title: str
    status: CropStatus
    confidence_score: float
    confidence_level: ConfidenceLevel
    summary: str
    next_step: str
    crop: str | None = None
    is_demo: bool = False


class LeafPredictor(Protocol):
    """Clean predictor interface so models can be swapped without changing routes."""

    def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
        ...


def _validate_image_bytes(image_bytes: bytes) -> Image.Image:
    try:
        with Image.open(BytesIO(image_bytes)) as img:
            return img.convert("RGB")
    except Exception as exc:
        raise ValueError("Invalid or corrupted image file.") from exc


class UnavailablePredictor:
    """Returned when required Stage 1 or Stage 2 model files are missing or unreadable."""

    def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
        _validate_image_bytes(image_bytes)
        return PredictionResult(
            label="unavailable",
            crop=None,
            title="Crop check unavailable",
            status="watch",
            confidence_score=0.0,
            confidence_level="low",
            summary="Crop check is currently unavailable because the model files are not ready.",
            next_step="Please try again later or ask your local agriculture officer or Krishi Vigyan Kendra.",
            is_demo=False,
        )


class TwoStageCropPredictor:
    """Stage 1 crop gate (tomato, paddy, maize, banana, not_supported) + Stage 2 disease model."""

    def __init__(self, models_dir: Path = MODELS_DIR) -> None:
        import torch
        from torchvision import models, transforms

        self._torch = torch
        self._device = torch.device("cpu")

        gate_path = models_dir / "crop_gate_mobilenetv2.pth"
        self.gate_model, self.gate_classes, self.gate_threshold, image_size = self._load_model(
            gate_path, models, torch
        )

        self.disease_models: dict[str, tuple[object, list[str], float]] = {}
        for crop in SUPPORTED_CROPS:
            crop_path = models_dir / f"disease_{crop}_mobilenetv2.pth"
            model, classes, threshold, _ = self._load_model(crop_path, models, torch)
            self.disease_models[crop] = (model, classes, threshold)

        self.transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(image_size),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])

    def _load_model(self, path: Path, models_mod, torch_mod):
        checkpoint = torch_mod.load(path, map_location=self._device, weights_only=True)
        class_names: list[str] = list(checkpoint["class_names"])
        threshold = float(checkpoint["confidence_threshold"])
        image_size = int(checkpoint.get("image_size", 224))

        model = models_mod.mobilenet_v2(weights=None)
        in_features = model.classifier[1].in_features
        model.classifier[1] = torch_mod.nn.Linear(in_features, len(class_names))
        model.load_state_dict(checkpoint["state_dict"])
        model.eval()
        return model, class_names, threshold, image_size

    def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
        rgb = _validate_image_bytes(image_bytes)
        tensor = self.transform(rgb).unsqueeze(0).to(self._device)

        with self._torch.no_grad():
            gate_probs = self._torch.softmax(self.gate_model(tensor), dim=1)[0]
            gate_conf_t, gate_idx_t = self._torch.max(gate_probs, dim=0)

        gate_conf = float(gate_conf_t.item())
        crop = self.gate_classes[int(gate_idx_t.item())]

        if crop == "not_supported" or gate_conf < self.gate_threshold:
            conf_level: ConfidenceLevel = "high" if gate_conf >= 0.85 else ("medium" if gate_conf >= 0.50 else "low")
            return PredictionResult(
                label="not_supported",
                crop=None,
                title="This crop or photo is not supported",
                status="watch",
                confidence_score=round(gate_conf, 4),
                confidence_level=conf_level,
                summary="Only tomato, paddy, maize, and banana leaves are supported.",
                next_step="Please take a clear photo of a tomato, paddy, maize, or banana leaf.",
                is_demo=False,
            )

        disease_model, disease_classes, disease_threshold = self.disease_models[crop]
        with self._torch.no_grad():
            d_probs = self._torch.softmax(disease_model(tensor), dim=1)[0]
            d_conf_t, d_idx_t = self._torch.max(d_probs, dim=0)

        d_conf = float(d_conf_t.item())
        label = disease_classes[int(d_idx_t.item())]

        if d_conf < disease_threshold:
            return PredictionResult(
                label="uncertain",
                crop=crop,
                title="Not sure, please ask an expert",
                status="act_now",
                confidence_score=round(d_conf, 4),
                confidence_level="low",
                summary="Not sure about this leaf photo.",
                next_step="Take a clearer photo in daylight, or ask your local agriculture officer or Krishi Vigyan Kendra.",
                is_demo=False,
            )

        title, status, summary = CLASS_DETAILS.get(
            label,
            (f"{crop.capitalize()} leaf problem", "watch", f"Possible issue seen on the {crop} leaf."),
        )
        next_step = (
            "Keep normal watering and field care."
            if status == "good"
            else f"Show this {crop} leaf to your local agriculture officer or Krishi Vigyan Kendra."
        )
        conf_level = "high" if d_conf >= 0.85 else "medium"
        return PredictionResult(
            label=label,
            crop=crop,
            title=title,
            status=status,
            confidence_score=round(d_conf, 4),
            confidence_level=conf_level,
            summary=summary,
            next_step=next_step,
            is_demo=False,
        )


class TomatoMobileNetPredictor:
    """11-class MobileNetV2 predictor (10 tomato classes + not_tomato)."""

    def __init__(self, model_path: Path) -> None:
        import torch
        from torchvision import models, transforms

        self._torch = torch
        self._device = torch.device("cpu")

        checkpoint = torch.load(model_path, map_location=self._device, weights_only=True)
        self.class_names: list[str] = list(checkpoint["class_names"])
        self.confidence_threshold: float = float(checkpoint.get("confidence_threshold", 0.65))
        image_size = int(checkpoint.get("image_size", 224))

        model = models.mobilenet_v2(weights=None)
        in_features = model.classifier[1].in_features
        model.classifier[1] = torch.nn.Linear(in_features, len(self.class_names))
        model.load_state_dict(checkpoint["state_dict"])
        model.eval()
        self.model = model

        self.transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(image_size),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])

    def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
        rgb = _validate_image_bytes(image_bytes)
        tensor = self.transform(rgb).unsqueeze(0).to(self._device)

        with self._torch.no_grad():
            probs = self._torch.softmax(self.model(tensor), dim=1)[0]
            conf_t, idx_t = self._torch.max(probs, dim=0)

        confidence = float(conf_t.item())
        label = self.class_names[int(idx_t.item())]

        if label == "not_tomato" and confidence >= 0.50:
            conf_level: ConfidenceLevel = "high" if confidence >= 0.85 else "medium"
            return PredictionResult(
                label="not_tomato",
                crop=None,
                title="This does not look like a tomato leaf",
                status="watch",
                confidence_score=round(confidence, 4),
                confidence_level=conf_level,
                summary="This does not look like a tomato leaf. Only tomato leaves are supported.",
                next_step="Please take a clear photo of a tomato leaf.",
                is_demo=False,
            )

        if confidence < self.confidence_threshold:
            return PredictionResult(
                label="uncertain",
                crop="tomato",
                title="Not sure, please ask an expert",
                status="act_now",
                confidence_score=round(confidence, 4),
                confidence_level="low",
                summary="Not sure about this leaf photo. Only tomato leaves are supported.",
                next_step="Take a clearer photo of a tomato leaf in daylight, or ask your local agriculture officer or Krishi Vigyan Kendra.",
                is_demo=False,
            )

        title, status, summary = CLASS_DETAILS.get(
            label,
            ("Tomato leaf problem", "watch", "Possible issue seen on the tomato leaf."),
        )
        next_step = (
            "Keep normal watering and field care."
            if status == "good"
            else "Show this tomato leaf to your local agriculture officer or Krishi Vigyan Kendra."
        )
        conf_level = "high" if confidence >= 0.85 else "medium"
        return PredictionResult(
            label=label,
            crop="tomato",
            title=title,
            status=status,
            confidence_score=round(confidence, 4),
            confidence_level=conf_level,
            summary=summary,
            next_step=next_step,
            is_demo=False,
        )


_cached_predictor: LeafPredictor | None = None


def get_predictor() -> LeafPredictor:
    """Return TwoStageCropPredictor, else 11-class TomatoMobileNetPredictor, else UnavailablePredictor."""
    global _cached_predictor
    if _cached_predictor is not None:
        return _cached_predictor

    two_stage_required = [MODELS_DIR / "crop_gate_mobilenetv2.pth"] + [
        MODELS_DIR / f"disease_{crop}_mobilenetv2.pth" for crop in SUPPORTED_CROPS
    ]
    if all(p.exists() for p in two_stage_required):
        try:
            _cached_predictor = TwoStageCropPredictor(MODELS_DIR)
            return _cached_predictor
        except Exception as exc:
            logger.warning("Failed to load two-stage models (%s); checking tomato model.", exc)

    tomato_path = MODELS_DIR / "tomato_mobilenetv2.pth"
    if tomato_path.exists():
        try:
            _cached_predictor = TomatoMobileNetPredictor(tomato_path)
            return _cached_predictor
        except Exception as exc:
            logger.warning(
                "Failed to load tomato model from %s (%s); returning UnavailablePredictor.",
                tomato_path,
                exc,
            )
            return UnavailablePredictor()

    logger.warning("No trained model files found in %s; returning UnavailablePredictor.", MODELS_DIR)
    return UnavailablePredictor()
