"""Data ingestion and management endpoints"""

from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse
import pandas as pd
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import os
from pathlib import Path

router = APIRouter(prefix="/api/v1/data", tags=["data"])

# Data directory path
DATA_DIR = Path("../../data/panel_data")

@router.post("/ingest/csv")
async def ingest_csv_data(
    file_path: str,
    frequency: str = "6hour"  # hourly, 6hour, daily
):
    """Ingest CSV data from the panel data directory"""
    try:
        # Construct full path
        csv_path = DATA_DIR / file_path
        
        if not csv_path.exists():
            raise HTTPException(status_code=404, detail=f"File not found: {csv_path}")
        
        # Read CSV data
        df = pd.read_csv(csv_path)
        
        # Convert DateTime column to datetime
        if 'DateTime' in df.columns:
            df['DateTime'] = pd.to_datetime(df['DateTime'])
        
        # Return sample data for now (in production, this would save to database)
        sample_data = df.head(10).to_dict('records')
        
        return {
            "status": "success",
            "message": f"Successfully loaded {len(df)} records from {file_path}",
            "frequency": frequency,
            "columns": list(df.columns),
            "sample_data": sample_data,
            "data_range": {
                "start": df['DateTime'].min().isoformat() if 'DateTime' in df.columns else None,
                "end": df['DateTime'].max().isoformat() if 'DateTime' in df.columns else None
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error ingesting data: {str(e)}")

@router.get("/panel/latest")
async def get_latest_panel_data():
    """Get latest panel data for dashboard"""
    try:
        # Use 6-hour data as default
        csv_path = DATA_DIR / "6hour_wide_panel_data.csv"
        
        if not csv_path.exists():
            raise HTTPException(status_code=404, detail="Panel data file not found")
        
        df = pd.read_csv(csv_path)
        df['DateTime'] = pd.to_datetime(df['DateTime'])
        
        # Get latest 24 data points (6 days of 6-hour data)
        latest_data = df.tail(24)
        
        # Format for dashboard
        power_data = []
        for _, row in latest_data.iterrows():
            power_data.append({
                "ts": row['DateTime'].isoformat(),
                "power_A": float(row['Power_Load_A']) if pd.notna(row['Power_Load_A']) else 0.0,
                "power_B": float(row['Power_Load_B']) if pd.notna(row['Power_Load_B']) else 0.0
            })
        
        return {
            "latest": {
                "ts": latest_data.iloc[-1]['DateTime'].isoformat(),
                "power_A": float(latest_data.iloc[-1]['Power_Load_A']) if pd.notna(latest_data.iloc[-1]['Power_Load_A']) else 0.0,
                "power_B": float(latest_data.iloc[-1]['Power_Load_B']) if pd.notna(latest_data.iloc[-1]['Power_Load_B']) else 0.0
            },
            "history": power_data
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting panel data: {str(e)}")

@router.get("/panel/history")
async def get_panel_history(
    start: str,
    end: str,
    resolution: str = "6hour"
):
    """Get historical panel data"""
    try:
        # Map resolution to file
        file_map = {
            "hourly": "hourly_wide_panel_data.csv",
            "6hour": "6hour_wide_panel_data.csv",
            "daily": "daily_wide_panel_data.csv"
        }
        
        csv_path = DATA_DIR / file_map.get(resolution, "6hour_wide_panel_data.csv")
        
        if not csv_path.exists():
            raise HTTPException(status_code=404, detail="Panel data file not found")
        
        df = pd.read_csv(csv_path)
        df['DateTime'] = pd.to_datetime(df['DateTime'])
        
        # Filter by date range
        start_date = pd.to_datetime(start)
        end_date = pd.to_datetime(end)
        
        filtered_df = df[(df['DateTime'] >= start_date) & (df['DateTime'] <= end_date)]
        
        # Format for dashboard
        power_data = []
        for _, row in filtered_df.iterrows():
            power_data.append({
                "ts": row['DateTime'].isoformat(),
                "power_A": float(row['Power_Load_A']) if pd.notna(row['Power_Load_A']) else 0.0,
                "power_B": float(row['Power_Load_B']) if pd.notna(row['Power_Load_B']) else 0.0
            })
        
        return {
            "data": power_data,
            "count": len(power_data),
            "resolution": resolution,
            "range": {
                "start": start,
                "end": end
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting panel history: {str(e)}")

@router.get("/files")
async def list_data_files():
    """List available data files"""
    try:
        files = []
        for file_path in DATA_DIR.glob("*.csv"):
            files.append({
                "name": file_path.name,
                "size": file_path.stat().st_size,
                "modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
            })
        
        return {
            "files": files,
            "directory": str(DATA_DIR)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing files: {str(e)}")

