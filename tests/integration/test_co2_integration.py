"""Integration tests for CO₂ module"""

import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy import text
from app.db.session import SessionLocal, engine
from app.services.solar_energy import solar_energy
from app.services.co2_calc import co2_calc
from app.services.carbon_intensity import carbon_intensity


class TestCO2Integration:
    """Integration tests for CO₂ module"""
    
    @pytest.fixture(autouse=True)
    def setup_db(self):
        """Setup test database"""
        # Create test tables if they don't exist
        with engine.connect() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS panel_power (
                    ts timestamptz NOT NULL,
                    panel_id text NOT NULL,
                    power_kw double precision NOT NULL,
                    PRIMARY KEY (ts, panel_id)
                );
            """))
            conn.commit()
    
    def test_energy_interval_calculation(self):
        """Test energy interval calculation from panel power data"""
        db = SessionLocal()
        try:
            # Insert test panel power data (two points 1h apart at 2kW & 4kW)
            now = datetime.now(timezone.utc)
            db.execute(text("""
                INSERT INTO panel_power (ts, panel_id, power_kw)
                VALUES 
                    (:ts1, 'TEST', 2.0),
                    (:ts2, 'TEST', 4.0)
                ON CONFLICT (ts, panel_id) DO UPDATE SET power_kw = EXCLUDED.power_kw
            """), {
                "ts1": now,
                "ts2": now + timedelta(hours=1)
            })
            db.commit()
            
            # Derive energy intervals
            intervals = solar_energy._compute_energy_intervals('TEST', [
                (now, 2.0),
                (now + timedelta(hours=1), 4.0)
            ])
            
            # Should have one interval with 3 kWh energy (trapezoidal rule)
            assert len(intervals) == 1
            assert intervals[0]['panel_id'] == 'TEST'
            assert intervals[0]['energy_kwh'] == 3.0  # (2 + 4) / 2 * 1 hour
            assert intervals[0]['ts_start'] == now
            assert intervals[0]['ts_end'] == now + timedelta(hours=1)
            
        finally:
            db.close()
    
    def test_co2_calculation_integration(self):
        """Test end-to-end CO₂ calculation"""
        db = SessionLocal()
        try:
            # Setup test data
            now = datetime.now(timezone.utc)
            
            # Insert carbon intensity data
            db.execute(text("""
                INSERT INTO carbon_intensity (ts, region, gco2_per_kwh, source)
                VALUES (:ts, 'GB', 300, 'TEST')
                ON CONFLICT (ts, region) DO UPDATE SET gco2_per_kwh = EXCLUDED.gco2_per_kwh
            """), {"ts": now})
            
            # Insert energy interval
            db.execute(text("""
                INSERT INTO solar_energy_intervals (ts_start, ts_end, panel_id, energy_kwh)
                VALUES (:ts_start, :ts_end, 'TEST', 3.0)
                ON CONFLICT (panel_id, ts_start) DO UPDATE SET energy_kwh = EXCLUDED.energy_kwh
            """), {
                "ts_start": now,
                "ts_end": now + timedelta(hours=1)
            })
            db.commit()
            
            # Compute CO₂ avoidance
            intervals = [{
                "ts_start": now,
                "ts_end": now + timedelta(hours=1),
                "panel_id": "TEST",
                "energy_kwh": 3.0
            }]
            
            computed_count = await co2_calc.compute_for_intervals(intervals)
            assert computed_count == 1
            
            # Verify CO₂ avoidance record
            result = db.execute(text("""
                SELECT avoided_gco2, energy_kwh, grid_intensity_g_per_kwh
                FROM co2_avoided
                WHERE panel_id = 'TEST'
            """)).fetchone()
            
            assert result is not None
            assert result.avoided_gco2 == 900  # 3 kWh * 300 g/kWh
            assert result.energy_kwh == 3.0
            assert result.grid_intensity_g_per_kwh == 300
            
        finally:
            db.close()
    
    def test_carbon_intensity_fallback(self):
        """Test carbon intensity fallback mechanism"""
        # Test with no data in database
        intensity = carbon_intensity.get_intensity(datetime.now(timezone.utc))
        
        # Should return fallback value
        assert intensity == carbon_intensity.fallback_intensity
        assert isinstance(intensity, int)
        assert intensity > 0



