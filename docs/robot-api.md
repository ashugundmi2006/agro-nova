# AGRO NOVA Robot Device API

This document describes the HTTP API used by the crop inspection robot (and `backend/simulator.py` until hardware is ready) to receive commands from the farmer and upload sensor readings and leaf photos.

## Authentication

All robot/device endpoints require the `X-API-Key` HTTP header matching `DEVICE_API_KEY` in `backend/.env`:

```http
X-API-Key: dev-robot-key-123
```

Missing or invalid keys return `401 Unauthorized`.

---

## 1. Poll for Next Command

`GET /robot/commands/next` *(requires `X-API-Key`)*

Returns the oldest `pending` command queued by the farmer, or `null` if no command is waiting.

**Response (`200 OK`, command waiting):**

```json
{
  "id": 4,
  "field_id": 2,
  "field_name": "East Field",
  "command": "start",
  "status": "pending",
  "is_demo": true,
  "created_at": "2026-12-23T10:45:00+00:00",
  "acknowledged_at": null
}
```

**Response (`200 OK`, idle):**

```json
null
```

---

## 2. Acknowledge Command

`POST /robot/commands/{command_id}/ack` *(requires `X-API-Key`)*

Called by the robot after receiving a command so the farmer UI knows the robot acted on it.

**Request Body:**

```json
{
  "status": "acknowledged"
}
```

Allowed `status` values: `"acknowledged"` or `"completed"`.

**Response (`200 OK`):** Returns the updated command object with `acknowledged_at` populated.

---

## 3. Send Sensor Reading

`POST /sensor-data` *(requires `X-API-Key`)*

**Request Body:**

```json
{
  "field_name": "East Field",
  "temperature_c": 28.4,
  "humidity_pct": 63.0,
  "soil_moisture_pct": 51.2,
  "robot_status": "inspecting",
  "battery_pct": 84,
  "is_demo": true
}
```

- `robot_status`: `"idle"`, `"inspecting"`, `"charging"`, `"stopped"`, or `"error"`
- `temperature_c`: `-20.0` to `70.0`
- `humidity_pct` & `soil_moisture_pct`: `0.0` to `100.0`
- `battery_pct`: `0` to `100`

---

## 4. Upload Crop Photo

`POST /images` *(requires `X-API-Key`)*

`multipart/form-data` with:
- `file`: JPEG, PNG, or WebP image (`<= 5 MB`)
- `field_id` *(optional)*: integer field ID
- `is_demo` *(optional)*: boolean (`true` for simulated data)

---

## 5. Farmer-Facing Endpoints (No Device Key)

- `GET /fields` — List available fields (`id`, `name`, `crop_type`).
- `GET /robot/status` — Current robot status, battery, active field, and latest command.
- `POST /robot/commands` — Queue a `"start"` or `"stop"` command for a field (`{"command": "start", "field_id": 1}`).
