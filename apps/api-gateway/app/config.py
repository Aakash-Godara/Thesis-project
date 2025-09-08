"""Configuration settings for EMS API Gateway"""

import os
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""
    
    # Database settings
    db_host: str = os.getenv("DB_HOST", "localhost")
    db_port: int = int(os.getenv("DB_PORT", "5432"))
    db_name: str = os.getenv("DB_NAME", "ems")
    db_user: str = os.getenv("DB_USER", "ems_user")
    db_password: str = os.getenv("DB_PASSWORD", "change_me_local_only")
    
    # Carbon intensity API settings
    carbon_api_base: str = os.getenv("CARBON_API_BASE", "https://api.carbonintensity.org.uk")
    carbon_region: str = os.getenv("CARBON_REGION", "GB")
    carbon_poll_mins: int = int(os.getenv("CARBON_POLL_MINS", "5"))
    carbon_fallback_g_per_kwh: int = int(os.getenv("CARBON_FALLBACK_G_PER_KWH", "200"))
    
    # Timezone settings
    tz_default: str = os.getenv("TZ_DEFAULT", "Europe/London")
    
    # Anomaly detection settings
    anom_z_window_hours: int = int(os.getenv("ANOM_Z_WINDOW_HOURS", "48"))
    anom_z_threshold: float = float(os.getenv("ANOM_Z_THRESHOLD", "3.0"))
    anom_min_persist: int = int(os.getenv("ANOM_MIN_PERSIST", "2"))
    anom_use_residuals: bool = os.getenv("ANOM_USE_RESIDUALS", "true").lower() == "true"
    anom_day_start_local: int = int(os.getenv("ANOM_DAY_START_LOCAL", "6"))
    anom_day_end_local: int = int(os.getenv("ANOM_DAY_END_LOCAL", "20"))
    
    # Optimization settings
    opt_objective: str = os.getenv("OPT_OBJECTIVE", "cost")
    opt_w_cost: float = float(os.getenv("OPT_W_COST", "1.0"))
    opt_w_co2: float = float(os.getenv("OPT_W_CO2", "0.0"))
    opt_include_battery: bool = os.getenv("OPT_INCLUDE_BATTERY", "true").lower() == "true"
    opt_solver: str = os.getenv("OPT_SOLVER", "pulp")
    
    # Service URLs
    forecast_base: str = os.getenv("FORECAST_BASE", "http://model-forecast:8001")
    anomaly_base: str = os.getenv("ANOMALY_BASE", "http://model-anomaly:8002")
    optimizer_base: str = os.getenv("OPTIMIZER_BASE", "http://model-optimizer:8003")
    co2_base: str = os.getenv("CO2_BASE", "http://co2-engine:8004")
    
    @property
    def database_url(self) -> str:
        """Construct database URL"""
        return f"postgresql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"
    
    class Config:
        env_file = ".env"


# Global settings instance
settings = Settings()
