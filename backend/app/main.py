from collections import defaultdict, deque
from contextlib import asynccontextmanager
import hmac
import os
from pathlib import Path
import random
import time
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from sqlalchemy import desc, inspect, text
from sqlalchemy.orm import Session

from app.auth import create_farmer_token, require_device_api_key, require_farmer_auth
from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.models import Field, ImageRecord, Report, RobotCommand, SensorReading, utc_now
from app.pdf_export import render_report_pdf
from app.predictor import get_predictor
from app.schemas import (
    CropStatus,
    FieldOut,
    ImageOut,
    LoginRequest,
    LoginResponse,
    PredictOut,
    ReportOut,
    RobotCommandAck,
    RobotCommandCreate,
    RobotCommandOut,
    RobotStatusOut,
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


def _simulated_location(field_name: str, seed_offset: int = 0) -> tuple[float, float, str]:
    """Return simulated Demo coordinates around a sample farm plot."""
    base_lat, base_lng = 12.9716, 77.5946
    rng = random.Random(f"{field_name}:{seed_offset}")
    lat = round(base_lat + rng.uniform(-0.0018, 0.0018), 5)
    lng = round(base_lng + rng.uniform(-0.0018, 0.0018), 5)
    return lat, lng, f"{field_name} (Demo GPS)"


def _ensure_report_location_columns() -> None:
    """Add Phase 6 location columns to existing SQLite databases if missing."""
    inspector = inspect(engine)
    if "reports" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("reports")}
    statements = []
    if "latitude" not in existing:
        statements.append("ALTER TABLE reports ADD COLUMN latitude FLOAT")
    if "longitude" not in existing:
        statements.append("ALTER TABLE reports ADD COLUMN longitude FLOAT")
    if "location_label" not in existing:
        statements.append("ALTER TABLE reports ADD COLUMN location_label VARCHAR(120)")
    if "is_location_demo" not in existing:
        statements.append("ALTER TABLE reports ADD COLUMN is_location_demo BOOLEAN NOT NULL DEFAULT 1")
    if statements:
        with engine.begin() as conn:
            for stmt in statements:
                conn.execute(text(stmt))


def seed_initial_data(db: Session) -> None:
    """Seed default fields and demo reports when the database is empty."""
    for name in ("North Field", "East Field", "South Field"):
        if db.query(Field).filter(Field.name == name).first() is None:
            db.add(Field(name=name, crop_type="Tomato"))
    db.commit()

    default_field = db.query(Field).filter(Field.name == "North Field").first()
    assert default_field is not None

    if db.query(Report).count() == 0:
        demo_reports = [
            Report(
                field_id=default_field.id,
                title="Leaf problem",
                status="act_now",
                summary="Spots seen on lower leaves in North Field.",
                next_step="Show this leaf to your local agriculture officer or Krishi Vigyan Kendra.",
                latitude=12.9721,
                longitude=77.5941,
                location_label="North Field - Row 3 (Demo GPS)",
                is_location_demo=True,
                is_demo=True,
            ),
            Report(
                field_id=default_field.id,
                title="Dry soil",
                status="watch",
                summary="Soil moisture is dropping below ideal range.",
                next_step="Check field irrigation and plan watering soon.",
                latitude=12.9713,
                longitude=77.5952,
                location_label="East Edge - Plot B (Demo GPS)",
                is_location_demo=True,
                is_demo=True,
            ),
            Report(
                field_id=default_field.id,
                title="Healthy leaves",
                status="good",
                summary="Leaves look green and healthy.",
                next_step="Keep normal watering and field care.",
                latitude=12.9709,
                longitude=77.5938,
                location_label="South Row - Plot A (Demo GPS)",
                is_location_demo=True,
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
        image_url=f"/images/{report.image_id}" if report.image_id is not None else None,
        title=report.title,
        status=report.status,  # type: ignore[arg-type]
        summary=report.summary,
        next_step=report.next_step,
        latitude=report.latitude,
        longitude=report.longitude,
        location_label=report.location_label,
        is_location_demo=report.is_location_demo,
        is_demo=report.is_demo,
        created_at=report.created_at,
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_report_location_columns()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    get_predictor()
    yield


cors_origins_env = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
cors_origins = [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]

app = FastAPI(title="AGRO NOVA API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status for frontend connectivity checks."""
    return {"status": "ok", "service": "agro-nova-backend"}


LOGIN_WINDOW_SECONDS = 60
LOGIN_MAX_ATTEMPTS = 5
_failed_login_attempts: dict[str, deque[float]] = defaultdict(deque)


@app.post("/auth/login", response_model=LoginResponse)
def farmer_login(payload: LoginRequest, request: Request) -> LoginResponse:
    """Authenticate the farmer with their PIN and return a signed bearer token."""
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    attempts = _failed_login_attempts[client_ip]
    while attempts and now - attempts[0] > LOGIN_WINDOW_SECONDS:
        attempts.popleft()
    if len(attempts) >= LOGIN_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait 1 minute.",
        )

    if not hmac.compare_digest(payload.pin, settings.farmer_pin):
        attempts.append(now)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect PIN",
        )
    attempts.clear()
    return LoginResponse(access_token=create_farmer_token())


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
    _: str = Depends(require_farmer_auth),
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


async def _validate_and_save_image(
    file: UploadFile,
    field_id: int | None,
    is_demo: bool,
    db: Session,
) -> tuple[ImageRecord, bytes]:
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
    return record, contents


@app.post("/images", response_model=ImageOut, status_code=status.HTTP_201_CREATED)
async def upload_image(
    file: UploadFile = File(...),
    field_id: int | None = Form(default=None),
    is_demo: bool = Form(default=True),
    _: str = Depends(require_device_api_key),
    db: Session = Depends(get_db),
) -> ImageOut:
    """Upload a crop image from the robot or simulator (requires device API key)."""
    if field_id is not None:
        _resolve_field(db, field_id, None)

    record, _ = await _validate_and_save_image(file, field_id, is_demo, db)
    return ImageOut.model_validate(record)


@app.get("/images/{image_id}")
def get_image(
    image_id: int,
    _: str = Depends(require_farmer_auth),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Serve a previously uploaded crop image."""
    record = db.query(ImageRecord).filter(ImageRecord.id == image_id).first()
    if record is None or not Path(record.file_path).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found",
        )
    return FileResponse(path=record.file_path, media_type=record.content_type)


@app.post("/predict", response_model=PredictOut, status_code=status.HTTP_201_CREATED)
async def predict_leaf(
    file: UploadFile = File(...),
    field_name: str = Form(default="North Field"),
    _: str = Depends(require_farmer_auth),
    db: Session = Depends(get_db),
) -> PredictOut:
    """Check a farmer-uploaded leaf photo and save the result as a report."""
    field = _resolve_field(db, None, field_name)
    predictor = get_predictor()

    record, contents = await _validate_and_save_image(file, field.id, True, db)
    try:
        result = predictor.predict(contents, record.filename)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if result.is_demo != record.is_demo:
        record.is_demo = result.is_demo
        db.commit()

    lat, lng, loc_label = _simulated_location(field.name, seed_offset=record.id)
    report = Report(
        field_id=field.id,
        image_id=record.id,
        title=result.title,
        status=result.status,
        summary=result.summary,
        next_step=result.next_step,
        latitude=lat,
        longitude=lng,
        location_label=loc_label,
        is_location_demo=True,
        is_demo=result.is_demo,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return PredictOut(
        report_id=report.id,
        image_id=record.id,
        image_url=f"/images/{record.id}",
        field_name=field.name,
        crop=result.crop,
        label=result.label,
        is_not_tomato=result.label in {"not_tomato", "not_supported"},
        title=report.title,
        status=result.status,
        confidence_level=result.confidence_level,
        confidence_score=result.confidence_score,
        summary=report.summary,
        next_step=report.next_step,
        latitude=report.latitude,
        longitude=report.longitude,
        location_label=report.location_label,
        is_location_demo=report.is_location_demo,
        is_demo=report.is_demo,
        created_at=report.created_at,
    )


@app.get("/reports", response_model=list[ReportOut])
def list_reports(
    limit: int = Query(default=50, ge=1, le=100),
    _: str = Depends(require_farmer_auth),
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
def get_report(
    report_id: int,
    _: str = Depends(require_farmer_auth),
    db: Session = Depends(get_db),
) -> ReportOut:
    """Return a single crop inspection report by ID."""
    report = db.query(Report).filter(Report.id == report_id).first()
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        )
    return _serialize_report(report)


@app.get("/reports/{report_id}/pdf")
def download_report_pdf(
    report_id: int,
    lang: str = Query(default="en", pattern="^(en|kn|hi)$"),
    _: str = Depends(require_farmer_auth),
    db: Session = Depends(get_db),
) -> Response:
    """Download a crop inspection report as a PDF in English, Kannada, or Hindi."""
    report = db.query(Report).filter(Report.id == report_id).first()
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        )
    pdf_bytes = render_report_pdf(report, lang=lang)
    filename = f"agro-nova-report-{report.id}-{lang}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _serialize_command(cmd: RobotCommand) -> RobotCommandOut:
    return RobotCommandOut(
        id=cmd.id,
        field_id=cmd.field_id,
        field_name=cmd.field.name,
        command=cmd.command,  # type: ignore[arg-type]
        status=cmd.status,  # type: ignore[arg-type]
        is_demo=cmd.is_demo,
        created_at=cmd.created_at,
        acknowledged_at=cmd.acknowledged_at,
    )


@app.get("/fields", response_model=list[FieldOut])
def list_fields(
    _: str = Depends(require_farmer_auth),
    db: Session = Depends(get_db),
) -> list[FieldOut]:
    """Return available farm fields."""
    fields = db.query(Field).order_by(Field.id.asc()).all()
    return [FieldOut.model_validate(f) for f in fields]


@app.get("/robot/status", response_model=RobotStatusOut)
def get_robot_status(
    _: str = Depends(require_farmer_auth),
    db: Session = Depends(get_db),
) -> RobotStatusOut:
    """Return latest robot status, battery, active field, and latest command."""
    latest_reading = (
        db.query(SensorReading)
        .order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
        .first()
    )
    latest_cmd = (
        db.query(RobotCommand)
        .order_by(desc(RobotCommand.created_at), desc(RobotCommand.id))
        .first()
    )
    if latest_reading is None:
        return RobotStatusOut(
            robot_status="idle",
            battery_pct=85,
            field_id=latest_cmd.field_id if latest_cmd else None,
            field_name=latest_cmd.field.name if latest_cmd else "North Field",
            latest_command=_serialize_command(latest_cmd) if latest_cmd else None,
            is_demo=True,
            updated_at=latest_cmd.created_at if latest_cmd else None,
        )

    return RobotStatusOut(
        robot_status=latest_reading.robot_status,
        battery_pct=latest_reading.battery_pct,
        field_id=latest_reading.field_id,
        field_name=latest_reading.field.name,
        latest_command=_serialize_command(latest_cmd) if latest_cmd else None,
        is_demo=latest_reading.is_demo,
        updated_at=latest_reading.recorded_at,
    )


@app.post("/robot/commands", response_model=RobotCommandOut, status_code=status.HTTP_201_CREATED)
def create_robot_command(
    payload: RobotCommandCreate,
    _: str = Depends(require_farmer_auth),
    db: Session = Depends(get_db),
) -> RobotCommandOut:
    """Queue a start or stop command for the robot (or simulator) to poll."""
    field = _resolve_field(db, payload.field_id, payload.field_name)

    # Cancel older pending commands so the robot always acts on the latest intent
    pending_cmds = (
        db.query(RobotCommand)
        .filter(RobotCommand.status == "pending")
        .all()
    )
    for old_cmd in pending_cmds:
        old_cmd.status = "cancelled"

    cmd = RobotCommand(
        field_id=field.id,
        command=payload.command,
        status="pending",
        is_demo=payload.is_demo,
    )
    db.add(cmd)
    db.commit()
    db.refresh(cmd)
    return _serialize_command(cmd)


@app.get("/robot/commands/next", response_model=RobotCommandOut | None)
def poll_next_robot_command(
    _: str = Depends(require_device_api_key),
    db: Session = Depends(get_db),
) -> RobotCommandOut | None:
    """Poll the oldest pending command for the robot (requires device API key)."""
    cmd = (
        db.query(RobotCommand)
        .filter(RobotCommand.status == "pending")
        .order_by(RobotCommand.created_at.asc(), RobotCommand.id.asc())
        .first()
    )
    if cmd is None:
        return None
    return _serialize_command(cmd)


@app.post("/robot/commands/{command_id}/ack", response_model=RobotCommandOut)
def acknowledge_robot_command(
    command_id: int,
    payload: RobotCommandAck,
    _: str = Depends(require_device_api_key),
    db: Session = Depends(get_db),
) -> RobotCommandOut:
    """Acknowledge or complete a polled robot command (requires device API key)."""
    cmd = db.query(RobotCommand).filter(RobotCommand.id == command_id).first()
    if cmd is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Command not found",
        )
    cmd.status = payload.status
    cmd.acknowledged_at = utc_now()
    db.commit()
    db.refresh(cmd)
    return _serialize_command(cmd)
