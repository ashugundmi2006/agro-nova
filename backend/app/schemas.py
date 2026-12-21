from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field as PydanticField

RobotStatus = Literal["idle", "inspecting", "charging", "stopped", "error"]
CropStatus = Literal["good", "watch", "act_now"]
ConfidenceLevel = Literal["high", "medium", "low"]


class SensorReadingCreate(BaseModel):
    field_id: int | None = PydanticField(default=None, ge=1)
    field_name: str | None = PydanticField(default=None, min_length=1, max_length=120)
    temperature_c: float = PydanticField(ge=-20.0, le=70.0)
    humidity_pct: float = PydanticField(ge=0.0, le=100.0)
    soil_moisture_pct: float = PydanticField(ge=0.0, le=100.0)
    robot_status: RobotStatus = "idle"
    battery_pct: int = PydanticField(default=85, ge=0, le=100)
    is_demo: bool = True


class SensorReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    field_id: int
    field_name: str
    temperature_c: float
    humidity_pct: float
    soil_moisture_pct: float
    robot_status: str
    battery_pct: int
    crop_status: CropStatus
    is_demo: bool
    recorded_at: datetime


class ImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    field_id: int | None
    filename: str
    content_type: str
    size_bytes: int
    is_demo: bool
    uploaded_at: datetime


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    field_id: int
    field_name: str
    image_id: int | None
    image_url: str | None = None
    title: str
    status: CropStatus
    summary: str
    next_step: str
    latitude: float | None = None
    longitude: float | None = None
    location_label: str | None = None
    is_location_demo: bool = True
    is_demo: bool
    created_at: datetime


class PredictOut(BaseModel):
    report_id: int
    image_id: int
    image_url: str
    field_name: str
    title: str
    status: CropStatus
    confidence_level: ConfidenceLevel
    confidence_score: float
    summary: str
    next_step: str
    latitude: float | None = None
    longitude: float | None = None
    location_label: str | None = None
    is_location_demo: bool = True
    is_demo: bool
    created_at: datetime
