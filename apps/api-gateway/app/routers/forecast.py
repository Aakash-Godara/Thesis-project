"""Forecasting endpoints using NHITS model"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import os
import subprocess
import json
from pathlib import Path

router = APIRouter(prefix="/api/v1/forecast", tags=["forecast"])

# Paths
DATA_DIR = Path("../../data/panel_data")
SCRIPTS_DIR = Path("../../scripts")
RESULTS_DIR = Path("../../nhits_results")

@router.get("/latest")
async def get_latest_forecast():
    """Get the latest forecast results"""
    try:
        # Check if forecast results exist
        forecast_file = RESULTS_DIR / "6hour" / "forecast_results.json"
        
        if not forecast_file.exists():
            # Return mock forecast if no results available
            return generate_mock_forecast()
        
        # Load actual forecast results
        with open(forecast_file, 'r') as f:
            forecast_data = json.load(f)
        
        return forecast_data
        
    except Exception as e:
        # Fallback to mock data
        return generate_mock_forecast()

@router.post("/train")
async def train_forecast_model(background_tasks: BackgroundTasks):
    """Train the NHITS forecasting model"""
    try:
        # Run the NHITS training script in background
        background_tasks.add_task(run_nhits_training)
        
        return {
            "status": "started",
            "message": "NHITS model training started in background",
            "estimated_time": "2-5 minutes with reduced epochs"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error starting training: {str(e)}")

@router.get("/status")
async def get_training_status():
    """Get the status of model training"""
    try:
        # Check if training is complete
        forecast_file = RESULTS_DIR / "6hour" / "forecast_results.json"
        
        if forecast_file.exists():
            return {
                "status": "completed",
                "message": "Model training completed",
                "results_available": True
            }
        else:
            return {
                "status": "not_started",
                "message": "No training results found",
                "results_available": False
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error checking status: {str(e)}")

def generate_mock_forecast():
    """Generate mock forecast data"""
    now = datetime.now()
    
    # Generate 24-hour forecast
    forecast_data = {
        "targets": ["Power_Load_A", "Power_Load_B"],
        "horizon": 24,
        "generated_at": now.isoformat(),
        "series": {
            "Power_Load_A": [],
            "Power_Load_B": []
        }
    }
    
    # Generate forecast points
    for i in range(24):
        timestamp = now + timedelta(hours=i)
        forecast_data["series"]["Power_Load_A"].append({
            "ts": timestamp.isoformat(),
            "yhat": 25.0 + np.sin(i * np.pi / 12) * 15.0 + np.random.normal(0, 2)
        })
        forecast_data["series"]["Power_Load_B"].append({
            "ts": timestamp.isoformat(),
            "yhat": 20.0 + np.cos(i * np.pi / 12) * 12.0 + np.random.normal(0, 2)
        })
    
    return forecast_data

async def run_nhits_training():
    """Run NHITS training script"""
    try:
        # Change to scripts directory and run the training
        script_path = SCRIPTS_DIR / "nhits_multi_frequency_forecaster.py"
        
        if not script_path.exists():
            print(f"NHITS script not found at {script_path}")
            return
        
        # Run the script
        result = subprocess.run([
            "python", str(script_path)
        ], capture_output=True, text=True, cwd=str(SCRIPTS_DIR.parent))
        
        if result.returncode == 0:
            print("NHITS training completed successfully")
        else:
            print(f"NHITS training failed: {result.stderr}")
            
    except Exception as e:
        print(f"Error running NHITS training: {e}")

@router.get("/data/summary")
async def get_forecast_data_summary():
    """Get summary of available forecast data"""
    try:
        summary = {
            "data_files": [],
            "results_available": False,
            "last_training": None
        }
        
        # Check data files
        for file_path in DATA_DIR.glob("*.csv"):
            summary["data_files"].append({
                "name": file_path.name,
                "size": file_path.stat().st_size,
                "modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
            })
        
        # Check if results exist
        forecast_file = RESULTS_DIR / "6hour" / "forecast_results.json"
        if forecast_file.exists():
            summary["results_available"] = True
            summary["last_training"] = datetime.fromtimestamp(forecast_file.stat().st_mtime).isoformat()
        
        return summary
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting data summary: {str(e)}")

