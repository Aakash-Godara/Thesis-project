"""Optimization service for EMS"""

import pandas as pd
import numpy as np
import yaml
import json
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple, Any
import pytz
from sqlalchemy import text
from app.config import settings
from app.logging_conf import logger

# Try to import PuLP for MILP optimization
try:
    import pulp
    PULP_AVAILABLE = True
except ImportError:
    PULP_AVAILABLE = False
    logger.warning("PuLP not available, will use rules-based optimization only")


class OptimizationInputs:
    """Container for optimization inputs"""
    def __init__(self):
        self.pv_kw: List[float] = []
        self.prices_gbp_per_kwh: List[float] = []
        self.carbon_intensity_g_per_kwh: List[float] = []
        self.devices: List[Dict] = []
        self.site_constraints: Dict = {}
        self.timestamps: List[datetime] = []
        self.hours: int = 24


def load_inputs(next24: bool = True) -> OptimizationInputs:
    """Load all optimization inputs"""
    inputs = OptimizationInputs()
    
    # Load forecast data
    forecast_path = Path("apps/model-forecast/outputs/next24h_forecast_combined.json")
    if forecast_path.exists():
        with open(forecast_path, 'r') as f:
            forecast_data = json.load(f)
        
        # Extract PV generation (sum of Power_Load_A and Power_Load_B)
        if 'series' in forecast_data:
            pv_a = [point['yhat'] for point in forecast_data['series'].get('Power_Load_A', [])]
            pv_b = [point['yhat'] for point in forecast_data['series'].get('Power_Load_B', [])]
            inputs.pv_kw = [a + b for a, b in zip(pv_a, pv_b)]
            
            # Extract timestamps
            if 'Power_Load_A' in forecast_data['series']:
                inputs.timestamps = [datetime.fromisoformat(point['ts'].replace('Z', '+00:00')) 
                                   for point in forecast_data['series']['Power_Load_A']]
        else:
            # Fallback: assume single series
            series_data = forecast_data.get('Power_Load_A', [])
            inputs.pv_kw = [point['yhat'] for point in series_data]
            inputs.timestamps = [datetime.fromisoformat(point['ts'].replace('Z', '+00:00')) 
                               for point in series_data]
    else:
        logger.warning("No forecast data found, using zero PV")
        inputs.pv_kw = [0.0] * 24
        inputs.timestamps = [datetime.now(timezone.utc) + timedelta(hours=i) for i in range(24)]
    
    inputs.hours = len(inputs.pv_kw)
    
    # Load tariff data
    tariff_path = Path("data/tariffs/gb_dayahead.csv")
    if tariff_path.exists():
        tariff_df = pd.read_csv(tariff_path)
        tariff_df['ts_utc'] = pd.to_datetime(tariff_df['ts_utc'])
        
        # Align tariff with forecast timestamps
        inputs.prices_gbp_per_kwh = []
        for ts in inputs.timestamps:
            # Find closest tariff entry
            closest_idx = (tariff_df['ts_utc'] - ts).abs().idxmin()
            inputs.prices_gbp_per_kwh.append(tariff_df.loc[closest_idx, 'price_gbp_per_kwh'])
    else:
        logger.warning("No tariff data found, using flat rate")
        inputs.prices_gbp_per_kwh = [0.25] * inputs.hours
    
    # Load carbon intensity (optional)
    try:
        from app.db.session import get_db_sync
        with get_db_sync() as db:
            # Get carbon intensity for the forecast period
            start_time = inputs.timestamps[0]
            end_time = inputs.timestamps[-1]
            
            query = text("""
                SELECT ts, gco2_per_kwh
                FROM carbon_intensity 
                WHERE ts >= :start AND ts <= :end
                ORDER BY ts
            """)
            
            result = db.execute(query, {'start': start_time, 'end': end_time})
            carbon_data = result.fetchall()
            
            if carbon_data:
                carbon_df = pd.DataFrame(carbon_data, columns=['ts', 'gco2_per_kwh'])
                carbon_df['ts'] = pd.to_datetime(carbon_df['ts'])
                
                # Align with forecast timestamps
                inputs.carbon_intensity_g_per_kwh = []
                for ts in inputs.timestamps:
                    closest_idx = (carbon_df['ts'] - ts).abs().idxmin()
                    inputs.carbon_intensity_g_per_kwh.append(carbon_df.loc[closest_idx, 'gco2_per_kwh'])
            else:
                inputs.carbon_intensity_g_per_kwh = [200.0] * inputs.hours  # Default fallback
    except Exception as e:
        logger.warning(f"Could not load carbon intensity: {e}")
        inputs.carbon_intensity_g_per_kwh = [200.0] * inputs.hours
    
    # Load device configuration
    devices_path = Path("data/devices.yaml")
    if devices_path.exists():
        with open(devices_path, 'r') as f:
            config = yaml.safe_load(f)
        
        inputs.devices = config.get('devices', [])
        inputs.site_constraints = config.get('site', {})
        
        # Convert local time windows to UTC hour indices
        london_tz = pytz.timezone('Europe/London')
        for device in inputs.devices:
            if 'earliest_start_local' in device:
                # Convert local time to UTC hour index
                local_time = datetime.strptime(device['earliest_start_local'], '%H:%M').time()
                local_dt = datetime.combine(inputs.timestamps[0].date(), local_time)
                local_dt = london_tz.localize(local_dt)
                utc_dt = local_dt.astimezone(timezone.utc)
                
                # Find closest hour index
                device['earliest_start_hour'] = min(
                    range(inputs.hours),
                    key=lambda i: abs((inputs.timestamps[i] - utc_dt).total_seconds())
                )
            
            if 'latest_finish_local' in device:
                local_time = datetime.strptime(device['latest_finish_local'], '%H:%M').time()
                local_dt = datetime.combine(inputs.timestamps[0].date(), local_time)
                local_dt = london_tz.localize(local_dt)
                utc_dt = local_dt.astimezone(timezone.utc)
                
                device['latest_finish_hour'] = min(
                    range(inputs.hours),
                    key=lambda i: abs((inputs.timestamps[i] - utc_dt).total_seconds())
                )
    else:
        logger.warning("No device configuration found")
        inputs.devices = []
        inputs.site_constraints = {'max_import_kw': 10.0, 'max_export_kw': 10.0}
    
    return inputs


def solve_milp(inputs: OptimizationInputs, weights: Dict[str, float]) -> Dict[str, Any]:
    """Solve optimization using MILP"""
    if not PULP_AVAILABLE:
        raise RuntimeError("PuLP not available for MILP optimization")
    
    # Create problem
    prob = pulp.LpProblem("EMS_Optimization", pulp.LpMinimize)
    
    # Decision variables
    device_vars = {}
    battery_charge = {}
    battery_discharge = {}
    battery_soc = {}
    grid_import = {}
    grid_export = {}
    
    # Device binary variables
    for device in inputs.devices:
        if device['type'] == 'deferrable':
            device_vars[device['id']] = {}
            for t in range(inputs.hours):
                device_vars[device['id']][t] = pulp.LpVariable(
                    f"device_{device['id']}_{t}", cat='Binary'
                )
    
    # Battery variables
    battery_devices = [d for d in inputs.devices if d['type'] == 'storage']
    if battery_devices:
        battery = battery_devices[0]  # Assume single battery
        
        for t in range(inputs.hours + 1):  # +1 for final SOC
            battery_soc[t] = pulp.LpVariable(f"soc_{t}", lowBound=battery['soc_min_kwh'], 
                                            upBound=battery['soc_max_kwh'])
        
        for t in range(inputs.hours):
            battery_charge[t] = pulp.LpVariable(f"charge_{t}", lowBound=0, 
                                              upBound=battery['max_charge_kw'])
            battery_discharge[t] = pulp.LpVariable(f"discharge_{t}", lowBound=0, 
                                                 upBound=battery['max_discharge_kw'])
    
    # Grid variables
    for t in range(inputs.hours):
        grid_import[t] = pulp.LpVariable(f"grid_import_{t}", lowBound=0)
        grid_export[t] = pulp.LpVariable(f"grid_export_{t}", lowBound=0)
    
    # Constraints
    for device in inputs.devices:
        if device['type'] == 'deferrable':
            device_id = device['id']
            
            # Time window constraints
            for t in range(inputs.hours):
                if t < device.get('earliest_start_hour', 0):
                    prob += device_vars[device_id][t] == 0
                if t > device.get('latest_finish_hour', inputs.hours - 1):
                    prob += device_vars[device_id][t] == 0
            
            # Energy/duration constraints
            if 'duration_hours' in device:
                # Fixed duration
                prob += pulp.lpSum(device_vars[device_id][t] for t in range(inputs.hours)) == device['duration_hours']
            else:
                # Energy constraint
                energy_hours = device['energy_kwh'] / device['power_kw']
                prob += pulp.lpSum(device_vars[device_id][t] for t in range(inputs.hours)) == energy_hours
            
            # Contiguity constraints (if preemption=False)
            if not device.get('preemption', True):
                # Add sequencing constraints for contiguous operation
                start_vars = {}
                for t in range(inputs.hours):
                    start_vars[t] = pulp.LpVariable(f"start_{device_id}_{t}", cat='Binary')
                
                # Only one start time
                prob += pulp.lpSum(start_vars[t] for t in range(inputs.hours)) == 1
                
                # Link start to device operation
                duration = device.get('duration_hours', device['energy_kwh'] / device['power_kw'])
                for t in range(inputs.hours):
                    for d in range(int(duration)):
                        if t + d < inputs.hours:
                            prob += device_vars[device_id][t + d] >= start_vars[t]
    
    # Battery constraints
    if battery_devices:
        battery = battery_devices[0]
        
        # Initial SOC
        prob += battery_soc[0] == battery['soc0_kwh']
        
        # SOC dynamics
        eta = battery['roundtrip_efficiency']
        for t in range(inputs.hours):
            prob += battery_soc[t + 1] == battery_soc[t] + battery_charge[t] * eta - battery_discharge[t] / eta
    
    # Site balance constraints
    for t in range(inputs.hours):
        # Total load
        total_load = pulp.lpSum(
            device_vars[device['id']][t] * device['power_kw']
            for device in inputs.devices if device['type'] == 'deferrable'
        )
        
        # Grid balance
        if battery_devices:
            prob += grid_import[t] - grid_export[t] == total_load - inputs.pv_kw[t] - battery_discharge[t] + battery_charge[t]
        else:
            prob += grid_import[t] - grid_export[t] == total_load - inputs.pv_kw[t]
        
        # Site limits
        prob += grid_import[t] <= inputs.site_constraints.get('max_import_kw', 10.0)
        prob += grid_export[t] <= inputs.site_constraints.get('max_export_kw', 10.0)
    
    # Objective
    cost_term = pulp.lpSum(
        inputs.prices_gbp_per_kwh[t] * grid_import[t] for t in range(inputs.hours)
    )
    
    co2_term = pulp.lpSum(
        inputs.carbon_intensity_g_per_kwh[t] * grid_import[t] for t in range(inputs.hours)
    ) / 1000.0  # Convert to kg
    
    prob += weights['w_cost'] * cost_term + weights['w_co2'] * co2_term
    
    # Solve
    prob.solve(pulp.PULP_CBC_CMD(msg=0))
    
    if prob.status != pulp.LpStatusOptimal:
        raise RuntimeError(f"MILP optimization failed with status: {pulp.LpStatus[prob.status]}")
    
    # Extract solution
    solution = {
        'timestamps': inputs.timestamps,
        'hours': inputs.hours,
        'devices': {},
        'battery': {},
        'grid': {},
        'pv': inputs.pv_kw
    }
    
    # Device schedules
    for device in inputs.devices:
        if device['type'] == 'deferrable':
            device_id = device['id']
            solution['devices'][device_id] = [
                int(device_vars[device_id][t].varValue) for t in range(inputs.hours)
            ]
    
    # Battery schedule
    if battery_devices:
        solution['battery'] = {
            'charge': [battery_charge[t].varValue for t in range(inputs.hours)],
            'discharge': [battery_discharge[t].varValue for t in range(inputs.hours)],
            'soc': [battery_soc[t].varValue for t in range(inputs.hours)]
        }
    
    # Grid schedule
    solution['grid'] = {
        'import': [grid_import[t].varValue for t in range(inputs.hours)],
        'export': [grid_export[t].varValue for t in range(inputs.hours)]
    }
    
    return solution


def solve_rules_based(inputs: OptimizationInputs, weights: Dict[str, float]) -> Dict[str, Any]:
    """Solve optimization using rules-based approach"""
    solution = {
        'timestamps': inputs.timestamps,
        'hours': inputs.hours,
        'devices': {},
        'battery': {},
        'grid': {},
        'pv': inputs.pv_kw
    }
    
    # Initialize device schedules
    for device in inputs.devices:
        if device['type'] == 'deferrable':
            solution['devices'][device['id']] = [0] * inputs.hours
    
    # Initialize battery schedule
    battery_devices = [d for d in inputs.devices if d['type'] == 'storage']
    if battery_devices:
        battery = battery_devices[0]
        solution['battery'] = {
            'charge': [0.0] * inputs.hours,
            'discharge': [0.0] * inputs.hours,
            'soc': [battery['soc0_kwh']] * inputs.hours
        }
    
    # Initialize grid schedule
    solution['grid'] = {
        'import': [0.0] * inputs.hours,
        'export': [0.0] * inputs.hours
    }
    
    # Sort hours by price (ascending for cost minimization)
    if weights['w_cost'] > weights['w_co2']:
        # Cost optimization
        hour_priority = sorted(range(inputs.hours), key=lambda t: inputs.prices_gbp_per_kwh[t])
    else:
        # Carbon optimization
        hour_priority = sorted(range(inputs.hours), key=lambda t: inputs.carbon_intensity_g_per_kwh[t])
    
    # Schedule deferrable devices
    for device in inputs.devices:
        if device['type'] == 'deferrable':
            device_id = device['id']
            
            # Calculate required hours
            if 'duration_hours' in device:
                required_hours = device['duration_hours']
            else:
                required_hours = int(device['energy_kwh'] / device['power_kw'])
            
            # Find available hours within window
            start_hour = device.get('earliest_start_hour', 0)
            end_hour = device.get('latest_finish_hour', inputs.hours - 1)
            
            available_hours = [t for t in hour_priority if start_hour <= t <= end_hour]
            
            # Schedule device
            if device.get('preemption', True):
                # Can be interrupted - schedule in cheapest hours
                for i, hour in enumerate(available_hours[:required_hours]):
                    solution['devices'][device_id][hour] = 1
            else:
                # Must be contiguous - find best contiguous window
                best_cost = float('inf')
                best_start = None
                
                for start in range(start_hour, end_hour - required_hours + 1):
                    if start + required_hours <= end_hour:
                        cost = sum(inputs.prices_gbp_per_kwh[t] for t in range(start, start + required_hours))
                        if cost < best_cost:
                            best_cost = cost
                            best_start = start
                
                if best_start is not None:
                    for t in range(best_start, best_start + required_hours):
                        solution['devices'][device_id][t] = 1
    
    # Battery optimization
    if battery_devices:
        battery = battery_devices[0]
        soc = battery['soc0_kwh']
        
        # Charge in cheapest hours, discharge in most expensive
        charge_hours = sorted(range(inputs.hours), key=lambda t: inputs.prices_gbp_per_kwh[t])
        discharge_hours = sorted(range(inputs.hours), key=lambda t: inputs.prices_gbp_per_kwh[t], reverse=True)
        
        for hour in charge_hours:
            if soc < battery['soc_max_kwh']:
                charge_power = min(battery['max_charge_kw'], battery['soc_max_kwh'] - soc)
                solution['battery']['charge'][hour] = charge_power
                soc += charge_power * battery['roundtrip_efficiency']
        
        for hour in discharge_hours:
            if soc > battery['soc_min_kwh']:
                discharge_power = min(battery['max_discharge_kw'], soc - battery['soc_min_kwh'])
                solution['battery']['discharge'][hour] = discharge_power
                soc -= discharge_power / battery['roundtrip_efficiency']
        
        # Update SOC trajectory
        soc = battery['soc0_kwh']
        for t in range(inputs.hours):
            soc += solution['battery']['charge'][t] * battery['roundtrip_efficiency']
            soc -= solution['battery']['discharge'][t] / battery['roundtrip_efficiency']
            solution['battery']['soc'][t] = soc
    
    # Calculate grid flows
    for t in range(inputs.hours):
        total_load = sum(
            solution['devices'][device['id']][t] * device['power_kw']
            for device in inputs.devices if device['type'] == 'deferrable'
        )
        
        battery_net = 0
        if battery_devices:
            battery_net = solution['battery']['discharge'][t] - solution['battery']['charge'][t]
        
        net_grid = total_load - inputs.pv_kw[t] - battery_net
        
        if net_grid > 0:
            solution['grid']['import'][t] = net_grid
        else:
            solution['grid']['export'][t] = -net_grid
    
    return solution


def compute_summaries(plan: Dict[str, Any], inputs: OptimizationInputs) -> Dict[str, Any]:
    """Compute optimization summaries"""
    # Calculate total cost
    total_cost = sum(
        inputs.prices_gbp_per_kwh[t] * plan['grid']['import'][t]
        for t in range(inputs.hours)
    )
    
    # Calculate baseline cost (all devices run ASAP)
    baseline_cost = 0
    baseline_grid = [0.0] * inputs.hours
    
    for device in inputs.devices:
        if device['type'] == 'deferrable':
            device_id = device['id']
            start_hour = device.get('earliest_start_hour', 0)
            
            if 'duration_hours' in device:
                duration = device['duration_hours']
            else:
                duration = int(device['energy_kwh'] / device['power_kw'])
            
            for t in range(start_hour, min(start_hour + duration, inputs.hours)):
                baseline_grid[t] += device['power_kw']
    
    # Calculate baseline cost
    for t in range(inputs.hours):
        net_baseline = baseline_grid[t] - inputs.pv_kw[t]
        if net_baseline > 0:
            baseline_cost += inputs.prices_gbp_per_kwh[t] * net_baseline
    
    # Calculate CO₂ emissions
    total_co2 = sum(
        inputs.carbon_intensity_g_per_kwh[t] * plan['grid']['import'][t]
        for t in range(inputs.hours)
    ) / 1000.0  # Convert to kg
    
    baseline_co2 = sum(
        inputs.carbon_intensity_g_per_kwh[t] * max(baseline_grid[t] - inputs.pv_kw[t], 0)
        for t in range(inputs.hours)
    ) / 1000.0
    
    # Calculate self-consumption ratio
    total_load = sum(
        sum(plan['devices'][device['id']][t] * device['power_kw'] for t in range(inputs.hours))
        for device in inputs.devices if device['type'] == 'deferrable'
    )
    
    total_pv = sum(inputs.pv_kw)
    self_consumption_ratio = min(total_pv, total_load) / total_load if total_load > 0 else 0
    
    return {
        'total_cost_gbp': total_cost,
        'baseline_cost_gbp': baseline_cost,
        'cost_saving_gbp': baseline_cost - total_cost,
        'total_co2_kg': total_co2,
        'baseline_co2_kg': baseline_co2,
        'co2_saving_kg': baseline_co2 - total_co2,
        'self_consumption_ratio': self_consumption_ratio
    }


def export_artifacts(plan: Dict[str, Any], summary: Dict[str, Any], inputs: OptimizationInputs) -> Tuple[str, str]:
    """Export optimization artifacts"""
    # Create output directories
    outputs_dir = Path("apps/api-gateway/app/outputs")
    plots_dir = Path("apps/api-gateway/app/plots")
    outputs_dir.mkdir(parents=True, exist_ok=True)
    plots_dir.mkdir(parents=True, exist_ok=True)
    
    # Export JSON
    json_data = {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'summary': summary,
        'plan': []
    }
    
    for t in range(inputs.hours):
        hour_plan = {
            'ts': inputs.timestamps[t].isoformat(),
            'grid_kwh': plan['grid']['import'][t],
            'pv_kwh': inputs.pv_kw[t],
            'charge_kwh': plan['battery'].get('charge', [0] * inputs.hours)[t],
            'discharge_kwh': plan['battery'].get('discharge', [0] * inputs.hours)[t],
            'soc_kwh': plan['battery'].get('soc', [None] * inputs.hours)[t],
            'devices': {device_id: plan['devices'][device_id][t] for device_id in plan['devices']}
        }
        json_data['plan'].append(hour_plan)
    
    json_path = outputs_dir / "opt_plan_next24.json"
    with open(json_path, 'w') as f:
        json.dump(json_data, f, indent=2)
    
    # Export PNG plot
    png_path = plots_dir / "opt_plan_next24.png"
    _generate_optimization_plot(plan, inputs, png_path)
    
    return str(json_path), str(png_path)


def _generate_optimization_plot(plan: Dict[str, Any], inputs: OptimizationInputs, output_path: Path):
    """Generate optimization plot using matplotlib"""
    import matplotlib.pyplot as plt
    
    # Convert timestamps to London time for display
    london_tz = pytz.timezone('Europe/London')
    display_times = [ts.astimezone(london_tz) for ts in inputs.timestamps]
    
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    
    # Top plot: Power flows
    ax1.stackplot(display_times, 
                  inputs.pv_kw,
                  [plan['devices'][device_id][t] * device['power_kw'] 
                   for device in inputs.devices if device['type'] == 'deferrable'
                   for t in range(inputs.hours)],
                  labels=['PV Generation', 'Device Load'],
                  alpha=0.7)
    
    # Add battery charge/discharge
    if plan['battery']:
        ax1.plot(display_times, plan['battery']['charge'], 'g-', label='Battery Charge', linewidth=2)
        ax1.plot(display_times, plan['battery']['discharge'], 'r-', label='Battery Discharge', linewidth=2)
    
    ax1.set_ylabel('Power (kW)')
    ax1.set_title('Optimized Schedule — Next 24h')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # Bottom plot: Grid import/export
    ax2.plot(display_times, plan['grid']['import'], 'b-', label='Grid Import', linewidth=2)
    ax2.plot(display_times, plan['grid']['export'], 'g-', label='Grid Export', linewidth=2)
    ax2.set_ylabel('Power (kW)')
    ax2.set_xlabel('Time (Europe/London)')
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()


async def optimize_next24(objective: str = "cost", w_cost: float = 1.0, w_co2: float = 0.0, 
                         use_rules_fallback: bool = True) -> Dict[str, Any]:
    """Main optimization function"""
    logger.info(f"Starting optimization with objective: {objective}")
    
    # Load inputs
    inputs = load_inputs(next24=True)
    
    # Set weights based on objective
    if objective == "cost":
        weights = {'w_cost': 1.0, 'w_co2': 0.0}
    elif objective == "carbon":
        weights = {'w_cost': 0.0, 'w_co2': 1.0}
    else:  # weighted
        weights = {'w_cost': w_cost, 'w_co2': w_co2}
    
    # Try MILP first
    try:
        if PULP_AVAILABLE:
            plan = solve_milp(inputs, weights)
            method = "MILP"
        else:
            raise RuntimeError("PuLP not available")
    except Exception as e:
        logger.warning(f"MILP optimization failed: {e}")
        if use_rules_fallback:
            plan = solve_rules_based(inputs, weights)
            method = "rules-based"
        else:
            raise
    
    # Compute summaries
    summary = compute_summaries(plan, inputs)
    summary['method'] = method
    summary['objective'] = objective
    summary['w_cost'] = weights['w_cost']
    summary['w_co2'] = weights['w_co2']
    
    # Export artifacts
    json_path, png_path = export_artifacts(plan, summary, inputs)
    
    logger.info(f"Optimization complete: {method}, cost saving: £{summary['cost_saving_gbp']:.2f}")
    
    return {
        'summary': summary,
        'plan': plan,
        'artifacts': {'json': json_path, 'png': png_path}
    }
