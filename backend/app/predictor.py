from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from typing import Literal, Protocol

from app.schemas import CropStatus

ConfidenceLevel = Literal["high", "medium", "low"]

DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parent.parent.parent / "ml" / "models" / "tomato_mobilenetv2.pth"
)

CLASS_DETAILS: dict[str, tuple[str, CropStatus, str]] = {
    "Tomato___healthy": (
        "Healthy tomato leaves",
        "good",
        "Your tomato leaves look green and healthy.",
    ),
    "Tomato___Bacterial_spot": (
        "Tomato leaf problem: Bacterial spot",
        "act_now",
        "Dark spots seen on the tomato leaf.",
    ),
    "Tomato___Early_blight": (
        "Tomato leaf problem: Early blight",
        "watch",
        "Brown ring spots seen on the tomato leaf.",
    ),
    "Tomato___Late_blight": (
        "Tomato leaf problem: Late blight",
        "act_now",
        "Large dark patches seen on the tomato leaf.",
    ),
    "Tomato___Leaf_Mold": (
        "Tomato leaf problem: Leaf mold",
        "watch",
        "Yellow spots and mold seen on the tomato leaf.",
    ),
    "Tomato___Septoria_leaf_spot": (
        "Tomato leaf problem: Septoria leaf spot",
        "watch",
        "Small circular spots seen on the tomato leaf.",
    ),
    "Tomato___Spider_mites Two-spotted_spider_mite": (
        "Tomato leaf problem: Spider mites",
        "watch",
        "Tiny speckles seen on the tomato leaf.",
    ),
    "Tomato___Target_Spot": (
        "Tomato leaf problem: Target spot",
        "watch",
        "Target-shaped spots seen on the tomato leaf.",
    ),
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": (
        "Tomato leaf problem: Yellow leaf curl",
        "act_now",
        "Leaf yellowing and curling seen on the tomato leaf.",
    ),
    "Tomato___Tomato_mosaic_virus": (
        "Tomato leaf problem: Mosaic virus",
        "act_now",
        "Light and dark patterns seen on the tomato leaf.",
    ),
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
    is_demo: bool = False


class LeafPredictor(Protocol):
    """Clean predictor interface so models can be swapped without changing routes."""

    def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
        ...


class MockLeafPredictor:
    """Fallback demo predictor used when no trained model file is present."""

    _CASES: tuple[PredictionResult, ...] = (
        PredictionResult(
            label="early_leaf_spots",
            title="Leaf problem",
            status="watch",
            confidence_score=0.78,
            confidence_level="medium",
            summary="Early spots seen on the tomato leaf (Demo).",
            next_step="Show this leaf to your local agriculture officer or Krishi Vigyan Kendra.",
            is_demo=True,
        ),
        PredictionResult(
            label="healthy_leaf",
            title="Healthy tomato leaves",
            status="good",
            confidence_score=0.91,
            confidence_level="high",
            summary="Tomato leaf looks green and healthy (Demo).",
            next_step="Keep normal watering and field care.",
            is_demo=True,
        ),
        PredictionResult(
            label="uncertain",
            title="Not sure, please ask an expert",
            status="act_now",
            confidence_score=0.42,
            confidence_level="low",
            summary="Not sure about this leaf photo. Only tomato leaves are supported (Demo).",
            next_step="Take a clearer photo of a tomato leaf in daylight or contact your local agriculture officer or Krishi Vigyan Kendra.",
            is_demo=True,
        ),
    )

    def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
        digest = sha256(image_bytes).digest()
        index = digest[0] % len(self._CASES)
        return self._CASES[index]


class TomatoMobileNetPredictor:
    """Real MobileNetV2 predictor trained on PlantVillage tomato leaf classes."""

    def __init__(self, model_path: Path = DEFAULT_MODEL_PATH) -> None:
        import torch
        from PIL import Image
        from torchvision import models, transforms

        self._torch = torch
        self._image_cls = Image
        self._device = torch.device("cpu")

        checkpoint = torch.load(model_path, map_location=self._device, weights_only=True)
        self.class_names: list[str] = checkpoint["class_names"]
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
        try:
            with self._image_cls.open(BytesIO(image_bytes)) as img:
                tensor = self.transform(img.convert("RGB")).unsqueeze(0).to(self._device)
        except Exception as exc:
            raise ValueError("Invalid or corrupted image file.") from exc

        with self._torch.no_grad():
            logits = self.model(tensor)
            probs = self._torch.softmax(logits, dim=1)[0]
            conf_tensor, idx_tensor = self._torch.max(probs, dim=0)

        confidence = float(conf_tensor.item())
        label = self.class_names[int(idx_tensor.item())]

        if label == "not_tomato" and confidence >= 0.50:
            confidence_level: ConfidenceLevel = "high" if confidence >= 0.85 else "medium"
            return PredictionResult(
                label="not_tomato",
                title="This does not look like a tomato leaf",
                status="watch",
                confidence_score=round(confidence, 4),
                confidence_level=confidence_level,
                summary="This does not look like a tomato leaf. Only tomato leaves are supported.",
                next_step="Please take a clear photo of a tomato leaf.",
                is_demo=False,
            )

        if confidence < self.confidence_threshold:
            return PredictionResult(
                label="uncertain",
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
            (
                "Tomato leaf problem",
                "watch",
                "Possible issue seen on the tomato leaf.",
            ),
        )
        next_step = (
            "Keep normal watering and field care."
            if status == "good"
            else "Show this tomato leaf to your local agriculture officer or Krishi Vigyan Kendra."
        )
        confidence_level: ConfidenceLevel = "high" if confidence >= 0.85 else "medium"

        return PredictionResult(
            label=label,
            title=title,
            status=status,
            confidence_score=round(confidence, 4),
            confidence_level=confidence_level,
            summary=summary,
            next_step=next_step,
            is_demo=False,
        )


_cached_predictor: LeafPredictor | None = None


def get_predictor() -> LeafPredictor:
    """Return the trained MobileNetV2 predictor when available, else mock."""
    global _cached_predictor
    if os.getenv("AGRO_NOVA_USE_MOCK_PREDICTOR") == "1":
        return MockLeafPredictor()
    if _cached_predictor is not None:
        return _cached_predictor
    if DEFAULT_MODEL_PATH.exists():
        _cached_predictor = TomatoMobileNetPredictor(DEFAULT_MODEL_PATH)
        return _cached_predictor
    return MockLeafPredictor()
