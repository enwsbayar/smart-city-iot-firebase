"""
Smart City IoT — FastAPI backend
Starts an MQTT subscriber on startup and exposes REST endpoints
for querying historical sensor data from Firestore.
"""

import logging
import threading
from contextlib import asynccontextmanager
from typing import Annotated, Optional

import uvicorn
from dotenv import load_dotenv

load_dotenv()
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .firebase_client import get_analytics_summary, get_recent_readings, initialize
from .mqtt_subscriber import start_mqtt_subscriber

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

LOCATIONS    = ["downtown", "airport", "university", "hospital", "park"]
SENSOR_TYPES = ["temperature", "humidity", "traffic", "air_quality"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize()                                          # connect Firebase
    t = threading.Thread(target=start_mqtt_subscriber, daemon=True)
    t.start()
    logger.info("MQTT subscriber thread started")
    yield


app = FastAPI(
    title="Smart City IoT API",
    description="REST API for querying Smart City sensor data stored in Firestore.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


# ──────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────

@app.get("/", tags=["meta"])
def root():
    return {"service": "Smart City IoT API", "status": "running"}


@app.get("/health", tags=["meta"])
def health():
    return {"status": "healthy"}


@app.get("/sensors", tags=["sensors"])
def list_sensors():
    """Return available locations and sensor types."""
    return {
        "locations": LOCATIONS,
        "sensor_types": SENSOR_TYPES,
        "total_sensors": len(LOCATIONS) * len(SENSOR_TYPES),
    }


@app.get("/sensors/readings", tags=["sensors"])
def get_readings(
    location:    Annotated[Optional[str], Query(description="Filter by location")]    = None,
    sensor_type: Annotated[Optional[str], Query(description="Filter by sensor type")] = None,
    limit:       Annotated[int, Query(ge=1, le=1000, description="Max results")]       = 100,
):
    """Return recent sensor readings, optionally filtered."""
    if location and location not in LOCATIONS:
        raise HTTPException(400, f"Unknown location '{location}'. Valid: {LOCATIONS}")
    if sensor_type and sensor_type not in SENSOR_TYPES:
        raise HTTPException(400, f"Unknown sensor_type '{sensor_type}'. Valid: {SENSOR_TYPES}")

    readings = get_recent_readings(location, sensor_type, limit)
    return {"count": len(readings), "readings": readings}


@app.get("/sensors/{location}", tags=["sensors"])
def get_location(
    location:    str,
    sensor_type: Annotated[Optional[str], Query()] = None,
    limit:       Annotated[int, Query(ge=1, le=500)] = 50,
):
    """Return readings for a specific location."""
    if location not in LOCATIONS:
        raise HTTPException(404, f"Location '{location}' not found")

    readings = get_recent_readings(location, sensor_type, limit)
    return {"location": location, "count": len(readings), "readings": readings}


@app.get("/analytics/summary", tags=["analytics"])
def analytics_summary():
    """Return aggregated statistics (avg/min/max) per sensor type."""
    return {"summary": get_analytics_summary()}


if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
