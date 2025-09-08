#!/usr/bin/env python3
"""
Database Migration Script for EMS Forecast Tables
Runs the SQL migration to create forecast_models and forecasts tables
"""

import psycopg
import os
import sys

# Database connection
DB_DSN = os.getenv("DB_DSN", "postgresql://ems_user:change_me_local_only@localhost:5432/ems")

def run_migration():
    """Run the forecast tables migration"""
    print("Running EMS Forecast Migration...")
    
    # Read the migration SQL
    migration_path = "apps/api-gateway/sql/20250904_forecast_models.sql"
    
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
                print("Creating forecast_models table...")
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS forecast_models (
                        panel_id TEXT NOT NULL,
                        version TEXT NOT NULL,
                        window_days INT,
                        smape DOUBLE PRECISION,
                        mae DOUBLE PRECISION,
                        rmse DOUBLE PRECISION,
                        is_active BOOLEAN DEFAULT false,
                        created_at TIMESTAMPTZ DEFAULT now(),
                        PRIMARY KEY (panel_id, version)
                    );
                """)
                
                print("Creating forecasts table...")
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS forecasts (
                        panel_id TEXT NOT NULL,
                        ts TIMESTAMPTZ NOT NULL,
                        value_kw DOUBLE PRECISION NOT NULL,
                        model_version TEXT NOT NULL,
                        created_at TIMESTAMPTZ DEFAULT now(),
                        PRIMARY KEY (panel_id, ts)
                    );
                """)
                
                print("Creating indexes...")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_forecast_models_panel_active ON forecast_models(panel_id, is_active);")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_forecasts_panel_ts ON forecasts(panel_id, ts);")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_forecasts_created_at ON forecasts(created_at);")
                
                print("Inserting sample data...")
                cur.execute("""
                    INSERT INTO forecast_models (panel_id, version, window_days, smape, mae, rmse, is_active) 
                    VALUES 
                        ('A', 'nhits_A_202501041200.pth.tar', 21, 12.5, 0.8, 1.2, true),
                        ('B', 'nhits_B_202501041200.pth.tar', 21, 15.2, 1.1, 1.5, true)
                    ON CONFLICT (panel_id, version) DO NOTHING;
                """)
                
                conn.commit()
                print("Migration completed successfully!")
                
                # Verify tables were created
                cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name IN ('forecast_models', 'forecasts');")
                tables = [row[0] for row in cur.fetchall()]
                print(f"Created tables: {', '.join(tables)}")
                
                # Show sample data
                cur.execute("SELECT panel_id, version, smape, is_active FROM forecast_models;")
                models = cur.fetchall()
                print(f"Sample models: {len(models)} models found")
                for model in models:
                    print(f"   - Panel {model[0]}: {model[1]} (SMAPE: {model[2]}%, Active: {model[3]})")
                
                return True
                
    except Exception as e:
        print(f"Migration failed: {e}")
        return False

if __name__ == "__main__":
    success = run_migration()
    sys.exit(0 if success else 1)


