#!/usr/bin/env python3
"""
Migration script for CO₂ module database schema
"""

import psycopg
import os
import sys
from pathlib import Path

# Database connection
DB_DSN = os.getenv("DB_DSN", "postgresql://ems_user:change_me_local_only@localhost:5432/ems")

def run_co2_migration():
    """Run the CO₂ module migration"""
    print("Running CO₂ Module Migration...")
    
    # Read the migration SQL
    migration_path = Path(__file__).parent.parent / "infra" / "migrations" / "015_co2_module.sql"
    
    try:
        with open(migration_path, 'r') as f:
            migration_sql = f.read()
    except FileNotFoundError:
        print(f"Migration file not found: {migration_path}")
        return False
    
    try:
        # Connect to database and run migration
        with psycopg.connect(DB_DSN) as conn:
            with conn.cursor() as cur:
                print("Creating CO₂ module tables...")
                cur.execute(migration_sql)
                conn.commit()
                print("CO₂ module migration completed successfully!")
                
                # Verify tables were created
                cur.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                      AND table_name IN ('carbon_intensity', 'solar_energy_intervals', 'co2_avoided')
                """)
                tables = [row[0] for row in cur.fetchall()]
                print(f"Created tables: {', '.join(tables)}")
                
                # Check if materialized view was created
                cur.execute("""
                    SELECT matviewname 
                    FROM pg_matviews 
                    WHERE matviewname = 'co2_avoided_daily'
                """)
                mv = cur.fetchone()
                if mv:
                    print(f"Created materialized view: {mv[0]}")
                
                return True
                
    except Exception as e:
        print(f"Migration failed: {e}")
        return False

if __name__ == "__main__":
    success = run_co2_migration()
    sys.exit(0 if success else 1)



