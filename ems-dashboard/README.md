# IEME Dashboard

A polished single-page React dashboard for the Intelligent Energy Management System (IEME), featuring real-time monitoring of forecasting, CO₂ tracking, anomaly detection, and optimization.

## Features

- **Real-time KPIs**: PV generation, CO₂ avoided, self-consumption, grid import, and cost savings
- **Forecasting**: NHITS-based 24-hour power forecasts with A/B panel selection
- **CO₂ Tracking**: Daily avoided emissions with 30-day history
- **Anomaly Detection**: Visual anomaly plots with actual vs forecast comparison
- **Optimization**: Interactive schedule visualization with device control
- **Timezone Support**: UTC data with Europe/London display
- **Responsive Design**: Clean, professional layout with shadcn/ui components

## Tech Stack

- **Vite** + **React** + **TypeScript**
- **Tailwind CSS** + **shadcn/ui** for styling
- **Recharts** for data visualization
- **React Query** for data fetching and caching
- **dayjs** for timezone handling

## Quick Start

```bash
# Install dependencies
npm install

# Start development server
npm run dev

# Build for production
npm run build
```

## Environment Variables

Create a `.env` file:

```env
VITE_API_URL=http://localhost:8000
```

## API Endpoints

The dashboard expects these API endpoints:

- `GET /api/v1/forecast/latest` - Latest NHITS forecast
- `GET /api/v1/generation/history` - Historical generation data
- `GET /api/v1/generation/latest` - Current generation
- `GET /api/v1/carbon/summary` - CO₂ avoidance summary
- `GET /api/v1/anomalies` - Anomaly detection results
- `GET /api/v1/optimize/plan` - Latest optimization plan
- `POST /api/v1/optimize/next24` - Trigger optimization

## Mock Data

The dashboard includes comprehensive mock data generators for development. Set `useMock: false` in `src/lib/api.ts` to use real APIs.

## Components

- **KpiCard**: Displays metrics with optional sparklines
- **TsLine**: Generic time series line chart with timezone support
- **ForecastCard**: NHITS forecast visualization
- **AnomalyPlot**: Actual vs forecast with anomaly markers
- **PlanChart**: Optimization schedule with device states

## Development

The dashboard is designed to be fast to build and easy to extend:

- Clean component architecture
- Type-safe API layer
- Responsive design patterns
- Comprehensive error handling
- Loading and empty states