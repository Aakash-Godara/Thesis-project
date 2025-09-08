"""Pydantic schemas for anomaly detection API"""

from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime


class AnomalyPoint(BaseModel):
    """Individual anomaly point"""
    ts: datetime
    value: float
    baseline: Optional[float] = None
    residual: Optional[float] = None
    score: float
    method: str
    reason: Optional[str] = None


class AnomalySummary(BaseModel):
    """Anomaly summary response"""
    generated_at: datetime
    window_hours: int
    panel: str
    total_recent: int
    today_count: int
    last7d_count: int
    points: List[AnomalyPoint]



