"""Pydantic schemas for optimization API"""

from pydantic import BaseModel
from typing import List, Dict, Optional
from datetime import datetime


class HourPlan(BaseModel):
    """Single hour optimization plan"""
    ts: datetime
    grid_kwh: float
    pv_kwh: float
    charge_kwh: float
    discharge_kwh: float
    soc_kwh: Optional[float] = None
    devices: Dict[str, int]  # 0/1 per device


class OptimizeSummary(BaseModel):
    """Optimization summary statistics"""
    generated_at: datetime
    objective: str  # 'cost'|'carbon'|'weighted'
    method: str  # 'MILP'|'rules-based'
    w_cost: float
    w_co2: float
    total_cost_gbp: float
    baseline_cost_gbp: float
    cost_saving_gbp: float
    total_co2_kg: Optional[float] = None
    baseline_co2_kg: Optional[float] = None
    co2_saving_kg: Optional[float] = None
    self_consumption_ratio: Optional[float] = None


class OptimizeResponse(BaseModel):
    """Complete optimization response"""
    summary: OptimizeSummary
    plan: List[HourPlan]


class OptimizeRequest(BaseModel):
    """Optimization request parameters"""
    objective: str = "cost"  # 'cost'|'carbon'|'weighted'
    w_cost: float = 1.0
    w_co2: float = 0.0
    use_rules_fallback: bool = True



