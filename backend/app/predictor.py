from dataclasses import dataclass
from hashlib import sha256
from typing import Literal, Protocol

from app.schemas import CropStatus

ConfidenceLevel = Literal["high", "medium", "low"]


@dataclass(frozen=True)
class PredictionResult:
    label: str
    title: str
    status: CropStatus
    confidence_score: float
    confidence_level: ConfidenceLevel
    summary: str
    next_step: str
    is_demo: bool = True


class LeafPredictor(Protocol):
    """Clean predictor interface so the mock can be swapped for a real ML model."""

    def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
        ...


class MockLeafPredictor:
    """Deterministic demo predictor used until the real ML model is trained."""

    _CASES: tuple[PredictionResult, ...] = (
        PredictionResult(
            label="early_leaf_spots",
            title="Leaf problem",
            status="watch",
            confidence_score=0.78,
            confidence_level="medium",
            summary="Early spots seen on the leaf (Demo).",
            next_step="Show this leaf to your local agriculture officer or Krishi Vigyan Kendra.",
            is_demo=True,
        ),
        PredictionResult(
            label="healthy_leaf",
            title="Healthy leaves",
            status="good",
            confidence_score=0.91,
            confidence_level="high",
            summary="Leaf looks green and healthy (Demo).",
            next_step="Keep normal watering and field care.",
            is_demo=True,
        ),
        PredictionResult(
            label="uncertain",
            title="Not sure, please ask an expert",
            status="act_now",
            confidence_score=0.42,
            confidence_level="low",
            summary="Not sure about this leaf photo. Please ask an expert (Demo).",
            next_step="Take a clearer photo in daylight or contact your local agriculture officer or Krishi Vigyan Kendra.",
            is_demo=True,
        ),
    )

    def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
        digest = sha256(image_bytes).digest()
        index = digest[0] % len(self._CASES)
        return self._CASES[index]


def get_predictor() -> LeafPredictor:
    """Return the active leaf predictor implementation."""
    return MockLeafPredictor()
