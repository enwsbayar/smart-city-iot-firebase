from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class SensorReading(BaseModel):
    location: str
    sensor_type: str
    value: float
    unit: str
    timestamp: str
    category: Optional[str] = None


class ReadingsList(BaseModel):
    count: int
    readings: list[SensorReading]


class SensorStats(BaseModel):
    avg: float
    min: float
    max: float
    count: int
    unit: str


class AnalyticsSummary(BaseModel):
    temperature: Optional[SensorStats] = None
    humidity: Optional[SensorStats] = None
    traffic: Optional[SensorStats] = None
    air_quality: Optional[SensorStats] = None
