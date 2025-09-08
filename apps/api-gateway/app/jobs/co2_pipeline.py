"""CO₂ pipeline background job"""

from datetime import timedelta
from app.services import carbon_intensity, solar_energy, co2_calc
from app.logging_conf import logger, log_event
from app.observability.metrics import track_pipeline_run


@track_pipeline_run
async def run_co2_pipeline():
    """Run the complete CO₂ computation pipeline"""
    try:
        log_event(logger, "co2_pipeline_started")
        
        # 1) Fetch/refresh latest carbon intensity window
        intensity_count = await carbon_intensity.backfill_recent_window(minutes=120)
        log_event(logger, "carbon_intensity_upserted", count=intensity_count)
        
        # 2) Derive new energy intervals from panel_power
        new_intervals = await solar_energy.derive_new_intervals()
        log_event(logger, "energy_intervals_derived", count=len(new_intervals))
        
        # 3) Compute avoided CO₂ for those intervals
        computed_count = await co2_calc.compute_for_intervals(new_intervals)
        log_event(logger, "co2_interval_computed", count=computed_count)
        
        log_event(logger, "co2_pipeline_complete", 
                 intervals=len(new_intervals), 
                 computed=computed_count,
                 intensity_records=intensity_count)
        
    except Exception as e:
        log_event(logger, "co2_pipeline_error", error=str(e))
        logger.error(f"CO₂ pipeline failed: {e}")
        raise
