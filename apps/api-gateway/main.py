"""EMS API Gateway with integrated CO₂ module"""

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx
import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import uvicorn
from contextlib import asynccontextmanager

# Import CO₂ module components
try:
    from app.routers import carbon, anomaly, optimizer, data, forecast
    from app.jobs.co2_pipeline import run_co2_pipeline
    from app.jobs.anomaly_detect import anomaly_detection_job
    from app.jobs.optimize_schedule import optimization_scheduler_job
    from app.config import settings
    from app.logging_conf import logger
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.interval import IntervalTrigger
    from apscheduler.triggers.cron import CronTrigger
    MODULES_AVAILABLE = True
except Exception as e:
    print(f"Warning: Some modules not available: {e}")
    MODULES_AVAILABLE = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    if MODULES_AVAILABLE:
        logger.info("Starting EMS API Gateway with CO₂ module")

        # Start schedulers
        scheduler = AsyncIOScheduler(timezone=settings.tz_default)

        # CO₂ pipeline scheduler
        scheduler.add_job(
            run_co2_pipeline,
            trigger=IntervalTrigger(minutes=settings.carbon_poll_mins),
            id="co2_pipeline",
            name="CO₂ Pipeline",
            replace_existing=True
        )

        # Anomaly detection scheduler (every 15 minutes)
        scheduler.add_job(
            anomaly_detection_job,
            trigger=IntervalTrigger(minutes=15),
            id="anomaly_detection",
            name="Anomaly Detection",
            replace_existing=True
        )

        # Optimization scheduler (hourly at minute 10, after forecast refresh)
        scheduler.add_job(
            optimization_scheduler_job,
            trigger=CronTrigger(minute=10),
            id="optimization_schedule",
            name="Optimization Schedule",
            replace_existing=True
        )

        scheduler.start()
        logger.info(f"Started CO₂ pipeline scheduler (every {settings.carbon_poll_mins} minutes)")
        logger.info("Started anomaly detection scheduler (every 15 minutes)")
        logger.info("Started optimization scheduler (hourly at minute 10)")

        yield

        # Shutdown
        scheduler.shutdown()
        logger.info("Shutdown EMS API Gateway")
    else:
        print("Starting EMS API Gateway in limited mode")
        yield


app = FastAPI(
    title="EMS API Gateway",
    description="Single entry point for Energy Management System with integrated CO₂ module",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Next.js frontend
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
if MODULES_AVAILABLE:
    app.include_router(carbon.router)
    app.include_router(anomaly.router)
    app.include_router(optimizer.router)
    app.include_router(data.router)
    app.include_router(forecast.router)

# Service URLs (in production, these would be environment variables)
SERVICES = {
    "forecast": "http://localhost:8001",
    "anomaly": "http://localhost:8002", 
    "optimize": "http://localhost:8003",
    "co2": "http://localhost:8004",
    "ingest": "http://localhost:8005",
    "timeseries": "http://localhost:8006"
}

@app.get("/")
async def root():
    return {"message": "EMS API Gateway with CO₂ module", "status": "healthy"}

@app.get("/health")
async def health_check():
    """Quick status check for all services"""
    health_status = {"gateway": "healthy", "services": {}}
    
    async with httpx.AsyncClient() as client:
        for service_name, service_url in SERVICES.items():
            try:
                response = await client.get(f"{service_url}/health", timeout=2.0)
                health_status["services"][service_name] = "healthy" if response.status_code == 200 else "unhealthy"
            except:
                health_status["services"][service_name] = "unreachable"
    
    return health_status

# ==================== DATA ENDPOINTS ====================

@app.get("/api/v1/data/files")
async def list_data_files():
    """List available data files"""
    try:
        import os
        from pathlib import Path
        
        data_dir = Path("/app/data/panel_data")
        files = []
        
        if data_dir.exists():
            for file_path in data_dir.glob("*.csv"):
                files.append({
                    "name": file_path.name,
                    "size": file_path.stat().st_size,
                    "modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
                })
        
        return {
            "files": files,
            "directory": str(data_dir)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing files: {str(e)}")

@app.get("/api/v1/data/panel/latest")
async def get_latest_panel_data():
    """Get latest panel data for dashboard"""
    try:
        import pandas as pd
        from pathlib import Path
        
        # Use 6-hour data as default
        csv_path = Path("/app/data/panel_data/6hour_wide_panel_data.csv")
        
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

@app.get("/api/v1/data/panel/history")
async def get_panel_history(start: str, end: str, resolution: str = "6hour"):
    """Get historical panel data"""
    try:
        import pandas as pd
        from pathlib import Path
        
        # Map resolution to file
        file_map = {
            "hourly": "hourly_wide_panel_data.csv",
            "6hour": "6hour_wide_panel_data.csv",
            "daily": "daily_wide_panel_data.csv"
        }
        
        csv_path = Path("/app/data/panel_data") / file_map.get(resolution, "6hour_wide_panel_data.csv")
        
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

@app.get("/api/v1/forecast/latest")
async def get_latest_forecast():
    """Get the latest forecast results"""
    try:
        import json
        from pathlib import Path
        
        # Check if forecast results exist
        forecast_file = Path("/app/scripts/nhits_results/6hour/forecast_results.json")
        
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

@app.get("/api/v1/plots-available")
async def list_available_plots():
    """List all available plots"""
    return {
        "data_plots": [
            {"name": "power_trends", "title": "Power Load Trends", "description": "Historical power load over time"},
            {"name": "daily_patterns", "title": "Daily Patterns", "description": "Daily power consumption patterns"},
            {"name": "energy_summary", "title": "Energy Summary", "description": "Energy consumption summary statistics"},
            {"name": "forecast", "title": "Simple Forecast", "description": "Basic power load forecast"}
        ],
        "nhits_plots": [
            {"name": "nhits_forecast", "title": "NHITS Forecast", "description": "Advanced ML forecast results"},
            {"name": "nhits_performance", "title": "Model Performance", "description": "NHITS model performance metrics"},
            {"name": "nhits_prediction", "title": "Prediction Comparison", "description": "Actual vs predicted values"},
            {"name": "nhits_error", "title": "Error Analysis", "description": "Forecast error analysis"}
        ]
    }

@app.get("/api/v1/plots/image/{plot_type}")
async def get_plot(plot_type: str):
    """Get generated plots"""
    try:
        from fastapi.responses import FileResponse
        import os
        
        # Define plot paths
        plot_paths = {
            "power_trends": "/app/data/plots/power_load_trends.png",
            "daily_patterns": "/app/data/plots/daily_patterns.png", 
            "energy_summary": "/app/data/plots/energy_summary.png",
            "forecast": "/app/data/plots/power_forecast.png",
            "nhits_forecast": "/app/data/nhits_results/6hour/future_forecast.png",
            "nhits_performance": "/app/data/nhits_results/6hour/performance_dashboard.png",
            "nhits_prediction": "/app/data/nhits_results/6hour/prediction_comparison.png",
            "nhits_error": "/app/data/nhits_results/6hour/error_analysis.png"
        }
        
        if plot_type not in plot_paths:
            raise HTTPException(status_code=404, detail=f"Plot type '{plot_type}' not found")
        
        plot_path = plot_paths[plot_type]
        
        if not os.path.exists(plot_path):
            raise HTTPException(status_code=404, detail=f"Plot file not found: {plot_path}")
        
        return FileResponse(plot_path, media_type="image/png")
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error serving plot: {str(e)}")

@app.post("/api/v1/forecast/train")
async def train_forecast_model():
    """Train the NHITS forecasting model"""
    try:
        import subprocess
        import asyncio
        
        # Run the NHITS training script in background
        script_path = Path("/app/scripts/nhits_multi_frequency_forecaster.py")
        
        if not script_path.exists():
            raise HTTPException(status_code=404, detail="NHITS script not found")
        
        # Start training in background
        process = await asyncio.create_subprocess_exec(
            "python", str(script_path),
            cwd="/app/scripts",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        return {
            "status": "started",
            "message": "NHITS model training started in background",
            "estimated_time": "2-5 minutes with reduced epochs",
            "pid": process.pid
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error starting training: {str(e)}")

def generate_mock_forecast():
    """Generate mock forecast data"""
    import numpy as np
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
    
    # Generate forecast points based on your actual data patterns
    for i in range(24):
        timestamp = now + timedelta(hours=i)
        # Use patterns from your actual data
        hour = timestamp.hour
        if 6 <= hour <= 18:  # Daytime - higher power
            power_a = 50 + np.sin((hour - 6) * np.pi / 12) * 30 + np.random.normal(0, 5)
            power_b = 45 + np.cos((hour - 6) * np.pi / 12) * 25 + np.random.normal(0, 5)
        else:  # Nighttime - lower power
            power_a = 5 + np.random.normal(0, 2)
            power_b = 5 + np.random.normal(0, 2)
        
        forecast_data["series"]["Power_Load_A"].append({
            "ts": timestamp.isoformat(),
            "yhat": max(0, power_a)  # Ensure non-negative
        })
        forecast_data["series"]["Power_Load_B"].append({
            "ts": timestamp.isoformat(),
            "yhat": max(0, power_b)  # Ensure non-negative
        })
    
    return forecast_data

# ==================== INGEST ENDPOINTS ====================

@app.post("/ingest/panel")
async def ingest_panel_data(file: UploadFile = File(...)):
    """Ingest panel power data from CSV"""
    try:
        # Forward to data-ingestor service
        async with httpx.AsyncClient() as client:
            files = {"file": (file.filename, file.file, file.content_type)}
            response = await client.post(f"{SERVICES['ingest']}/panel", files=files)
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingest error: {str(e)}")

@app.post("/ingest/weather")
async def ingest_weather_data(file: UploadFile = File(...)):
    """Ingest weather data from CSV"""
    try:
        async with httpx.AsyncClient() as client:
            files = {"file": (file.filename, file.file, file.content_type)}
            response = await client.post(f"{SERVICES['ingest']}/weather", files=files)
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Weather ingest error: {str(e)}")

# ==================== FORECAST ENDPOINTS ====================

@app.get("/forecast/predict")
async def get_forecast(panel_id: str, horizon: int = 24):
    """Get power forecast for a panel"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SERVICES['forecast']}/predict",
                params={"panel_id": panel_id, "horizon": horizon}
            )
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Forecast error: {str(e)}")

@app.get("/forecast/plot")
async def get_forecast_plot(panel_id: str, horizon: int = 24):
    """Get NHITS forecast plot for a panel"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SERVICES['forecast']}/plot",
                params={"panel_id": panel_id, "horizon": horizon}
            )
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Forecast plot error: {str(e)}")

@app.get("/forecast/next-day")
async def get_next_day_forecast(panel_id: str):
    """Get next day forecast"""
    return await get_forecast(panel_id, horizon=24)

# ==================== ANOMALY ENDPOINTS ====================

@app.get("/anomaly/score")
async def get_anomaly_score(panel_id: str):
    """Get anomaly detection results for a panel"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SERVICES['anomaly']}/score",
                params={"panel_id": panel_id}
            )
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Anomaly error: {str(e)}")

@app.get("/anomaly/recent")
async def get_recent_anomalies(panel_id: str, hours: int = 48):
    """Get recent anomalies for a panel"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SERVICES['anomaly']}/recent",
                params={"panel_id": panel_id, "hours": hours}
            )
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Recent anomalies error: {str(e)}")

# ==================== OPTIMIZATION ENDPOINTS ====================

@app.get("/optimize/load-shift")
async def get_load_optimization(panel_id: str):
    """Get load shifting recommendations"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SERVICES['optimize']}/load-shift",
                params={"panel_id": panel_id}
            )
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Optimization error: {str(e)}")

@app.get("/optimize/schedule")
async def get_optimized_schedule(panel_id: str):
    """Get optimized device scheduling"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SERVICES['optimize']}/schedule",
                params={"panel_id": panel_id}
            )
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Schedule optimization error: {str(e)}")

# ==================== CO2 ENDPOINTS (Legacy - now handled by integrated module) ====================

@app.get("/co2/avoided")
async def get_co2_avoided(panel_id: str, bucket: str = "1h", date: Optional[str] = None):
    """Get CO2 emissions avoided by solar panels (legacy endpoint)"""
    try:
        async with httpx.AsyncClient() as client:
            params = {"panel_id": panel_id, "bucket": bucket}
            if date:
                params["date"] = date
            response = await client.get(f"{SERVICES['co2']}/avoided", params=params)
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"CO2 calculation error: {str(e)}")

@app.get("/co2/intensity")
async def get_grid_intensity(panel_id: str):
    """Get current grid carbon intensity (legacy endpoint)"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SERVICES['co2']}/intensity",
                params={"panel_id": panel_id}
            )
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Grid intensity error: {str(e)}")

# ==================== TIMESERIES DATA ENDPOINTS ====================

@app.get("/data/panel/{panel_id}")
async def get_panel_data(panel_id: str, start_time: Optional[str] = None, end_time: Optional[str] = None):
    """Get panel power data from timeseries database"""
    try:
        async with httpx.AsyncClient() as client:
            params = {"panel_id": panel_id}
            if start_time:
                params["start_time"] = start_time
            if end_time:
                params["end_time"] = end_time
            response = await client.get(f"{SERVICES['timeseries']}/panel/{panel_id}", params=params)
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Panel data error: {str(e)}")

@app.get("/data/weather")
async def get_weather_data(start_time: Optional[str] = None, end_time: Optional[str] = None):
    """Get weather data from timeseries database"""
    try:
        async with httpx.AsyncClient() as client:
            params = {}
            if start_time:
                params["start_time"] = start_time
            if end_time:
                params["end_time"] = end_time
            response = await client.get(f"{SERVICES['timeseries']}/weather", params=params)
            return JSONResponse(content=response.json(), status_code=response.status_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Weather data error: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
