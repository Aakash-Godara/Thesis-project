"""Anomaly detection service for EMS"""

import pandas as pd
import numpy as np
import json
import os
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, List, Tuple
import pytz
from sqlalchemy import text
from app.config import settings
from app.logging_conf import logger


def load_series(db, panel_id: str, start: datetime, end: datetime) -> pd.DataFrame:
    """Load actual power series from database"""
    query = text("""
        SELECT ts, power_kw as value
        FROM panel_power 
        WHERE panel_id = :panel_id 
        AND ts >= :start 
        AND ts <= :end
        ORDER BY ts
    """)
    
    result = db.execute(query, {
        "panel_id": panel_id,
        "start": start,
        "end": end
    })
    
    df = pd.DataFrame(result.fetchall(), columns=['ts', 'value'])
    if df.empty:
        return pd.DataFrame()
    
    df['ts'] = pd.to_datetime(df['ts'])
    df.set_index('ts', inplace=True)
    df.index = df.index.tz_convert('UTC')
    
    # Resample to hourly for consistency
    df = df.resample('H').mean()
    
    return df


def rolling_zscore(df: pd.DataFrame, window_hours: int = 48) -> pd.DataFrame:
    """Compute rolling z-score baseline"""
    if df.empty:
        return df.copy()
    
    # Rolling mean and std
    rolling_mean = df['value'].rolling(window=window_hours, min_periods=1).mean()
    rolling_std = df['value'].rolling(window=window_hours, min_periods=1).std()
    
    # Compute z-score
    z_scores = (df['value'] - rolling_mean) / rolling_std
    z_scores = z_scores.fillna(0)  # Handle NaN at window edges
    
    result = df.copy()
    result['baseline'] = rolling_mean
    result['score'] = z_scores
    result['method'] = 'zscore'
    
    return result


def rolling_median_mad(df: pd.DataFrame, window_hours: int = 48) -> pd.DataFrame:
    """Compute robust baseline using median and MAD"""
    if df.empty:
        return df.copy()
    
    # Rolling median and MAD
    rolling_median = df['value'].rolling(window=window_hours, min_periods=1).median()
    rolling_mad = df['value'].rolling(window=window_hours, min_periods=1).apply(
        lambda x: np.median(np.abs(x - np.median(x)))
    )
    
    # Robust z-score: (value - median) / (1.4826 * MAD)
    robust_z_scores = (df['value'] - rolling_median) / (1.4826 * rolling_mad)
    robust_z_scores = robust_z_scores.fillna(0)
    
    result = df.copy()
    result['baseline'] = rolling_median
    result['score'] = robust_z_scores
    result['method'] = 'rolling_median'
    
    return result


def load_forecast_artifacts(panel_id: str, start: datetime, end: datetime) -> Optional[pd.DataFrame]:
    """Load forecast artifacts if available"""
    forecast_path = Path("apps/model-forecast/outputs") / f"next24h_forecast_Power_Load_{panel_id}.json"
    
    if not forecast_path.exists():
        return None
    
    try:
        with open(forecast_path, 'r') as f:
            forecast_data = json.load(f)
        
        df = pd.DataFrame(forecast_data)
        df['ts'] = pd.to_datetime(df['ts'])
        df.set_index('ts', inplace=True)
        df.index = df.index.tz_convert('UTC')
        
        # Filter to requested time range
        df = df[(df.index >= start) & (df.index <= end)]
        
        return df.rename(columns={'yhat': 'forecast'})
    except Exception as e:
        logger.warning(f"Failed to load forecast artifacts: {e}")
        return None


def residual_zscore(df_actual: pd.DataFrame, df_forecast: pd.DataFrame) -> pd.DataFrame:
    """Compute residual z-score vs forecast"""
    if df_actual.empty or df_forecast.empty:
        return df_actual.copy()
    
    # Align on timestamps
    aligned = df_actual.join(df_forecast, how='inner')
    
    if aligned.empty:
        return df_actual.copy()
    
    # Compute residuals
    aligned['residual'] = aligned['value'] - aligned['forecast']
    
    # Rolling z-score on residuals
    window_hours = settings.anom_z_window_hours
    rolling_mean = aligned['residual'].rolling(window=window_hours, min_periods=1).mean()
    rolling_std = aligned['residual'].rolling(window=window_hours, min_periods=1).std()
    
    residual_z_scores = (aligned['residual'] - rolling_mean) / rolling_std
    residual_z_scores = residual_z_scores.fillna(0)
    
    result = df_actual.copy()
    result['baseline'] = aligned['forecast']
    result['residual'] = aligned['residual']
    result['score'] = residual_z_scores
    result['method'] = 'residual_z'
    
    return result


def apply_persistence_filter(df: pd.DataFrame, min_persist: int = 2) -> pd.DataFrame:
    """Apply persistence filter to reduce false positives"""
    if df.empty:
        return df
    
    # Mark potential anomalies
    df['is_potential'] = np.abs(df['score']) >= settings.anom_z_threshold
    
    # Apply persistence filter
    df['is_anomaly'] = False
    
    # Find consecutive sequences
    groups = (df['is_potential'] != df['is_potential'].shift()).cumsum()
    
    for group_id in groups.unique():
        group_mask = groups == group_id
        group_data = df[group_mask]
        
        if group_data['is_potential'].iloc[0] and len(group_data) >= min_persist:
            df.loc[group_mask, 'is_anomaly'] = True
    
    return df


def apply_daytime_filter(df: pd.DataFrame) -> pd.DataFrame:
    """Apply daytime filter to suppress night anomalies"""
    if df.empty:
        return df
    
    # Convert to London timezone for filtering
    london_tz = pytz.timezone('Europe/London')
    df_london = df.copy()
    df_london.index = df_london.index.tz_convert(london_tz)
    
    # Extract hour in London timezone
    hour_london = df_london.index.hour
    
    # Apply daytime filter
    daytime_mask = (hour_london >= settings.anom_day_start_local) & (hour_london <= settings.anom_day_end_local)
    
    # Suppress anomalies outside daytime hours
    df['is_anomaly'] = df['is_anomaly'] & daytime_mask
    
    return df


def generate_reason(df: pd.DataFrame) -> pd.DataFrame:
    """Generate human-readable reason for anomalies"""
    if df.empty:
        return df
    
    def make_reason(row):
        if not row['is_anomaly']:
            return None
        
        method = row['method']
        score = row['score']
        
        if method == 'residual_z':
            residual = row.get('residual', 0)
            return f"residual_z={score:.2f}, residual={residual:.1f}kW"
        else:
            return f"{method}_z={score:.2f}"
    
    df['reason'] = df.apply(make_reason, axis=1)
    return df


async def detect_and_persist(db, panel_id: str, start: datetime, end: datetime) -> int:
    """Main anomaly detection and persistence function"""
    logger.info(f"Starting anomaly detection for panel {panel_id}")
    
    # Load actual data
    df_actual = load_series(db, panel_id, start, end)
    if df_actual.empty:
        logger.warning(f"No data found for panel {panel_id}")
        return 0
    
    # Choose detection method
    if settings.anom_use_residuals:
        df_forecast = load_forecast_artifacts(panel_id, start, end)
        if df_forecast is not None:
            logger.info(f"Using residual z-score method for panel {panel_id}")
            df_result = residual_zscore(df_actual, df_forecast)
        else:
            logger.info(f"No forecast artifacts found, using rolling z-score for panel {panel_id}")
            df_result = rolling_zscore(df_actual, settings.anom_z_window_hours)
    else:
        logger.info(f"Using rolling z-score method for panel {panel_id}")
        df_result = rolling_zscore(df_actual, settings.anom_z_window_hours)
    
    # Apply filters
    df_result = apply_persistence_filter(df_result, settings.anom_min_persist)
    df_result = apply_daytime_filter(df_result)
    df_result = generate_reason(df_result)
    
    # Persist to database
    points_written = 0
    for ts, row in df_result.iterrows():
        try:
            query = text("""
                INSERT INTO anomalies_point 
                (panel_id, ts, value, baseline, residual, score, method, reason, is_anomaly)
                VALUES (:panel_id, :ts, :value, :baseline, :residual, :score, :method, :reason, :is_anomaly)
                ON CONFLICT (panel_id, ts, method) 
                DO UPDATE SET
                    value = EXCLUDED.value,
                    baseline = EXCLUDED.baseline,
                    residual = EXCLUDED.residual,
                    score = EXCLUDED.score,
                    reason = EXCLUDED.reason,
                    is_anomaly = EXCLUDED.is_anomaly,
                    inserted_at = now()
            """)
            
            db.execute(query, {
                "panel_id": panel_id,
                "ts": ts,
                "value": row['value'],
                "baseline": row.get('baseline'),
                "residual": row.get('residual'),
                "score": row['score'],
                "method": row['method'],
                "reason": row.get('reason'),
                "is_anomaly": row['is_anomaly']
            })
            points_written += 1
            
        except Exception as e:
            logger.error(f"Failed to persist anomaly point: {e}")
    
    # Refresh materialized view
    try:
        db.execute(text("REFRESH MATERIALIZED VIEW CONCURRENTLY anomalies_daily"))
    except Exception as e:
        logger.warning(f"Failed to refresh materialized view: {e}")
    
    logger.info(f"Anomaly detection complete for panel {panel_id}: {points_written} points written")
    return points_written


def get_anomaly_summary(db, panel_id: str, hours: int = 72, limit: int = 300) -> Dict:
    """Get anomaly summary for API response"""
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=hours)
    
    # Get anomaly points
    query = text("""
        SELECT ts, value, baseline, residual, score, method, reason
        FROM anomalies_point 
        WHERE panel_id = :panel_id 
        AND ts >= :start 
        AND ts <= :end
        AND is_anomaly = true
        ORDER BY ts DESC
        LIMIT :limit
    """)
    
    result = db.execute(query, {
        "panel_id": panel_id,
        "start": start,
        "end": end,
        "limit": limit
    })
    
    points = []
    for row in result.fetchall():
        points.append({
            "ts": row.ts,
            "value": row.value,
            "baseline": row.baseline,
            "residual": row.residual,
            "score": row.score,
            "method": row.method,
            "reason": row.reason
        })
    
    # Get counts
    count_query = text("""
        SELECT 
            COUNT(*) as total_recent,
            COUNT(*) FILTER (WHERE (ts AT TIME ZONE 'Europe/London')::date = (now() AT TIME ZONE 'Europe/London')::date) as today_count,
            COUNT(*) FILTER (WHERE ts >= now() - interval '7 days') as last7d_count
        FROM anomalies_point 
        WHERE panel_id = :panel_id 
        AND ts >= :start 
        AND ts <= :end
        AND is_anomaly = true
    """)
    
    count_result = db.execute(count_query, {
        "panel_id": panel_id,
        "start": start,
        "end": end
    })
    
    counts = count_result.fetchone()
    
    return {
        "generated_at": datetime.now(timezone.utc),
        "window_hours": hours,
        "panel": panel_id,
        "total_recent": counts.total_recent or 0,
        "today_count": counts.today_count or 0,
        "last7d_count": counts.last7d_count or 0,
        "points": points
    }



