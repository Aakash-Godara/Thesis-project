"""CLI tool for anomaly detection testing"""

import asyncio
import argparse
from datetime import datetime, timedelta, timezone
from app.db.session import get_db_sync
from app.services import anomaly
from app.logging_conf import logger


async def main():
    parser = argparse.ArgumentParser(description="Anomaly Detection CLI")
    parser.add_argument("--panel", default="A", choices=["A", "B"], help="Panel ID (A or B)")
    parser.add_argument("--hours", type=int, default=72, help="Time window in hours")
    parser.add_argument("--method", choices=["auto", "zscore", "residual"], default="auto", 
                       help="Detection method")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    
    args = parser.parse_args()
    
    panel_id = f"Power_Load_{args.panel}"
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=args.hours)
    
    if args.verbose:
        print(f"Running anomaly detection for panel {panel_id}")
        print(f"Time window: {start} to {end}")
        print(f"Method: {args.method}")
    
    try:
        with get_db_sync() as db:
            points_written = await anomaly.detect_and_persist(db, panel_id=panel_id, start=start, end=end)
            
            if args.verbose:
                print(f"Successfully processed {points_written} points")
                
                # Get summary
                summary = anomaly.get_anomaly_summary(db, panel_id, args.hours, 10)
                print(f"Anomalies found: {summary['total_recent']}")
                print(f"Today: {summary['today_count']}")
                print(f"Last 7d: {summary['last7d_count']}")
                
                if summary['points']:
                    print("\nRecent anomalies:")
                    for point in summary['points'][:5]:
                        print(f"  {point['ts']}: {point['score']:.2f}σ ({point['method']}) - {point['reason']}")
            else:
                print(f"OK - {points_written} points processed")
                
    except Exception as e:
        logger.error(f"CLI error: {e}")
        print(f"Error: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)



