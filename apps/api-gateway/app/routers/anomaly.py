"""Anomaly detection API router"""

from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import FileResponse
from typing import List, Optional
from app.db.session import get_db
from app.schemas.anomaly import AnomalySummary
from app.services import anomaly
from app.plots.anomaly_plot import get_plot_path
from app.observability.metrics import anomaly_requests_total, anomaly_plot_requests_total
from sqlalchemy.orm import Session
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/anomalies", tags=["anomalies"])


@router.get("/recent", response_model=AnomalySummary)
async def get_recent_anomalies(
    panel: str = Query(..., description="Panel ID (A or B)"),
    hours: int = Query(72, description="Time window in hours"),
    limit: int = Query(300, description="Maximum number of points to return"),
    db: Session = Depends(get_db)
):
    """Get recent anomalies for a panel"""
    try:
        anomaly_requests_total.labels(panel=panel).inc()
        
        panel_id = f"Power_Load_{panel}"
        summary = anomaly.get_anomaly_summary(db, panel_id, hours, limit)
        
        return AnomalySummary(**summary)
        
    except Exception as e:
        logger.error(f"Failed to get recent anomalies: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve anomalies")


@router.get("/plot")
async def get_anomaly_plot(
    panel: str = Query(..., description="Panel ID (A or B)")
):
    """Get anomaly plot as PNG image"""
    try:
        anomaly_plot_requests_total.labels(panel=panel).inc()
        
        panel_id = f"Power_Load_{panel}"
        plot_path = get_plot_path(panel_id)
        
        if not plot_path:
            raise HTTPException(status_code=404, detail="Plot not found")
        
        return FileResponse(
            plot_path,
            media_type="image/png",
            filename=f"anomaly_recent_{panel}.png"
        )
        
    except Exception as e:
        logger.error(f"Failed to get anomaly plot: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate plot")



