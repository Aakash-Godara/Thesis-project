"""Prometheus metrics for CO₂ module"""

from prometheus_client import Counter, Histogram, Gauge, start_http_server
import time
from functools import wraps


# CO₂ Pipeline Metrics
co2_pipeline_runs_total = Counter(
    'co2_pipeline_runs_total',
    'Total number of CO₂ pipeline runs',
    ['status']  # success, error
)

co2_pipeline_duration_seconds = Histogram(
    'co2_pipeline_duration_seconds',
    'Duration of CO₂ pipeline runs in seconds',
    buckets=[1, 5, 10, 30, 60, 120, 300, 600]
)

co2_intervals_processed_total = Counter(
    'co2_intervals_processed_total',
    'Total number of energy intervals processed for CO₂ calculation'
)

co2_intensity_records_upserted_total = Counter(
    'co2_intensity_records_upserted_total',
    'Total number of carbon intensity records upserted'
)

co2_avoided_grams_total = Counter(
    'co2_avoided_grams_total',
    'Total CO₂ avoided in grams'
)

# API Metrics
carbon_api_requests_total = Counter(
    'carbon_api_requests_total',
    'Total number of carbon API requests',
    ['endpoint', 'status']  # summary, error
)

carbon_api_duration_seconds = Histogram(
    'carbon_api_duration_seconds',
    'Duration of carbon API requests in seconds',
    ['endpoint']
)

# System Metrics
carbon_intensity_fallback_used_total = Counter(
    'carbon_intensity_fallback_used_total',
    'Total number of times fallback carbon intensity was used'
)

co2_daily_summary_refreshes_total = Counter(
    'co2_daily_summary_refreshes_total',
    'Total number of daily summary materialized view refreshes'
)

# Anomaly Detection Metrics
anomaly_detection_runs_total = Counter(
    'anomaly_detection_runs_total',
    'Total number of anomaly detection runs',
    ['status']  # success, error
)

anomaly_detection_duration_seconds = Histogram(
    'anomaly_detection_duration_seconds',
    'Duration of anomaly detection runs in seconds',
    buckets=[1, 5, 10, 30, 60, 120, 300]
)

anomaly_points_processed_total = Counter(
    'anomaly_points_processed_total',
    'Total number of anomaly points processed',
    ['panel', 'method']  # Power_Load_A, Power_Load_B, zscore, residual_z, etc.
)

anomaly_points_written_total = Counter(
    'anomaly_points_written_total',
    'Total number of anomaly points written to database',
    ['panel', 'method']
)

anomaly_requests_total = Counter(
    'anomaly_requests_total',
    'Total number of anomaly API requests',
    ['panel']  # A, B
)

anomaly_plot_requests_total = Counter(
    'anomaly_plot_requests_total',
    'Total number of anomaly plot requests',
    ['panel']  # A, B
)

# Optimization Metrics
optimization_requests_total = Counter(
    'optimization_requests_total',
    'Total number of optimization requests',
    ['objective']  # cost, carbon, weighted
)

optimization_duration_seconds = Histogram(
    'optimization_duration_seconds',
    'Duration of optimization runs in seconds',
    ['objective'],
    buckets=[1, 5, 10, 30, 60, 120, 300]
)

optimization_cost_savings_gbp = Histogram(
    'optimization_cost_savings_gbp',
    'Cost savings achieved by optimization',
    ['objective'],
    buckets=[0, 1, 5, 10, 20, 50, 100]
)

optimization_co2_savings_kg = Histogram(
    'optimization_co2_savings_kg',
    'CO₂ savings achieved by optimization',
    ['objective'],
    buckets=[0, 0.1, 0.5, 1, 2, 5, 10]
)


def track_pipeline_run(func):
    """Decorator to track CO₂ pipeline metrics"""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = await func(*args, **kwargs)
            co2_pipeline_runs_total.labels(status='success').inc()
            return result
        except Exception as e:
            co2_pipeline_runs_total.labels(status='error').inc()
            raise
        finally:
            duration = time.time() - start_time
            co2_pipeline_duration_seconds.observe(duration)
    
    return wrapper


def track_api_request(endpoint: str):
    """Decorator to track API request metrics"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = await func(*args, **kwargs)
                carbon_api_requests_total.labels(endpoint=endpoint, status='success').inc()
                return result
            except Exception as e:
                carbon_api_requests_total.labels(endpoint=endpoint, status='error').inc()
                raise
            finally:
                duration = time.time() - start_time
                carbon_api_duration_seconds.labels(endpoint=endpoint).observe(duration)
        
        return wrapper
    return decorator


def start_metrics_server(port: int = 8001):
    """Start Prometheus metrics server"""
    start_http_server(port)
    print(f"Prometheus metrics server started on port {port}")
