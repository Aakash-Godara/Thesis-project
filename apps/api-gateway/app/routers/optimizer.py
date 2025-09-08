"""Optimization API router"""

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse
from typing import Dict, Any
import json
from pathlib import Path
from app.schemas.optimizer import OptimizeRequest, OptimizeResponse, OptimizeSummary, HourPlan
from app.services.optimizer import optimize_next24
from app.logging_conf import logger
from app.observability.metrics import optimization_requests_total, optimization_duration_seconds
import time

router = APIRouter(prefix="/api/v1/optimize", tags=["optimization"])


@router.post("/next24", response_model=OptimizeResponse)
async def optimize_next24_hours(request: OptimizeRequest):
    """Optimize next 24 hours schedule"""
    start_time = time.time()
    
    try:
        optimization_requests_total.labels(objective=request.objective).inc()
        
        # Run optimization
        result = await optimize_next24(
            objective=request.objective,
            w_cost=request.w_cost,
            w_co2=request.w_co2,
            use_rules_fallback=request.use_rules_fallback
        )
        
        # Convert to response format
        summary = OptimizeSummary(**result['summary'])
        
        plan = []
        for hour_data in result['plan']['timestamps']:
            t_idx = result['plan']['timestamps'].index(hour_data)
            hour_plan = HourPlan(
                ts=hour_data,
                grid_kwh=result['plan']['grid']['import'][t_idx],
                pv_kwh=result['plan']['pv'][t_idx],
                charge_kwh=result['plan']['battery'].get('charge', [0] * 24)[t_idx],
                discharge_kwh=result['plan']['battery'].get('discharge', [0] * 24)[t_idx],
                soc_kwh=result['plan']['battery'].get('soc', [None] * 24)[t_idx],
                devices={device_id: result['plan']['devices'][device_id][t_idx] 
                        for device_id in result['plan']['devices']}
            )
            plan.append(hour_plan)
        
        response = OptimizeResponse(summary=summary, plan=plan)
        
        # Record metrics
        duration = time.time() - start_time
        optimization_duration_seconds.labels(objective=request.objective).observe(duration)
        
        logger.info(f"Optimization completed: {request.objective}, cost saving: £{summary.cost_saving_gbp:.2f}")
        
        return response
        
    except Exception as e:
        logger.error(f"Optimization failed: {e}")
        raise HTTPException(status_code=500, detail=f"Optimization failed: {str(e)}")


@router.get("/plan", response_model=OptimizeResponse)
async def get_latest_plan():
    """Get the latest optimization plan from artifacts"""
    try:
        # Read the latest optimization artifact
        artifact_path = Path("apps/api-gateway/app/outputs/opt_plan_next24.json")
        
        if not artifact_path.exists():
            raise HTTPException(status_code=404, detail="No optimization plan found")
        
        with open(artifact_path, 'r') as f:
            data = json.load(f)
        
        # Convert to response format
        summary = OptimizeSummary(**data['summary'])
        
        plan = []
        for hour_data in data['plan']:
            hour_plan = HourPlan(**hour_data)
            plan.append(hour_plan)
        
        return OptimizeResponse(summary=summary, plan=plan)
        
    except Exception as e:
        logger.error(f"Failed to read optimization plan: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to read plan: {str(e)}")


@router.get("/plot")
async def get_optimization_plot():
    """Get optimization plot as PNG image"""
    try:
        plot_path = Path("apps/api-gateway/app/plots/opt_plan_next24.png")
        
        if not plot_path.exists():
            raise HTTPException(status_code=404, detail="Optimization plot not found")
        
        return FileResponse(
            plot_path,
            media_type="image/png",
            filename="opt_plan_next24.png"
        )
        
    except Exception as e:
        logger.error(f"Failed to serve optimization plot: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate plot")



