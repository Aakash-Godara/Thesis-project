"""Background job for anomaly detection"""

from datetime import timedelta, timezone, datetime
from app.services import anomaly
from app.logging_conf import logger
from app.db.session import get_db


async def run_anomaly_detection(db, panels=("A", "B")):
    """Run anomaly detection for specified panels"""
    end = datetime.now(tz=timezone.utc)
    start = end - timedelta(hours=72)  # Analyze last 72 hours
    total = 0
    
    logger.info(f"Starting anomaly detection job for panels {panels}")
    
    for panel in panels:
        try:
            panel_id = f"Power_Load_{panel}"
            n = await anomaly.detect_and_persist(db, panel_id=panel_id, start=start, end=end)
            total += n
            logger.info(f"Processed {n} points for panel {panel_id}")
        except Exception as e:
            logger.error(f"Failed to process panel {panel}: {e}")
    
    logger.info({"event": "anomaly_detect_complete", "points_written": total})
    return total


async def anomaly_detection_job():
    """Scheduled job wrapper"""
    try:
        async with get_db() as db:
            await run_anomaly_detection(db)
    except Exception as e:
        logger.error(f"Anomaly detection job failed: {e}")



