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


def test_predict_uses_mock_when_flag_set(client: TestClient, farmer_headers: dict[str, str], monkeypatch):
    monkeypatch.setenv("AGRO_NOVA_USE_MOCK_PREDICTOR", "1")
    resp = client.post(
        "/predict",
        headers=farmer_headers,
        files={"file": ("tomato_leaf.png", b"\x89PNG\r\n\x1a\nleaf", "image/png")},
        data={"field_name": "North Field"},
    )
    assert resp.status_code == 201
    assert resp.json()["is_demo"] is True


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
