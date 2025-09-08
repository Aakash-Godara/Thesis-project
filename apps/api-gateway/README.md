# EMS API Gateway with Integrated CO₂ Module

This is the main API gateway for the Energy Management System with an integrated CO₂ avoidance calculation module.

## Features

- **CO₂ Avoidance Calculation**: Implements the thesis formula: `Avoided CO₂ (g) = Solar Generation (kWh) × Grid Carbon Intensity (gCO₂e/kWh)`
- **Real-time Carbon Intensity**: Fetches GB grid carbon intensity from National Grid ESO API
- **Energy Aggregation**: Computes solar energy intervals from panel power data using trapezoidal integration
- **Background Processing**: Automated pipeline runs every 5 minutes to process new data
- **Dashboard Integration**: Real-time CO₂ avoidance tile for the web dashboard
- **Observability**: Prometheus metrics and structured logging

## Architecture

### Database Schema

- `carbon_intensity`: Time-series carbon intensity data from GB grid
- `solar_energy_intervals`: Computed energy intervals from panel power data
- `co2_avoided`: Calculated CO₂ avoidance per interval
- `co2_avoided_daily`: Materialized view for fast daily summaries

### Services

- `carbon_intensity.py`: Fetches and manages carbon intensity data
- `solar_energy.py`: Computes energy intervals from panel power data
- `co2_calc.py`: Calculates avoided CO₂ emissions

### API Endpoints

- `GET /api/v1/carbon/summary`: Returns CO₂ avoidance summary statistics

## Configuration

Environment variables:

```bash
# Database
DB_HOST=localhost
DB_PORT=5432
DB_NAME=ems
DB_USER=ems_user
DB_PASSWORD=change_me_local_only

# Carbon intensity API
CARBON_API_BASE=https://api.carbonintensity.org.uk
CARBON_REGION=GB
CARBON_POLL_MINS=5
CARBON_FALLBACK_G_PER_KWH=200

# Timezone
TZ_DEFAULT=Europe/London
```

## Usage

### Running the API Gateway

```bash
# Install dependencies
pip install -r requirements.txt

# Run the application
python main.py
```

### Database Migration

```bash
# Run the CO₂ module migration
python scripts/migrate_co2_module.py
```

### Backfill Historical Data

```bash
# Backfill CO₂ data for a specific period
make co2-backfill START=2025-06-01T00:00:00Z END=2025-09-01T00:00:00Z
```

### Docker Deployment

```bash
# Build and run with Docker Compose
docker compose -f infra/docker-compose.yml up -d --build
```

## Monitoring

- **Prometheus Metrics**: Available at `http://localhost:8001/metrics`
- **API Documentation**: Available at `http://localhost:8000/docs`
- **Health Check**: `GET /health`

## Testing

```bash
# Run unit tests
pytest tests/unit/test_co2_formula.py

# Run integration tests
pytest tests/integration/test_co2_integration.py
```

## CO₂ Calculation Formula

The module implements the exact thesis formula:

```
Avoided CO₂ (g) = Solar Generation (kWh) × Grid Carbon Intensity (gCO₂e/kWh)
```

- Solar generation is computed using trapezoidal integration of panel power data
- Grid carbon intensity is fetched from the GB National Grid ESO API
- Results are stored in grams and presented as kg/t in the UI
- Fallback intensity (200 g/kWh) is used when API is unavailable



