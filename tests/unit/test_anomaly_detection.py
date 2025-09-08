"""Unit tests for anomaly detection service"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from app.services.anomaly import (
    rolling_zscore,
    rolling_median_mad,
    residual_zscore,
    apply_persistence_filter,
    apply_daytime_filter,
    generate_reason
)


class TestRollingZScore:
    """Test rolling z-score baseline calculation"""
    
    def test_empty_dataframe(self):
        """Test with empty dataframe"""
        df = pd.DataFrame()
        result = rolling_zscore(df)
        assert result.empty
    
    def test_normal_data(self):
        """Test with normal data"""
        # Create test data with known mean and std
        np.random.seed(42)
        data = np.random.normal(100, 10, 100)
        df = pd.DataFrame({'value': data})
        df.index = pd.date_range('2025-01-01', periods=100, freq='H')
        
        result = rolling_zscore(df, window_hours=24)
        
        assert 'baseline' in result.columns
        assert 'score' in result.columns
        assert 'method' in result.columns
        assert result['method'].iloc[0] == 'zscore'
        
        # Check that z-scores are reasonable
        assert result['score'].abs().max() < 5  # No extreme outliers
    
    def test_window_edges(self):
        """Test NaN handling at window edges"""
        df = pd.DataFrame({'value': [1, 2, 3, 4, 5]})
        df.index = pd.date_range('2025-01-01', periods=5, freq='H')
        
        result = rolling_zscore(df, window_hours=3)
        
        # Should not have NaN values
        assert not result['score'].isna().any()
        assert not result['baseline'].isna().any()


class TestRollingMedianMad:
    """Test robust baseline calculation"""
    
    def test_empty_dataframe(self):
        """Test with empty dataframe"""
        df = pd.DataFrame()
        result = rolling_median_mad(df)
        assert result.empty
    
    def test_robust_to_outliers(self):
        """Test that MAD is robust to outliers"""
        # Create data with outliers
        data = [100] * 20 + [1000] + [100] * 20  # One outlier
        df = pd.DataFrame({'value': data})
        df.index = pd.date_range('2025-01-01', periods=41, freq='H')
        
        result = rolling_median_mad(df, window_hours=10)
        
        # The outlier should have high score but not break the method
        outlier_score = result['score'].iloc[20]
        assert abs(outlier_score) > 2  # Should be flagged as outlier
        
        # Other scores should be reasonable
        other_scores = result['score'].drop(result.index[20])
        assert other_scores.abs().max() < 3


class TestResidualZScore:
    """Test residual z-score calculation"""
    
    def test_empty_dataframes(self):
        """Test with empty dataframes"""
        df_actual = pd.DataFrame()
        df_forecast = pd.DataFrame()
        result = residual_zscore(df_actual, df_forecast)
        assert result.empty
    
    def test_aligned_timestamps(self):
        """Test with aligned timestamps"""
        # Create aligned data
        timestamps = pd.date_range('2025-01-01', periods=10, freq='H')
        df_actual = pd.DataFrame({'value': [100, 110, 120, 130, 140, 150, 160, 170, 180, 190]})
        df_actual.index = timestamps
        
        df_forecast = pd.DataFrame({'forecast': [95, 105, 115, 125, 135, 145, 155, 165, 175, 185]})
        df_forecast.index = timestamps
        
        result = residual_zscore(df_actual, df_forecast)
        
        assert 'residual' in result.columns
        assert 'baseline' in result.columns
        assert 'method' in result.columns
        assert result['method'].iloc[0] == 'residual_z'
        
        # Check residuals are correct
        expected_residuals = df_actual['value'] - df_forecast['forecast']
        np.testing.assert_array_almost_equal(result['residual'], expected_residuals)
    
    def test_misaligned_timestamps(self):
        """Test with misaligned timestamps"""
        df_actual = pd.DataFrame({'value': [100, 110, 120]})
        df_actual.index = pd.date_range('2025-01-01', periods=3, freq='H')
        
        df_forecast = pd.DataFrame({'forecast': [95, 105]})
        df_forecast.index = pd.date_range('2025-01-01 01:00:00', periods=2, freq='H')
        
        result = residual_zscore(df_actual, df_forecast)
        
        # Should only have data for overlapping timestamps
        assert len(result) == 2


class TestPersistenceFilter:
    """Test persistence filter logic"""
    
    def test_no_persistence(self):
        """Test with no persistence requirement"""
        df = pd.DataFrame({
            'score': [0, 0, 3.5, 0, 0],  # Single outlier
            'is_potential': [False, False, True, False, False]
        })
        df.index = pd.date_range('2025-01-01', periods=5, freq='H')
        
        result = apply_persistence_filter(df, min_persist=1)
        
        assert result['is_anomaly'].iloc[2] == True
        assert result['is_anomaly'].sum() == 1
    
    def test_persistence_required(self):
        """Test with persistence requirement"""
        df = pd.DataFrame({
            'score': [0, 3.5, 3.6, 0, 0],  # Two consecutive outliers
            'is_potential': [False, True, True, False, False]
        })
        df.index = pd.date_range('2025-01-01', periods=5, freq='H')
        
        result = apply_persistence_filter(df, min_persist=2)
        
        assert result['is_anomaly'].iloc[1] == True
        assert result['is_anomaly'].iloc[2] == True
        assert result['is_anomaly'].sum() == 2
    
    def test_insufficient_persistence(self):
        """Test with insufficient persistence"""
        df = pd.DataFrame({
            'score': [0, 3.5, 0, 0, 0],  # Single outlier
            'is_potential': [False, True, False, False, False]
        })
        df.index = pd.date_range('2025-01-01', periods=5, freq='H')
        
        result = apply_persistence_filter(df, min_persist=2)
        
        assert result['is_anomaly'].sum() == 0


class TestDaytimeFilter:
    """Test daytime filter logic"""
    
    def test_daytime_anomalies(self):
        """Test that daytime anomalies are preserved"""
        # Create data with anomalies at different hours
        timestamps = pd.date_range('2025-01-01', periods=24, freq='H')
        df = pd.DataFrame({
            'is_anomaly': [True] * 24,
            'score': [3.5] * 24
        })
        df.index = timestamps
        
        result = apply_daytime_filter(df)
        
        # Anomalies during daytime (6-20) should be preserved
        daytime_hours = df.index.hour
        daytime_mask = (daytime_hours >= 6) & (daytime_hours <= 20)
        
        assert result['is_anomaly'][daytime_mask].all()
    
    def test_nighttime_anomalies(self):
        """Test that nighttime anomalies are suppressed"""
        # Create data with anomalies at night
        timestamps = pd.date_range('2025-01-01 22:00:00', periods=8, freq='H')
        df = pd.DataFrame({
            'is_anomaly': [True] * 8,
            'score': [3.5] * 8
        })
        df.index = timestamps
        
        result = apply_daytime_filter(df)
        
        # Nighttime anomalies should be suppressed
        assert result['is_anomaly'].sum() == 0


class TestReasonGeneration:
    """Test reason generation logic"""
    
    def test_non_anomaly_points(self):
        """Test that non-anomaly points get no reason"""
        df = pd.DataFrame({
            'is_anomaly': [False, False],
            'method': ['zscore', 'residual_z'],
            'score': [1.5, 2.0]
        })
        
        result = generate_reason(df)
        
        assert result['reason'].isna().all()
    
    def test_zscore_reason(self):
        """Test z-score reason generation"""
        df = pd.DataFrame({
            'is_anomaly': [True],
            'method': ['zscore'],
            'score': [3.2]
        })
        
        result = generate_reason(df)
        
        assert 'zscore_z=3.20' in result['reason'].iloc[0]
    
    def test_residual_reason(self):
        """Test residual z-score reason generation"""
        df = pd.DataFrame({
            'is_anomaly': [True],
            'method': ['residual_z'],
            'score': [2.8],
            'residual': [15.5]
        })
        
        result = generate_reason(df)
        
        reason = result['reason'].iloc[0]
        assert 'residual_z=2.80' in reason
        assert 'residual=15.5kW' in reason



