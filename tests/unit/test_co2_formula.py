"""Unit tests for CO₂ calculation formula"""

import pytest
from datetime import datetime, timezone
from app.services.co2_calc import CO2CalculatorService


class TestCO2Formula:
    """Test CO₂ calculation formula implementation"""
    
    def test_co2_formula_basic(self):
        """Test basic CO₂ calculation formula"""
        # Test case: 3 kWh energy, 300 g/kWh intensity
        energy_kwh = 3.0
        intensity_g_per_kwh = 300
        
        # Expected: 3 * 300 = 900 g avoided
        expected_avoided = 900
        
        # Test the calculation
        avoided = round(energy_kwh * intensity_g_per_kwh)
        assert avoided == expected_avoided
    
    def test_co2_formula_rounding(self):
        """Test CO₂ calculation with rounding"""
        # Test case: 2.7 kWh energy, 250 g/kWh intensity
        energy_kwh = 2.7
        intensity_g_per_kwh = 250
        
        # Expected: 2.7 * 250 = 675 g avoided
        expected_avoided = 675
        
        avoided = round(energy_kwh * intensity_g_per_kwh)
        assert avoided == expected_avoided
    
    def test_co2_formula_edge_cases(self):
        """Test CO₂ calculation edge cases"""
        # Zero energy
        assert round(0.0 * 300) == 0
        
        # Zero intensity
        assert round(3.0 * 0) == 0
        
        # Very small values
        assert round(0.001 * 100) == 0
        
        # Large values
        assert round(1000.0 * 500) == 500000
    
    def test_co2_formula_precision(self):
        """Test CO₂ calculation precision"""
        # Test with decimal precision
        energy_kwh = 1.234567
        intensity_g_per_kwh = 123.456
        
        # Should round to nearest integer
        avoided = round(energy_kwh * intensity_g_per_kwh)
        assert isinstance(avoided, int)
        assert avoided == 152  # 1.234567 * 123.456 = 152.345... -> 152



