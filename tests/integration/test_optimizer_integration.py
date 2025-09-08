"""Integration tests for optimization module"""

import pytest
import json
import yaml
from pathlib import Path
from datetime import datetime, timezone
from app.services.optimizer import optimize_next24
from app.schemas.optimizer import OptimizeRequest


class TestOptimizationIntegration:
    """Integration tests for optimization"""
    
    @pytest.fixture
    def setup_test_data(self, tmp_path):
        """Set up test data for integration tests"""
        # Create forecast data
        forecast_data = {
            "generated_at": "2025-01-15T00:00:00Z",
            "series": {
                "Power_Load_A": [
                    {"ts": f"2025-01-15T{i:02d}:00:00Z", "yhat": 2.0 + i * 0.1}
                    for i in range(24)
                ],
                "Power_Load_B": [
                    {"ts": f"2025-01-15T{i:02d}:00:00Z", "yhat": 1.5 + i * 0.05}
                    for i in range(24)
                ]
            }
        }
        
        forecast_path = Path("apps/model-forecast/outputs/next24h_forecast_combined.json")
        forecast_path.parent.mkdir(parents=True, exist_ok=True)
        with open(forecast_path, 'w') as f:
            json.dump(forecast_data, f)
        
        # Create tariff data
        tariff_path = Path("data/tariffs/gb_dayahead.csv")
        tariff_path.parent.mkdir(parents=True, exist_ok=True)
        
        import pandas as pd
        tariff_data = pd.DataFrame({
            'ts_utc': pd.date_range('2025-01-15', periods=24, freq='H'),
            'price_gbp_per_kwh': [0.20 + 0.05 * (i % 12) / 12 for i in range(24)]
        })
        tariff_data.to_csv(tariff_path, index=False)
        
        # Create device data
        device_data = {
            'site': {
                'max_import_kw': 10.0,
                'max_export_kw': 10.0,
                'pv_cap_kw': 10.0
            },
            'devices': [
                {
                    'id': 'EV_1',
                    'type': 'deferrable',
                    'energy_kwh': 14.0,
                    'power_kw': 7.0,
                    'earliest_start_local': '20:00',
                    'latest_finish_local': '07:00',
                    'must_finish_by_tomorrow': True,
                    'preemption': False
                },
                {
                    'id': 'Washer_1',
                    'type': 'deferrable',
                    'energy_kwh': 1.2,
                    'power_kw': 1.2,
                    'duration_hours': 1,
                    'earliest_start_local': '10:00',
                    'latest_finish_local': '22:00',
                    'preemption': False
                },
                {
                    'id': 'Battery_1',
                    'type': 'storage',
                    'capacity_kwh': 5.0,
                    'max_charge_kw': 3.0,
                    'max_discharge_kw': 3.0,
                    'roundtrip_efficiency': 0.9,
                    'soc0_kwh': 2.5,
                    'soc_min_kwh': 0.5,
                    'soc_max_kwh': 5.0
                }
            ]
        }
        
        device_path = Path("data/devices.yaml")
        device_path.parent.mkdir(parents=True, exist_ok=True)
        with open(device_path, 'w') as f:
            yaml.dump(device_data, f)
        
        yield
        
        # Cleanup
        if forecast_path.exists():
            forecast_path.unlink()
        if tariff_path.exists():
            tariff_path.unlink()
        if device_path.exists():
            device_path.unlink()
    
    def test_cost_optimization(self, setup_test_data):
        """Test cost optimization end-to-end"""
        result = optimize_next24(
            objective="cost",
            w_cost=1.0,
            w_co2=0.0,
            use_rules_fallback=True
        )
        
        # Check result structure
        assert 'summary' in result
        assert 'plan' in result
        assert 'artifacts' in result
        
        summary = result['summary']
        assert summary['objective'] == 'cost'
        assert summary['w_cost'] == 1.0
        assert summary['w_co2'] == 0.0
        assert 'method' in summary
        assert 'total_cost_gbp' in summary
        assert 'cost_saving_gbp' in summary
        
        # Check plan structure
        plan = result['plan']
        assert 'timestamps' in plan
        assert 'devices' in plan
        assert 'battery' in plan
        assert 'grid' in plan
        assert 'pv' in plan
        
        # Check device schedules
        assert 'EV_1' in plan['devices']
        assert 'Washer_1' in plan['devices']
        assert len(plan['devices']['EV_1']) == 24
        assert len(plan['devices']['Washer_1']) == 24
        
        # Check battery schedule
        assert 'charge' in plan['battery']
        assert 'discharge' in plan['battery']
        assert 'soc' in plan['battery']
        assert len(plan['battery']['charge']) == 24
        
        # Check artifacts
        artifacts = result['artifacts']
        assert 'json' in artifacts
        assert 'png' in artifacts
        
        json_path = Path(artifacts['json'])
        png_path = Path(artifacts['png'])
        assert json_path.exists()
        assert png_path.exists()
    
    def test_carbon_optimization(self, setup_test_data):
        """Test carbon optimization end-to-end"""
        result = optimize_next24(
            objective="carbon",
            w_cost=0.0,
            w_co2=1.0,
            use_rules_fallback=True
        )
        
        summary = result['summary']
        assert summary['objective'] == 'carbon'
        assert summary['w_cost'] == 0.0
        assert summary['w_co2'] == 1.0
        
        # Should have CO₂ savings
        assert 'total_co2_kg' in summary
        assert 'co2_saving_kg' in summary
    
    def test_weighted_optimization(self, setup_test_data):
        """Test weighted optimization end-to-end"""
        result = optimize_next24(
            objective="weighted",
            w_cost=1.0,
            w_co2=0.1,
            use_rules_fallback=True
        )
        
        summary = result['summary']
        assert summary['objective'] == 'weighted'
        assert summary['w_cost'] == 1.0
        assert summary['w_co2'] == 0.1
    
    def test_device_constraints(self, setup_test_data):
        """Test that device constraints are respected"""
        result = optimize_next24(
            objective="cost",
            w_cost=1.0,
            w_co2=0.0,
            use_rules_fallback=True
        )
        
        plan = result['plan']
        
        # EV should be scheduled within its window (20:00-07:00 local)
        ev_schedule = plan['devices']['EV_1']
        # Note: This is a simplified test - in reality we'd need to check
        # the actual timezone conversion
        
        # Washer should run for exactly 1 hour
        washer_schedule = plan['devices']['Washer_1']
        assert sum(washer_schedule) == 1
        
        # Battery SOC should stay within bounds
        battery_soc = plan['battery']['soc']
        assert all(0.5 <= soc <= 5.0 for soc in battery_soc)
    
    def test_site_constraints(self, setup_test_data):
        """Test that site constraints are respected"""
        result = optimize_next24(
            objective="cost",
            w_cost=1.0,
            w_co2=0.0,
            use_rules_fallback=True
        )
        
        plan = result['plan']
        
        # Grid import/export should not exceed site limits
        max_import = max(plan['grid']['import'])
        max_export = max(plan['grid']['export'])
        
        assert max_import <= 10.0  # max_import_kw
        assert max_export <= 10.0  # max_export_kw
    
    def test_optimization_improvement(self, setup_test_data):
        """Test that optimization provides improvement over baseline"""
        result = optimize_next24(
            objective="cost",
            w_cost=1.0,
            w_co2=0.0,
            use_rules_fallback=True
        )
        
        summary = result['summary']
        
        # Should have some cost savings (or at least not worse)
        assert summary['cost_saving_gbp'] >= 0.0
        
        # If CO₂ data is available, should have some CO₂ savings
        if summary.get('co2_saving_kg') is not None:
            assert summary['co2_saving_kg'] >= 0.0
    
    def test_artifact_generation(self, setup_test_data):
        """Test that artifacts are properly generated"""
        result = optimize_next24(
            objective="cost",
            w_cost=1.0,
            w_co2=0.0,
            use_rules_fallback=True
        )
        
        artifacts = result['artifacts']
        
        # Check JSON artifact
        json_path = Path(artifacts['json'])
        assert json_path.exists()
        
        with open(json_path, 'r') as f:
            json_data = json.load(f)
        
        assert 'generated_at' in json_data
        assert 'summary' in json_data
        assert 'plan' in json_data
        assert len(json_data['plan']) == 24
        
        # Check PNG artifact
        png_path = Path(artifacts['png'])
        assert png_path.exists()
        assert png_path.stat().st_size > 0  # Non-empty file
    
    def test_missing_forecast_fallback(self, tmp_path):
        """Test behavior when forecast data is missing"""
        # Don't create forecast data - should fall back gracefully
        
        # Create minimal device data
        device_data = {
            'site': {'max_import_kw': 10.0, 'max_export_kw': 10.0},
            'devices': []
        }
        
        device_path = Path("data/devices.yaml")
        device_path.parent.mkdir(parents=True, exist_ok=True)
        with open(device_path, 'w') as f:
            yaml.dump(device_data, f)
        
        try:
            result = optimize_next24(
                objective="cost",
                w_cost=1.0,
                w_co2=0.0,
                use_rules_fallback=True
            )
            
            # Should still produce a result
            assert 'summary' in result
            assert 'plan' in result
            
        finally:
            if device_path.exists():
                device_path.unlink()
    
    def test_missing_tariff_fallback(self, tmp_path):
        """Test behavior when tariff data is missing"""
        # Create forecast data
        forecast_data = {
            "generated_at": "2025-01-15T00:00:00Z",
            "series": {
                "Power_Load_A": [
                    {"ts": f"2025-01-15T{i:02d}:00:00Z", "yhat": 2.0}
                    for i in range(24)
                ]
            }
        }
        
        forecast_path = Path("apps/model-forecast/outputs/next24h_forecast_combined.json")
        forecast_path.parent.mkdir(parents=True, exist_ok=True)
        with open(forecast_path, 'w') as f:
            json.dump(forecast_data, f)
        
        # Create minimal device data
        device_data = {
            'site': {'max_import_kw': 10.0, 'max_export_kw': 10.0},
            'devices': []
        }
        
        device_path = Path("data/devices.yaml")
        device_path.parent.mkdir(parents=True, exist_ok=True)
        with open(device_path, 'w') as f:
            yaml.dump(device_data, f)
        
        try:
            result = optimize_next24(
                objective="cost",
                w_cost=1.0,
                w_co2=0.0,
                use_rules_fallback=True
            )
            
            # Should use flat rate fallback
            assert 'summary' in result
            assert 'plan' in result
            
        finally:
            if forecast_path.exists():
                forecast_path.unlink()
            if device_path.exists():
                device_path.unlink()



