"""Background job for optimization scheduling"""

from datetime import datetime, timezone
from app.services.optimizer import optimize_next24
from app.logging_conf import logger
from app.observability.metrics import (
    optimization_requests_total, 
    optimization_duration_seconds,
    optimization_cost_savings_gbp,
    optimization_co2_savings_kg
)
import time


async def run_optimization_job():
    """Run optimization job with default parameters"""
    start_time = time.time()
    
    try:
        logger.info("Starting optimization job")
        
        # Run optimization with default cost objective
        result = await optimize_next24(
            objective="cost",
            w_cost=1.0,
            w_co2=0.0,
            use_rules_fallback=True
        )
        
        # Record metrics
        duration = time.time() - start_time
        summary = result['summary']
        
        optimization_requests_total.labels(objective="cost").inc()
        optimization_duration_seconds.labels(objective="cost").observe(duration)
        optimization_cost_savings_gbp.labels(objective="cost").observe(summary['cost_saving_gbp'])
        
        if summary.get('co2_saving_kg') is not None:
            optimization_co2_savings_kg.labels(objective="cost").observe(summary['co2_saving_kg'])
        
        logger.info({
            "event": "optimization_job_complete",
            "method": summary['method'],
            "cost_saving_gbp": summary['cost_saving_gbp'],
            "co2_saving_kg": summary.get('co2_saving_kg'),
            "duration_seconds": duration
        })
        
    except Exception as e:
        logger.error({
            "event": "optimization_job_failed",
            "error": str(e),
            "duration_seconds": time.time() - start_time
        })
        raise


async def optimization_scheduler_job():
    """Scheduled job wrapper for optimization"""
    try:
        await run_optimization_job()
    except Exception as e:
        logger.error(f"Optimization scheduler job failed: {e}")



