"""Carbon API router"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.carbon import CarbonSummary
from app.services.co2_calc import co2_calc
from app.logging_conf import logger
from app.observability.metrics import track_api_request

router = APIRouter(prefix="/api/v1/carbon", tags=["carbon"])


@router.get("/summary", response_model=CarbonSummary)
@track_api_request("summary")
async def get_summary(db: Session = Depends(get_db)):
    """Get CO₂ avoidance summary statistics"""
    try:
        stats = await co2_calc.get_summary_stats()
        return CarbonSummary(**stats)
    except Exception as e:
        logger.error(f"Failed to get carbon summary: {e}")
        # Return zero values if there's an error
        from datetime import datetime, timezone
        return CarbonSummary(
            last_updated=datetime.now(timezone.utc),
            today_kg=0.0,
            last7d_kg=0.0,
            mtd_kg=0.0,
            ytd_tonnes=0.0,
            lifetime_tonnes=0.0
        )
