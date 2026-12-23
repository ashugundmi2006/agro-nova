"""Robot sensor & command simulator for AGRO NOVA.

Polls GET /robot/commands/next for start/stop commands, acknowledges them,
and sends simulated sensor readings to POST /sensor-data using DEVICE_API_KEY.
"""

import argparse
import os
import random
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DEFAULT_API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
DEFAULT_API_KEY = os.getenv("DEVICE_API_KEY", "dev-robot-key-123")


def generate_reading(field_name: str = "North Field", robot_status: str = "idle") -> dict:
    """Create a realistic simulated reading clearly marked as demo."""
    return {
        "field_name": field_name,
        "temperature_c": round(random.uniform(24.0, 34.5), 1),
        "humidity_pct": round(random.uniform(48.0, 78.0), 1),
        "soil_moisture_pct": round(random.uniform(35.0, 68.0), 1),
        "robot_status": robot_status,
        "battery_pct": random.randint(65, 98),
        "is_demo": True,
    }


def poll_and_apply_command(
    api_url: str,
    api_key: str,
    current_field: str,
    current_status: str,
) -> tuple[str, str]:
    """Poll next pending command, acknowledge it, and return updated (field, status)."""
    base = api_url.rstrip("/")
    headers = {"X-API-Key": api_key}
    resp = httpx.get(f"{base}/robot/commands/next", headers=headers, timeout=10.0)
    resp.raise_for_status()
    cmd = resp.json()
    if not cmd:
        return current_field, current_status

    next_field = cmd["field_name"]
    next_status = "inspecting" if cmd["command"] == "start" else "stopped"

    ack_resp = httpx.post(
        f"{base}/robot/commands/{cmd['id']}/ack",
        json={"status": "acknowledged"},
        headers=headers,
        timeout=10.0,
    )
    ack_resp.raise_for_status()
    print(
        f"[Demo Simulator] Received command #{cmd['id']}: "
        f"{cmd['command'].upper()} on {next_field} -> robot_status={next_status}"
    )
    return next_field, next_status


def send_reading(
    api_url: str,
    api_key: str,
    field_name: str,
    robot_status: str = "idle",
) -> dict:
    payload = generate_reading(field_name=field_name, robot_status=robot_status)
    response = httpx.post(
        f"{api_url.rstrip('/')}/sensor-data",
        json=payload,
        headers={"X-API-Key": api_key},
        timeout=10.0,
    )
    response.raise_for_status()
    return response.json()


def main() -> None:
    parser = argparse.ArgumentParser(description="AGRO NOVA robot sensor & command simulator")
    parser.add_argument("--api-url", default=DEFAULT_API_URL, help="Backend base URL")
    parser.add_argument("--api-key", default=DEFAULT_API_KEY, help="Device API key")
    parser.add_argument("--field", default="North Field", help="Initial field name")
    parser.add_argument("--interval", type=float, default=3.0, help="Seconds between cycles")
    parser.add_argument("--once", action="store_true", help="Run one poll + reading cycle and exit")
    args = parser.parse_args()

    active_field = args.field
    active_status = "idle"

    while True:
        try:
            active_field, active_status = poll_and_apply_command(
                args.api_url, args.api_key, active_field, active_status
            )
            saved = send_reading(args.api_url, args.api_key, active_field, active_status)
            print(
                f"[Demo Simulator] Sent reading #{saved['id']} ({saved['field_name']}): "
                f"{saved['temperature_c']}C, {saved['humidity_pct']}% humidity, "
                f"{saved['soil_moisture_pct']}% soil, robot={saved['robot_status']}"
            )
        except Exception as exc:
            print(f"[Demo Simulator] Cycle error: {exc}")

        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
