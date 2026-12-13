"""Robot sensor simulator for AGRO NOVA.

Sends simulated sensor readings to POST /sensor-data using DEVICE_API_KEY.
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


def generate_reading(field_name: str = "North Field") -> dict:
    """Create a realistic simulated reading clearly marked as demo."""
    return {
        "field_name": field_name,
        "temperature_c": round(random.uniform(24.0, 34.5), 1),
        "humidity_pct": round(random.uniform(48.0, 78.0), 1),
        "soil_moisture_pct": round(random.uniform(35.0, 68.0), 1),
        "robot_status": random.choice(["idle", "inspecting"]),
        "battery_pct": random.randint(65, 98),
        "is_demo": True,
    }


def send_reading(api_url: str, api_key: str, field_name: str) -> dict:
    payload = generate_reading(field_name=field_name)
    response = httpx.post(
        f"{api_url.rstrip('/')}/sensor-data",
        json=payload,
        headers={"X-API-Key": api_key},
        timeout=10.0,
    )
    response.raise_for_status()
    return response.json()


def main() -> None:
    parser = argparse.ArgumentParser(description="AGRO NOVA robot sensor simulator")
    parser.add_argument("--api-url", default=DEFAULT_API_URL, help="Backend base URL")
    parser.add_argument("--api-key", default=DEFAULT_API_KEY, help="Device API key")
    parser.add_argument("--field", default="North Field", help="Field name")
    parser.add_argument("--interval", type=float, default=5.0, help="Seconds between readings")
    parser.add_argument("--once", action="store_true", help="Send one reading and exit")
    args = parser.parse_args()

    while True:
        try:
            saved = send_reading(args.api_url, args.api_key, args.field)
            print(
                f"[Demo Simulator] Sent reading #{saved['id']}: "
                f"{saved['temperature_c']}C, {saved['humidity_pct']}% humidity, "
                f"{saved['soil_moisture_pct']}% soil, status={saved['crop_status']}"
            )
        except Exception as exc:
            print(f"[Demo Simulator] Failed to send reading: {exc}")

        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
