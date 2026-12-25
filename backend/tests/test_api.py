from io import BytesIO
from PIL import Image
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app, seed_initial_data


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "device_api_key", "test-secret-key")
    monkeypatch.setattr(settings, "farmer_pin", "1234")
    monkeypatch.setattr(settings, "auth_secret", "test-auth-secret")

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    seed_initial_data(db)
    db.close()

    def override_get_db():
        db_session = TestingSessionLocal()
        try:
            yield db_session
        finally:
            db_session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def farmer_headers(client: TestClient) -> dict[str, str]:
    resp = client.post("/auth/login", json={"pin": "1234"})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_farmer_login_and_auth_enforcement(client: TestClient):
    assert client.get("/reports").status_code == 401
    assert client.get("/sensor-data").status_code == 401
    assert client.post("/robot/commands", json={"command": "stop"}).status_code == 401

    bad_login = client.post("/auth/login", json={"pin": "9999"})
    assert bad_login.status_code == 401

    good_login = client.post("/auth/login", json={"pin": "1234"})
    assert good_login.status_code == 200
    token = good_login.json()["access_token"]
    assert client.get("/reports", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_farmer_login_rate_limit(client: TestClient):
    from app.main import _failed_login_attempts

    _failed_login_attempts.clear()
    for _ in range(5):
        resp = client.post("/auth/login", json={"pin": "0000"})
        assert resp.status_code == 401
    blocked = client.post("/auth/login", json={"pin": "1234"})
    assert blocked.status_code == 429
    _failed_login_attempts.clear()


def test_post_sensor_data_requires_api_key(client: TestClient):
    payload = {
        "temperature_c": 28.5,
        "humidity_pct": 62.0,
        "soil_moisture_pct": 48.0,
    }
    resp_missing = client.post("/sensor-data", json=payload)
    assert resp_missing.status_code == 401

    resp_wrong = client.post(
        "/sensor-data",
        json=payload,
        headers={"X-API-Key": "wrong-key"},
    )
    assert resp_wrong.status_code == 401


def test_post_sensor_data_validates_bounds(client: TestClient):
    resp = client.post(
        "/sensor-data",
        json={
            "temperature_c": 28.5,
            "humidity_pct": 140.0,
            "soil_moisture_pct": 48.0,
        },
        headers={"X-API-Key": "test-secret-key"},
    )
    assert resp.status_code == 422


def test_sensor_data_round_trip(client: TestClient, farmer_headers: dict[str, str]):
    post_resp = client.post(
        "/sensor-data",
        json={
            "field_name": "North Field",
            "temperature_c": 29.2,
            "humidity_pct": 60.0,
            "soil_moisture_pct": 55.0,
            "robot_status": "inspecting",
            "battery_pct": 88,
            "is_demo": True,
        },
        headers={"X-API-Key": "test-secret-key"},
    )
    assert post_resp.status_code == 201
    created = post_resp.json()
    assert created["temperature_c"] == 29.2
    assert created["crop_status"] == "good"
    assert created["is_demo"] is True

    get_resp = client.get("/sensor-data?limit=5", headers=farmer_headers)
    assert get_resp.status_code == 200
    items = get_resp.json()
    assert len(items) == 1
    assert items[0]["id"] == created["id"]
    assert items[0]["robot_status"] == "inspecting"


def test_upload_image_auth_validation_and_success(client: TestClient):
    unauth = client.post(
        "/images",
        files={"file": ("leaf.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert unauth.status_code == 401

    bad_type = client.post(
        "/images",
        headers={"X-API-Key": "test-secret-key"},
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_type.status_code == 400

    ok = client.post(
        "/images",
        headers={"X-API-Key": "test-secret-key"},
        files={"file": ("leaf.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
        data={"is_demo": "true"},
    )
    assert ok.status_code == 201
    body = ok.json()
    assert body["filename"] == "leaf.png"
    assert body["content_type"] == "image/png"
    assert body["size_bytes"] > 0


def test_reports_list_and_detail(client: TestClient, farmer_headers: dict[str, str]):
    list_resp = client.get("/reports", headers=farmer_headers)
    assert list_resp.status_code == 200
    reports = list_resp.json()
    assert len(reports) >= 3

    first_id = reports[0]["id"]
    detail_resp = client.get(f"/reports/{first_id}", headers=farmer_headers)
    assert detail_resp.status_code == 200
    assert detail_resp.json()["id"] == first_id

    missing_resp = client.get("/reports/999999", headers=farmer_headers)
    assert missing_resp.status_code == 404


def test_predict_validation_and_saved_demo_report(client: TestClient, farmer_headers: dict[str, str]):
    bad_type = client.post(
        "/predict",
        headers=farmer_headers,
        files={"file": ("notes.txt", b"not an image", "text/plain")},
    )
    assert bad_type.status_code == 400

    too_big = client.post(
        "/predict",
        headers=farmer_headers,
        files={"file": ("huge.png", b"x" * (5 * 1024 * 1024 + 1), "image/png")},
    )
    assert too_big.status_code == 400

    corrupt = client.post(
        "/predict",
        headers=farmer_headers,
        files={"file": ("broken.png", b"\x89PNG\r\n\x1a\nleaf", "image/png")},
    )
    assert corrupt.status_code == 400

    buf = BytesIO()
    Image.new("RGB", (64, 64), color=(34, 139, 34)).save(buf, format="PNG")
    ok = client.post(
        "/predict",
        headers=farmer_headers,
        files={"file": ("tomato_leaf.png", buf.getvalue(), "image/png")},
        data={"field_name": "North Field"},
    )
    assert ok.status_code == 201
    pred = ok.json()
    assert pred["confidence_level"] in {"high", "medium", "low"}
    assert pred["report_id"] >= 1

    saved_report = client.get(f"/reports/{pred['report_id']}", headers=farmer_headers)
    assert saved_report.status_code == 200
    report_body = saved_report.json()
    assert report_body["image_id"] == pred["image_id"]

    img_resp = client.get(pred["image_url"], headers=farmer_headers)
    assert img_resp.status_code == 200


def test_get_predictor_returns_unavailable_when_model_missing(
    client: TestClient, farmer_headers: dict[str, str], tmp_path, monkeypatch, caplog
):
    import logging
    from app import predictor as pred_mod

    monkeypatch.setattr(pred_mod, "_cached_predictor", None)
    monkeypatch.setattr(pred_mod, "MODELS_DIR", tmp_path)

    with caplog.at_level(logging.WARNING, logger=pred_mod.logger.name):
        result = pred_mod.get_predictor()

    assert isinstance(result, pred_mod.UnavailablePredictor)
    assert any("UnavailablePredictor" in rec.message for rec in caplog.records)

    buf = BytesIO()
    Image.new("RGB", (64, 64), color=(34, 139, 34)).save(buf, format="PNG")
    resp = client.post(
        "/predict",
        headers=farmer_headers,
        files={"file": ("tomato_leaf.png", buf.getvalue(), "image/png")},
        data={"field_name": "North Field"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["label"] == "unavailable"
    assert body["crop"] is None
    assert body["is_demo"] is False
    combined = f"{body['title']} {body['summary']} {body['next_step']}".lower()
    for forbidden in ("blight", "blast", "rust", "sigatoka", "pesticide", "fungicide", "spray"):
        assert forbidden not in combined


def test_report_locations_and_multilingual_pdf(client: TestClient, farmer_headers: dict[str, str]):
    reports = client.get("/reports", headers=farmer_headers).json()
    assert len(reports) >= 1
    first = reports[0]
    assert first["latitude"] is not None
    assert first["longitude"] is not None
    assert first["is_location_demo"] is True

    for lang in ("en", "kn", "hi"):
        pdf_resp = client.get(f"/reports/{first['id']}/pdf?lang={lang}", headers=farmer_headers)
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        assert pdf_resp.content.startswith(b"%PDF")
        assert len(pdf_resp.content) > 1000


def test_robot_commands_poll_and_ack(client: TestClient, farmer_headers: dict[str, str]):
    fields_resp = client.get("/fields", headers=farmer_headers)
    assert fields_resp.status_code == 200
    fields = fields_resp.json()
    assert len(fields) >= 1
    target_field = fields[0]

    # Farmer queues a start command
    cmd_resp = client.post(
        "/robot/commands",
        headers=farmer_headers,
        json={"command": "start", "field_id": target_field["id"], "is_demo": True},
    )
    assert cmd_resp.status_code == 201
    cmd = cmd_resp.json()
    assert cmd["command"] == "start"
    assert cmd["status"] == "pending"

    # Polling without API key is rejected
    assert client.get("/robot/commands/next").status_code == 401

    # Robot polls next command with API key
    next_resp = client.get(
        "/robot/commands/next",
        headers={"X-API-Key": "test-secret-key"},
    )
    assert next_resp.status_code == 200
    assert next_resp.json()["id"] == cmd["id"]

    # Robot acknowledges command
    ack_resp = client.post(
        f"/robot/commands/{cmd['id']}/ack",
        json={"status": "acknowledged"},
        headers={"X-API-Key": "test-secret-key"},
    )
    assert ack_resp.status_code == 200
    assert ack_resp.json()["status"] == "acknowledged"

    # Queue is now empty
    empty_resp = client.get(
        "/robot/commands/next",
        headers={"X-API-Key": "test-secret-key"},
    )
    assert empty_resp.status_code == 200
    assert empty_resp.json() is None

    # Status endpoint reflects latest command
    status_resp = client.get("/robot/status", headers=farmer_headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["latest_command"]["id"] == cmd["id"]


def test_predict_stage1_not_supported_returns_no_disease_or_advice(
    client: TestClient, farmer_headers: dict[str, str], monkeypatch
):
    from app.predictor import PredictionResult

    class _StubNotSupported:
        def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
            return PredictionResult(
                label="not_supported",
                crop=None,
                title="This crop or photo is not supported",
                status="watch",
                confidence_score=0.91,
                confidence_level="high",
                summary="Only tomato, paddy, maize, and banana leaves are supported.",
                next_step="Please take a clear photo of a tomato, paddy, maize, or banana leaf.",
                is_demo=False,
            )

    monkeypatch.setattr("app.main.get_predictor", lambda: _StubNotSupported())

    buf = BytesIO()
    Image.new("RGB", (64, 64), color=(180, 160, 60)).save(buf, format="PNG")
    resp = client.post(
        "/predict",
        headers=farmer_headers,
        files={"file": ("wheat.png", buf.getvalue(), "image/png")},
        data={"field_name": "North Field"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["label"] == "not_supported"
    assert body["crop"] is None
    assert body["is_not_tomato"] is True
    combined = f"{body['title']} {body['summary']} {body['next_step']}".lower()
    for forbidden in ("blight", "blast", "spot", "mold", "virus", "mite", "pesticide", "fungicide", "spray"):
        assert forbidden not in combined


def test_predict_stage2_uncertain_returns_no_pesticide_advice(
    client: TestClient, farmer_headers: dict[str, str], monkeypatch
):
    from app.predictor import PredictionResult

    class _StubStage2Uncertain:
        def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
            return PredictionResult(
                label="uncertain",
                crop="paddy",
                title="Not sure, please ask an expert",
                status="act_now",
                confidence_score=0.52,
                confidence_level="low",
                summary="Not sure about this leaf photo.",
                next_step="Take a clearer photo in daylight, or ask your local agriculture officer or Krishi Vigyan Kendra.",
                is_demo=False,
            )

    monkeypatch.setattr("app.main.get_predictor", lambda: _StubStage2Uncertain())

    buf = BytesIO()
    Image.new("RGB", (64, 64), color=(80, 140, 60)).save(buf, format="PNG")
    resp = client.post(
        "/predict",
        headers=farmer_headers,
        files={"file": ("paddy.png", buf.getvalue(), "image/png")},
        data={"field_name": "North Field"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["label"] == "uncertain"
    assert body["crop"] == "paddy"
    combined = f"{body['title']} {body['summary']} {body['next_step']}".lower()
    for forbidden in ("pesticide", "fungicide", "spray", "dose", "ml"):
        assert forbidden not in combined


def test_predict_stage2_disease_includes_optional_crop_field(
    client: TestClient, farmer_headers: dict[str, str], monkeypatch
):
    from app.predictor import PredictionResult

    class _StubStage2Disease:
        def predict(self, image_bytes: bytes, filename: str) -> PredictionResult:
            return PredictionResult(
                label="Paddy___Blast",
                crop="paddy",
                title="Paddy leaf problem: Leaf blast",
                status="act_now",
                confidence_score=0.93,
                confidence_level="high",
                summary="Spindle-shaped spots seen on the paddy leaf.",
                next_step="Show this paddy leaf to your local agriculture officer or Krishi Vigyan Kendra.",
                is_demo=False,
            )

    monkeypatch.setattr("app.main.get_predictor", lambda: _StubStage2Disease())

    buf = BytesIO()
    Image.new("RGB", (64, 64), color=(60, 120, 60)).save(buf, format="PNG")
    resp = client.post(
        "/predict",
        headers=farmer_headers,
        files={"file": ("paddy_blast.png", buf.getvalue(), "image/png")},
        data={"field_name": "North Field"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["crop"] == "paddy"
    assert body["label"] == "Paddy___Blast"


def test_locale_files_have_identical_keys_and_phase_b_keys():
    import json
    from pathlib import Path

    locales_dir = Path(__file__).resolve().parents[2] / "frontend" / "src" / "locales"

    def flatten_keys(d: dict, prefix: str = "") -> set[str]:
        keys: set[str] = set()
        for k, v in d.items():
            full = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                keys |= flatten_keys(v, full)
            else:
                keys.add(full)
        return keys

    key_sets = {}
    for lang in ("en", "kn", "hi"):
        data = json.loads((locales_dir / f"{lang}.json").read_text(encoding="utf-8"))
        cc = data["checkCrop"]
        for req_key in ("notTomato", "unsupportedCrop", "uncertain", "unavailable", "cropLabel"):
            assert cc[req_key].strip()
        for crop_key in ("tomato", "paddy", "maize", "banana"):
            assert cc["crops"][crop_key].strip()
        key_sets[lang] = flatten_keys(data)

    assert key_sets["en"] == key_sets["kn"] == key_sets["hi"]
    assert len(key_sets["en"]) == 126
