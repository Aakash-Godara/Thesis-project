# Energy Management System (EMS) - MSc Thesis Project

A comprehensive Energy Management System built with microservices architecture, featuring real-time data processing, machine learning forecasting, and an interactive dashboard.

## 🏗️ Architecture

The system consists of several microservices:

- **API Gateway**: FastAPI-based service that orchestrates all other services
- **Timeseries Database**: SQLite-based database for storing time-series data
- **React Dashboard**: Modern web interface for monitoring and visualization
- **Data Processing**: Automated data ingestion and processing pipelines
- **ML Forecasting**: NHITS-based time series forecasting models

## 🚀 Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.9+
- Node.js 18+

### Running the System

1. **Clone the repository**
   ```bash
   git clone https://github.com/Aakash-Godara/Thesis-project.git
   cd Thesis-project
   ```

2. **Set up environment**
   ```bash
   cp apps/api-gateway/env.example .env
   ```

3. **Start all services**
   ```bash
   docker compose -f infra/docker-compose.yml up -d --build
   ```

4. **Access the dashboard**
   - Dashboard: http://localhost:3000
   - API Gateway: http://localhost:8000
   - API Documentation: http://localhost:8000/docs

## 📊 Features

### Dashboard
- **Real-time Monitoring**: Live power generation data
- **24-Hour Forecasting**: ML-powered predictions using NHITS
- **Interactive Plots**: Data visualization and analysis
- **Multi-panel Support**: Monitor individual panels or combined data

### Data Processing
- **Automated Ingestion**: CSV data processing pipeline
- **Time-series Storage**: Efficient storage and retrieval
- **Data Validation**: Quality checks and error handling

### Machine Learning
- **NHITS Forecasting**: State-of-the-art time series prediction
- **Multi-frequency Support**: 6-hour, daily, and hourly forecasts
- **Model Training**: Automated retraining capabilities

## 🛠️ Development

### Project Structure
```
ems/
├── apps/
│   └── api-gateway/          # FastAPI gateway service
├── ems-dashboard/            # React dashboard
├── timeseries-db/           # Database service
├── scripts/                 # Data processing scripts
├── data/                    # Data files and artifacts
├── infra/                   # Docker configurations
└── tests/                   # Test suites
```

### API Endpoints

#### Data Endpoints
- `GET /api/v1/data/files` - List available data files
- `GET /api/v1/data/panel/latest` - Latest panel data
- `GET /api/v1/data/panel/history` - Historical panel data

#### Forecasting Endpoints
- `GET /api/v1/forecast/latest` - Latest forecast results
- `POST /api/v1/forecast/train` - Trigger model training

#### Visualization Endpoints
- `GET /api/v1/plots-available` - List available plots
- `GET /api/v1/plots/image/{plot_type}` - Get plot images

### Running Tests
```bash
# Unit tests
python -m pytest tests/unit/

# Integration tests
python -m pytest tests/integration/

# End-to-end tests
python -m pytest tests/e2e/
```

## 📈 Performance

- **Real-time Updates**: 30-second refresh cycles
- **Scalable Architecture**: Microservices design
- **Efficient Storage**: Optimized time-series database
- **Fast Forecasting**: GPU-accelerated ML models

## 🔧 Configuration

### Environment Variables
- `DATABASE_URL`: Database connection string
- `API_HOST`: API Gateway host
- `API_PORT`: API Gateway port
- `DASHBOARD_PORT`: Dashboard port

### Docker Services
- `api-gateway`: Port 8000
- `ems-dashboard`: Port 3000
- `timeseries-db`: Internal service

## 📚 Documentation

- [API Documentation](http://localhost:8000/docs) - Interactive API docs
- [Data Contracts](docs/data-contracts/) - Data schema definitions
- [Architecture Guide](docs/) - System design documentation

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📄 License

This project is part of an MSc thesis project. All rights reserved.

## 👨‍💻 Author

**Aakash Godara**
- GitHub: [@Aakash-Godara](https://github.com/Aakash-Godara)
- Thesis Project: Energy Management System

## 🙏 Acknowledgments

- Darts library for time series forecasting
- FastAPI for the API framework
- React for the dashboard interface
- Docker for containerization