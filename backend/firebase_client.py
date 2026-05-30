"""
Firebase client: Firestore (historical) + Realtime Database (live dashboard).
Call initialize() once at startup before any other function.
"""

import logging
import os
from datetime import datetime, timezone

import firebase_admin
from firebase_admin import credentials, db, firestore

logger = logging.getLogger(__name__)

_app: firebase_admin.App | None = None


def initialize() -> None:
    global _app
    if _app is not None:
        return

    sa_path = os.getenv("FIREBASE_SERVICE_ACCOUNT", "serviceAccountKey.json")
    db_url = os.getenv("FIREBASE_DB_URL", "")

    if not db_url:
        raise RuntimeError(
            "FIREBASE_DB_URL env var is required. "
            "Format: https://<project-id>-default-rtdb.firebaseio.com"
        )

    if os.path.exists(sa_path):
        cred = credentials.Certificate(sa_path)
        logger.info("Firebase: using service account %s", sa_path)
    else:
        cred = credentials.ApplicationDefault()
        logger.info("Firebase: using application default credentials")

    _app = firebase_admin.initialize_app(cred, {"databaseURL": db_url})
    logger.info("Firebase initialized (project: %s)", _app.project_id)


# ──────────────────────────────────────────────
# Write path
# ──────────────────────────────────────────────

def store_reading(payload: dict) -> None:
    """
    Write one sensor reading to:
      - Firestore  → sensor_readings/{auto-id}   (historical log)
      - Realtime DB → live_sensors/{location}/{sensor_type}  (live state)
    """
    fs = firestore.client()

    doc = {
        "location":    payload["location"],
        "sensor_type": payload["sensor_type"],
        "value":       payload["value"],
        "unit":        payload["unit"],
        "timestamp":   firestore.SERVER_TIMESTAMP,
    }
    if "category" in payload:
        doc["category"] = payload["category"]

    fs.collection("sensor_readings").add(doc)

    # Realtime DB: flat, always-overwritten latest value
    live_ref = db.reference(
        f"live_sensors/{payload['location']}/{payload['sensor_type']}"
    )
    live_data = {
        "value":     payload["value"],
        "unit":      payload["unit"],
        "timestamp": payload.get("timestamp", datetime.now(timezone.utc).isoformat()),
    }
    if "category" in payload:
        live_data["category"] = payload["category"]

    live_ref.set(live_data)


# ──────────────────────────────────────────────
# Read path (used by REST API)
# ──────────────────────────────────────────────

def get_recent_readings(
    location: str | None = None,
    sensor_type: str | None = None,
    limit: int = 100,
) -> list[dict]:
    fs = firestore.client()
    q = fs.collection("sensor_readings")

    if location:
        q = q.where("location", "==", location)
    if sensor_type:
        q = q.where("sensor_type", "==", sensor_type)

    q = q.order_by("timestamp", direction=firestore.Query.DESCENDING).limit(limit)

    results = []
    for doc in q.stream():
        data = doc.to_dict()
        ts = data.get("timestamp")
        if ts and hasattr(ts, "isoformat"):
            data["timestamp"] = ts.isoformat()
        results.append(data)

    return results


def get_analytics_summary() -> dict:
    fs = firestore.client()
    sensor_types = ["temperature", "humidity", "traffic", "air_quality"]
    units = {
        "temperature": "°C",
        "humidity": "%",
        "traffic": "vehicles/min",
        "air_quality": "AQI",
    }

    summary = {}
    for st in sensor_types:
        docs = list(
            fs.collection("sensor_readings")
            .where("sensor_type", "==", st)
            .limit(500)
            .stream()
        )
        values = [d.to_dict()["value"] for d in docs if "value" in d.to_dict()]
        if not values:
            continue
        summary[st] = {
            "avg":   round(sum(values) / len(values), 2),
            "min":   round(min(values), 2),
            "max":   round(max(values), 2),
            "count": len(values),
            "unit":  units[st],
        }

    return summary
