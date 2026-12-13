from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.auth import require_device_api_key
from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.models import Field, ImageRecord, Report, SensorReading
from app.schemas import (
    CropStatus,
    ImageOut,
    ReportOut,
    SensorReadingCreate,
    SensorReadingOut,
)

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB


def compute_crop_status(
    temperature_c: float,
    humidity_pct: float,
    soil_moisture_pct: float,
) -> CropStatus:
    """Derive simple farmer-friendly crop status from sensor thresholds."""
    if soil_moisture_pct < 25.0 or temperature_c > 40.0 or humidity_pct > 90.0:
        return "act_now"
    if soil_moisture_pct < 40.0 or temperature_c > 35.0 or humidity_pct > 80.0:
        return "watch"
    return "good"


def seed_initial_data(db: Session) -> None:
    """Seed a default field and demo reports when the database is empty."""
    default_field = db.query(Field).filter(Field.name == "North Field").first()
    if default_field is None:
        default_field = Field(name="North Field", crop_type="Tomato")
        db.add(default_field)
        db.commit()
        db.refresh(default_field)

    if db.query(Report).count() == 0:
        demo_reports = [
            Report(
                field_id=default_field.id,
                title="Leaf problem",
                status="act_now",
                summary="Spots seen on lower leaves in North Field.",
                next_step="Show this leaf to your local agriculture officer or Krishi Vigyan Kendra.",
                is_demo=True,
            ),
            Report(
                field_id=default_field.id,
                title="Dry soil",
                status="watch",
                summary="Soil moisture is dropping below ideal range.",
                next_step="Check field irrigation and plan watering soon.",
                is_demo=True,
            ),
            Report(
                field_id=default_field.id,
                title="Healthy leaves",
                status="good",
                summary="Leaves look green and healthy.",
                next_step="Keep normal watering and field care.",
                is_demo=True,
            ),
        ]
        db.add_all(demo_reports)
        db.commit()


def _resolve_field(db: Session, field_id: int | None, field_name: str | None) -> Field:
    if field_id is not None:
        field = db.query(Field).filter(Field.id == field_id).first()
        if field is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Field not found",
            )
        return field

    target_name = field_name or "North Field"
    field = db.query(Field).filter(Field.name == target_name).first()
    if field is None:
        field = Field(name=target_name, crop_type="Tomato")
        db.add(field)
        db.commit()
        db.refresh(field)
    return field


def _serialize_reading(reading: SensorReading) -> SensorReadingOut:
    return SensorReadingOut(
        id=reading.id,
        field_id=reading.field_id,
        field_name=reading.field.name,
        temperature_c=reading.temperature_c,
        humidity_pct=reading.humidity_pct,
        soil_moisture_pct=reading.soil_moisture_pct,
        robot_status=reading.robot_status,
        battery_pct=reading.battery_pct,
        crop_status=compute_crop_status(
            reading.temperature_c,
            reading.humidity_pct,
            reading.soil_moisture_pct,
        ),
        is_demo=reading.is_demo,
        recorded_at=reading.recorded_at,
    )


def _serialize_report(report: Report) -> ReportOut:
    return ReportOut(
        id=report.id,
        field_id=report.field_id,
        field_name=report.field.name,
        image_id=report.image_id,
        title=report.title,
        status=report.status,  # type: ignore[arg-type]
        summary=report.summary,
        next_step=report.next_step,
        is_demo=report.is_demo,
        created_at=report.created_at,
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(title="AGRO NOVA API", version="0.3.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status for frontend connectivity checks."""
    return {"status": "ok", "service": "agro-nova-backend"}


@app.post("/sensor-data", response_model=SensorReadingOut, status_code=status.HTTP_201_CREATED)
def create_sensor_reading(
    payload: SensorReadingCreate,
    _: str = Depends(require_device_api_key),
    db: Session = Depends(get_db),
) -> SensorReadingOut:
    """Save a new robot or simulator sensor reading (requires device API key)."""
    field = _resolve_field(db, payload.field_id, payload.field_name)
    reading = SensorReading(
        field_id=field.id,
        temperature_c=payload.temperature_c,
        humidity_pct=payload.humidity_pct,
        soil_moisture_pct=payload.soil_moisture_pct,
        robot_status=payload.robot_status,
        battery_pct=payload.battery_pct,
        is_demo=payload.is_demo,
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)
    return _serialize_reading(reading)


@app.get("/sensor-data", response_model=list[SensorReadingOut])
def list_sensor_readings(
    field_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[SensorReadingOut]:
    """Return latest sensor readings, newest first."""
    query = db.query(SensorReading)
    if field_id is not None:
        query = query.filter(SensorReading.field_id == field_id)
    readings = (
        query.order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
        .limit(limit)
        .all()
    )
    return [_serialize_reading(r) for r in readings]


@app.post("/images", response_model=ImageOut, status_code=status.HTTP_201_CREATED)
async def upload_image(
    file: UploadFile = File(...),
    field_id: int | None = Form(default=None),
    is_demo: bool = Form(default=True),
    _: str = Depends(require_device_api_key),
    db: Session = Depends(get_db),
) -> ImageOut:
    """Upload a crop image from the robot or simulator (requires device API key)."""
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image type. Use JPEG, PNG, or WebP.",
        )

    contents = await file.read()
    if not contents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(contents) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image is too large. Maximum size is 5 MB.",
        )

    if field_id is not None:
        _resolve_field(db, field_id, None)

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "image.jpg").suffix.lower() or ".jpg"
    stored_name = f"{uuid4().hex}{ext}"
    stored_path = settings.upload_dir / stored_name
    stored_path.write_bytes(contents)

    record = ImageRecord(
        field_id=field_id,
        filename=file.filename or stored_name,
        content_type=file.content_type,
        file_path=str(stored_path),
        size_bytes=len(contents),
        is_demo=is_demo,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return ImageOut.model_validate(record)


@app.get("/reports", response_model=list[ReportOut])
def list_reports(
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[ReportOut]:
    """Return crop inspection reports, newest first."""
    reports = (
        db.query(Report)
        .order_by(desc(Report.created_at), desc(Report.id))
        .limit(limit)
        .all()
    )
    return [_serialize_report(r) for r in reports]


@app.get("/reports/{report_id}", response_model=ReportOut)
def get_report(report_id: int, db: Session = Depends(get_db)) -> ReportOut:
    """Return a single crop inspection report by ID."""
    report = db.query(Report).filter(Report.id == report_id).first()
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        )
    return _serialize_report(report)
