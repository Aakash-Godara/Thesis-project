"""CO₂ calculator service - implements thesis formula"""

from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from sqlalchemy import text
from app.db.session import SessionLocal
from app.logging_conf import logger
from app.services.carbon_intensity import carbon_intensity
from app.observability.metrics import (
    co2_intervals_processed_total,
    co2_avoided_grams_total,
    co2_daily_summary_refreshes_total
)


class CO2CalculatorService:
    """Service for computing avoided CO₂ emissions"""
    
    async def compute_for_intervals(self, intervals: List[Dict[str, Any]]) -> int:
        """Compute avoided CO₂ for energy intervals"""
        if not intervals:
            return 0
        
        db = SessionLocal()
        try:
            computed_count = 0
            
            for interval in intervals:
                # Get carbon intensity at the start of the interval
                intensity = carbon_intensity.get_intensity(interval["ts_start"])
                
                # Compute avoided CO₂ using thesis formula:
                # Avoided CO₂ (g) = Solar Generation (kWh) × Grid Carbon Intensity (gCO₂e/kWh)
                avoided_gco2 = round(interval["energy_kwh"] * intensity)
                
                # Upsert into co2_avoided table
                query = text("""
                    INSERT INTO co2_avoided (
                        ts_start, ts_end, panel_id, energy_kwh, 
                        grid_intensity_g_per_kwh, avoided_gco2
                    )
                    VALUES (
                        :ts_start, :ts_end, :panel_id, :energy_kwh,
                        :grid_intensity_g_per_kwh, :avoided_gco2
                    )
                    ON CONFLICT (panel_id, ts_start) 
                    DO UPDATE SET
                        ts_end = EXCLUDED.ts_end,
                        energy_kwh = EXCLUDED.energy_kwh,
                        grid_intensity_g_per_kwh = EXCLUDED.grid_intensity_g_per_kwh,
                        avoided_gco2 = EXCLUDED.avoided_gco2
                """)
                
                db.execute(query, {
                    "ts_start": interval["ts_start"],
                    "ts_end": interval["ts_end"],
                    "panel_id": interval["panel_id"],
                    "energy_kwh": interval["energy_kwh"],
                    "grid_intensity_g_per_kwh": intensity,
                    "avoided_gco2": avoided_gco2
                })
                
                computed_count += 1
                co2_intervals_processed_total.inc()
                co2_avoided_grams_total.inc(avoided_gco2)
            
            db.commit()
            
            # Refresh materialized view if we computed new data
            if computed_count > 0:
                await self._refresh_daily_summary()
            
            logger.info(f"Computed CO₂ avoidance for {computed_count} intervals")
            return computed_count
            
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to compute CO₂ avoidance: {e}")
            raise
        finally:
            db.close()
    
    async def compute_range(self, start_time: datetime, end_time: datetime) -> int:
        """Compute CO₂ avoidance for a specific time range"""
        db = SessionLocal()
        try:
            # Get all energy intervals in the range
            query = text("""
                SELECT ts_start, ts_end, panel_id, energy_kwh
                FROM solar_energy_intervals
                WHERE ts_start >= :start_time
                  AND ts_end <= :end_time
                ORDER BY ts_start
            """)
            
            intervals = db.execute(query, {
                "start_time": start_time,
                "end_time": end_time
            }).fetchall()
            
            # Convert to list of dicts
            interval_list = [
                {
                    "ts_start": row.ts_start,
                    "ts_end": row.ts_end,
                    "panel_id": row.panel_id,
                    "energy_kwh": row.energy_kwh
                }
                for row in intervals
            ]
            
            return await self.compute_for_intervals(interval_list)
            
        except Exception as e:
            logger.error(f"Failed to compute CO₂ range: {e}")
            raise
        finally:
            db.close()
    
    async def _refresh_daily_summary(self):
        """Refresh the daily summary materialized view"""
        db = SessionLocal()
        try:
            # Try concurrent refresh first (PostgreSQL 9.3+)
            try:
                db.execute(text("REFRESH MATERIALIZED VIEW CONCURRENTLY co2_avoided_daily"))
                logger.info("Refreshed daily summary materialized view concurrently")
            except Exception:
                # Fallback to regular refresh
                db.execute(text("REFRESH MATERIALIZED VIEW co2_avoided_daily"))
                logger.info("Refreshed daily summary materialized view")
            
            co2_daily_summary_refreshes_total.inc()
            db.commit()
            
        except Exception as e:
            logger.error(f"Failed to refresh daily summary: {e}")
            raise
        finally:
            db.close()
    
    async def get_summary_stats(self) -> Dict[str, Any]:
        """Get CO₂ avoidance summary statistics"""
        db = SessionLocal()
        try:
            query = text("""
                WITH agg AS (
                  SELECT
                    SUM(avoided_gco2) AS total_g,
                    SUM(CASE WHEN (ts_start AT TIME ZONE 'Europe/London')::date = (now() AT TIME ZONE 'Europe/London')::date
                             THEN avoided_gco2 ELSE 0 END) AS today_g,
                    SUM(CASE WHEN (ts_start AT TIME ZONE 'Europe/London')::date >= ((now() AT TIME ZONE 'Europe/London')::date - 6)
                             THEN avoided_gco2 ELSE 0 END) AS last7d_g,
                    SUM(CASE WHEN date_trunc('month', ts_start AT TIME ZONE 'Europe/London') = date_trunc('month', now() AT TIME ZONE 'Europe/London')
                             THEN avoided_gco2 ELSE 0 END) AS mtd_g,
                    SUM(CASE WHEN date_trunc('year', ts_start AT TIME ZONE 'Europe/London') = date_trunc('year', now() AT TIME ZONE 'Europe/London')
                             THEN avoided_gco2 ELSE 0 END) AS ytd_g
                  FROM co2_avoided
                )
                SELECT
                  now() as last_updated,
                  (today_g/1000.0)       as today_kg,
                  (last7d_g/1000.0)      as last7d_kg,
                  (mtd_g/1000.0)         as mtd_kg,
                  (ytd_g/1000000.0)      as ytd_tonnes,
                  (total_g/1000000.0)    as lifetime_tonnes
                FROM agg;
            """)
            
            result = db.execute(query).fetchone()
            
            return {
                "last_updated": result.last_updated.replace(tzinfo=timezone.utc),
                "today_kg": result.today_kg or 0.0,
                "last7d_kg": result.last7d_kg or 0.0,
                "mtd_kg": result.mtd_kg or 0.0,
                "ytd_tonnes": result.ytd_tonnes or 0.0,
                "lifetime_tonnes": result.lifetime_tonnes or 0.0,
            }
            
        except Exception as e:
            logger.error(f"Failed to get summary stats: {e}")
            raise
        finally:
            db.close()


# Global service instance
co2_calc = CO2CalculatorService()
