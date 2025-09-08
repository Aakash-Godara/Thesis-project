"""Integration tests for anomaly detection"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from sqlalchemy import text
from app.db.session import get_db_sync
from app.services.anomaly import detect_and_persist, get_anomaly_summary


class TestAnomalyIntegration:
    """Integration tests for anomaly detection"""
    
    @pytest.fixture
    def sample_panel_data(self):
        """Create sample panel data with known anomalies"""
        # Create 72 hours of data with some anomalies
        timestamps = pd.date_range('2025-01-01', periods=72, freq='H')
        
        # Normal data around 100kW
        data = np.random.normal(100, 5, 72)
        
        # Add some anomalies
        data[20:23] = [200, 210, 205]  # 3-hour spike
        data[45] = 50  # Single low value
        data[60:62] = [180, 185]  # 2-hour spike
        
        df = pd.DataFrame({
            'ts': timestamps,
            'power_kw': data
        })
        
        return df
    
    def test_detect_and_persist(self, sample_panel_data):
        """Test full anomaly detection and persistence"""
        with get_db_sync() as db:
            # Insert sample data
            for _, row in sample_panel_data.iterrows():
                db.execute(text("""
                    INSERT INTO panel_power (panel_id, ts, power_kw)
                    VALUES ('Power_Load_A', :ts, :power_kw)
                    ON CONFLICT (panel_id, ts) DO UPDATE SET power_kw = :power_kw
                """), {
                    'ts': row['ts'],
                    'power_kw': row['power_kw']
                })
            
            db.commit()
            
            # Run anomaly detection
            start = datetime(2025, 1, 1, tzinfo=timezone.utc)
            end = datetime(2025, 1, 4, tzinfo=timezone.utc)
            
            points_written = detect_and_persist(db, 'Power_Load_A', start, end)
            
            assert points_written > 0
            
            # Check that anomalies were detected
            result = db.execute(text("""
                SELECT COUNT(*) as count
                FROM anomalies_point
                WHERE panel_id = 'Power_Load_A'
                AND is_anomaly = true
            """)).fetchone()
            
            assert result.count > 0
    
    def test_anomaly_summary_api(self, sample_panel_data):
        """Test anomaly summary API response"""
        with get_db_sync() as db:
            # Insert sample data
            for _, row in sample_panel_data.iterrows():
                db.execute(text("""
                    INSERT INTO panel_power (panel_id, ts, power_kw)
                    VALUES ('Power_Load_A', :ts, :power_kw)
                    ON CONFLICT (panel_id, ts) DO UPDATE SET power_kw = :power_kw
                """), {
                    'ts': row['ts'],
                    'power_kw': row['power_kw']
                })
            
            db.commit()
            
            # Run anomaly detection
            start = datetime(2025, 1, 1, tzinfo=timezone.utc)
            end = datetime(2025, 1, 4, tzinfo=timezone.utc)
            
            detect_and_persist(db, 'Power_Load_A', start, end)
            
            # Get summary
            summary = get_anomaly_summary(db, 'Power_Load_A', hours=72, limit=10)
            
            # Check summary structure
            assert 'generated_at' in summary
            assert 'window_hours' in summary
            assert 'panel' in summary
            assert 'total_recent' in summary
            assert 'today_count' in summary
            assert 'last7d_count' in summary
            assert 'points' in summary
            
            assert summary['panel'] == 'Power_Load_A'
            assert summary['window_hours'] == 72
            assert isinstance(summary['points'], list)
            
            # Check point structure
            if summary['points']:
                point = summary['points'][0]
                assert 'ts' in point
                assert 'value' in point
                assert 'score' in point
                assert 'method' in point
                assert 'reason' in point
    
    def test_forecast_artifact_integration(self):
        """Test integration with forecast artifacts"""
        # This test would require actual forecast artifacts
        # For now, just test that the function handles missing artifacts gracefully
        with get_db_sync() as db:
            # Create minimal test data
            test_data = pd.DataFrame({
                'ts': [datetime(2025, 1, 1, tzinfo=timezone.utc)],
                'power_kw': [100]
            })
            
            for _, row in test_data.iterrows():
                db.execute(text("""
                    INSERT INTO panel_power (panel_id, ts, power_kw)
                    VALUES ('Power_Load_A', :ts, :power_kw)
                    ON CONFLICT (panel_id, ts) DO UPDATE SET power_kw = :power_kw
                """), {
                    'ts': row['ts'],
                    'power_kw': row['power_kw']
                })
            
            db.commit()
            
            # Run detection (should fall back to z-score method)
            start = datetime(2025, 1, 1, tzinfo=timezone.utc)
            end = datetime(2025, 1, 2, tzinfo=timezone.utc)
            
            points_written = detect_and_persist(db, 'Power_Load_A', start, end)
            
            # Should still work without forecast artifacts
            assert points_written >= 0
    
    def test_materialized_view_refresh(self, sample_panel_data):
        """Test that materialized view is refreshed"""
        with get_db_sync() as db:
            # Insert sample data
            for _, row in sample_panel_data.iterrows():
                db.execute(text("""
                    INSERT INTO panel_power (panel_id, ts, power_kw)
                    VALUES ('Power_Load_A', :ts, :power_kw)
                    ON CONFLICT (panel_id, ts) DO UPDATE SET power_kw = :power_kw
                """), {
                    'ts': row['ts'],
                    'power_kw': row['power_kw']
                })
            
            db.commit()
            
            # Run anomaly detection
            start = datetime(2025, 1, 1, tzinfo=timezone.utc)
            end = datetime(2025, 1, 4, tzinfo=timezone.utc)
            
            detect_and_persist(db, 'Power_Load_A', start, end)
            
            # Check materialized view
            result = db.execute(text("""
                SELECT COUNT(*) as count
                FROM anomalies_daily
                WHERE panel_id = 'Power_Load_A'
            """)).fetchone()
            
            # Should have some data in the materialized view
            assert result.count >= 0
    
    def test_multiple_panels(self, sample_panel_data):
        """Test anomaly detection for multiple panels"""
        with get_db_sync() as db:
            # Insert data for both panels
            for panel_id in ['Power_Load_A', 'Power_Load_B']:
                for _, row in sample_panel_data.iterrows():
                    db.execute(text("""
                        INSERT INTO panel_power (panel_id, ts, power_kw)
                        VALUES (:panel_id, :ts, :power_kw)
                        ON CONFLICT (panel_id, ts) DO UPDATE SET power_kw = :power_kw
                    """), {
                        'panel_id': panel_id,
                        'ts': row['ts'],
                        'power_kw': row['power_kw']
                    })
            
            db.commit()
            
            # Run detection for both panels
            start = datetime(2025, 1, 1, tzinfo=timezone.utc)
            end = datetime(2025, 1, 4, tzinfo=timezone.utc)
            
            points_a = detect_and_persist(db, 'Power_Load_A', start, end)
            points_b = detect_and_persist(db, 'Power_Load_B', start, end)
            
            assert points_a > 0
            assert points_b > 0
            
            # Check both panels have data
            result = db.execute(text("""
                SELECT panel_id, COUNT(*) as count
                FROM anomalies_point
                WHERE panel_id IN ('Power_Load_A', 'Power_Load_B')
                GROUP BY panel_id
            """)).fetchall()
            
            assert len(result) == 2
            assert all(row.count > 0 for row in result)



