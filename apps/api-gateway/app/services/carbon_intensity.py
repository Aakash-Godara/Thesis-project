"""Carbon intensity fetcher service"""

import asyncio
import httpx
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy import text
from app.db.session import SessionLocal
from app.config import settings
from app.logging_conf import logger
from app.observability.metrics import (
    co2_intensity_records_upserted_total,
    carbon_intensity_fallback_used_total
)


class CarbonIntensityService:
    """Service for fetching and managing carbon intensity data"""
    
    def __init__(self):
        self.api_base = settings.carbon_api_base
        self.region = settings.carbon_region
        self.fallback_intensity = settings.carbon_fallback_g_per_kwh
    
    async def fetch_intensity_window(self, start_time: datetime, end_time: datetime) -> List[Dict[str, Any]]:
        """Fetch carbon intensity data for a time window"""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                # Fetch intensity data from GB API
                url = f"{self.api_base}/intensity/{start_time.isoformat()}/{end_time.isoformat()}"
                response = await client.get(url)
                response.raise_for_status()
                
                data = response.json()
                intensities = []
                
                for item in data.get("data", []):
                    intensities.append({
                        "ts": datetime.fromisoformat(item["from"].replace("Z", "+00:00")),
                        "region": self.region,
                        "gco2_per_kwh": item["intensity"]["actual"] or item["intensity"]["forecast"],
                        "source": "NG-ESO"
                    })
                
                logger.info(f"Fetched {len(intensities)} intensity records from {start_time} to {end_time}")
                return intensities
                
        except Exception as e:
            logger.error(f"Failed to fetch carbon intensity: {e}")
            # Return fallback data
            return self._generate_fallback_data(start_time, end_time)
    
    def _generate_fallback_data(self, start_time: datetime, end_time: datetime) -> List[Dict[str, Any]]:
        """Generate fallback intensity data"""
        intensities = []
        current = start_time
        
        while current < end_time:
            intensities.append({
                "ts": current,
                "region": self.region,
                "gco2_per_kwh": self.fallback_intensity,
                "source": "FALLBACK"
            })
            current += timedelta(minutes=30)
        
        logger.warning(f"Using fallback intensity data: {len(intensities)} records")
        return intensities
    
    async def upsert_intensity_data(self, intensities: List[Dict[str, Any]]) -> int:
        """Upsert intensity data into database"""
        if not intensities:
            return 0
        
        db = SessionLocal()
        try:
            upserted_count = 0
            
            for intensity in intensities:
                # Upsert with conflict resolution
                query = text("""
                    INSERT INTO carbon_intensity (ts, region, gco2_per_kwh, source, updated_at)
                    VALUES (:ts, :region, :gco2_per_kwh, :source, :updated_at)
                    ON CONFLICT (ts, region) 
                    DO UPDATE SET 
                        gco2_per_kwh = EXCLUDED.gco2_per_kwh,
                        source = EXCLUDED.source,
                        updated_at = EXCLUDED.updated_at
                """)
                
                db.execute(query, {
                    "ts": intensity["ts"],
                    "region": intensity["region"],
                    "gco2_per_kwh": intensity["gco2_per_kwh"],
                    "source": intensity["source"],
                    "updated_at": datetime.now(timezone.utc)
                })
                upserted_count += 1
            
            db.commit()
            logger.info(f"Upserted {upserted_count} intensity records")
            co2_intensity_records_upserted_total.inc(upserted_count)
            return upserted_count
            
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to upsert intensity data: {e}")
            raise
        finally:
            db.close()
    
    async def backfill_recent_window(self, minutes: int = 120) -> int:
        """Backfill recent carbon intensity window"""
        now = datetime.now(timezone.utc)
        start_time = now - timedelta(minutes=minutes)
        end_time = now + timedelta(minutes=60)  # Include some future data
        
        intensities = await self.fetch_intensity_window(start_time, end_time)
        return await self.upsert_intensity_data(intensities)
    
    async def backfill_range(self, start_time: datetime, end_time: datetime) -> int:
        """Backfill carbon intensity for a specific range"""
        intensities = await self.fetch_intensity_window(start_time, end_time)
        return await self.upsert_intensity_data(intensities)
    
    def get_intensity(self, ts: datetime) -> int:
        """Get carbon intensity for a specific timestamp"""
        db = SessionLocal()
        try:
            # Look for exact or nearest entry within ±30 minutes
            query = text("""
                SELECT gco2_per_kwh
                FROM carbon_intensity
                WHERE region = :region
                  AND ts BETWEEN :ts_start AND :ts_end
                ORDER BY ABS(EXTRACT(EPOCH FROM (ts - :ts)))
                LIMIT 1
            """)
            
            ts_start = ts - timedelta(minutes=30)
            ts_end = ts + timedelta(minutes=30)
            
            result = db.execute(query, {
                "region": self.region,
                "ts": ts,
                "ts_start": ts_start,
                "ts_end": ts_end
            }).fetchone()
            
            if result:
                return result[0]
            else:
                logger.warning(f"No intensity data found for {ts}, using fallback")
                carbon_intensity_fallback_used_total.inc()
                return self.fallback_intensity
                
        except Exception as e:
            logger.error(f"Failed to get intensity for {ts}: {e}")
            return self.fallback_intensity
        finally:
            db.close()


# Global service instance
carbon_intensity = CarbonIntensityService()
