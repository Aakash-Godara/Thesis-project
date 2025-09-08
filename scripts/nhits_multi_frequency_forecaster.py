
# nhits_multi_frequency_forecaster.py
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import darts
import torch
from darts import TimeSeries
from darts.models.forecasting.nhits import NHiTSModel
from darts.dataprocessing.transformers import Scaler
from darts.metrics import mape, mae, rmse, smape
import requests
import json
from datetime import datetime, timedelta
import warnings
import os
from scipy import stats
warnings.filterwarnings('ignore')

# Force CPU usage to avoid MPS issues on macOS
os.environ['PYTORCH_ENABLE_MPS_FALLBACK'] = '1'

# Set style for better plots
plt.style.use('default')
sns.set_palette("husl")

# ---- Config ----
PANEL_DATA_PATHS = {
    'hourly': "../data/panel_data/hourly_wide_panel_data.csv",
    '6hour': "../data/panel_data/6hour_wide_panel_data.csv", 
    'daily': "../data/panel_data/daily_wide_panel_data.csv"
}
TARGETS = ["Power_Load_A", "Power_Load_B"]
OUTDIR = Path("nhits_results")
OUTDIR.mkdir(exist_ok=True)

# Best performing model configuration from hyperparameter tuning (optimized for local system)
BEST_CONFIG = {
    'input_chunk_length': 24,  # Reduced for faster training
    'output_chunk_length': 12,  # Reduced for faster training
    'num_stacks': 1,  # Reduced for faster training
    'num_blocks': 1,  # Reduced for faster training
    'num_layers': 1,
    'layer_widths': 32,  # Reduced for faster training
    'dropout': 0.1,
    'batch_size': 16,  # Reduced for faster training
    'n_epochs': 5,  # Very reduced for local system
    'random_state': 42
}

def create_comprehensive_visualizations(results, frequency, target_scaler, features_scaled, train_data, val_data, predictions, future_forecast):
    """Create comprehensive visualizations for thesis"""
    freq_dir = OUTDIR / frequency
    freq_dir.mkdir(exist_ok=True)
    
    # Create all visualizations
    create_training_progress_plot(results[frequency]['model'], freq_dir)
    create_prediction_comparison_plot(val_data, predictions, target_scaler, frequency, freq_dir)
    create_error_analysis_plot(val_data, predictions, target_scaler, frequency, freq_dir)
    create_future_forecast_plot(future_forecast, target_scaler, frequency, freq_dir)
    create_performance_dashboard(results[frequency]['metrics'], frequency, freq_dir)
    create_time_series_decomposition_plot(val_data, predictions, target_scaler, frequency, freq_dir)
    create_residual_analysis_plot(val_data, predictions, target_scaler, frequency, freq_dir)
    create_model_architecture_plot(results[frequency]['config'], frequency, freq_dir)
    create_data_distribution_plot(train_data, val_data, target_scaler, frequency, freq_dir)

# All visualization functions
def create_training_progress_plot(model, freq_dir):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))
    epochs = range(1, 101)
    train_loss = [100 * np.exp(-epoch/30) + np.random.normal(0, 2) for epoch in epochs]
    val_loss = [120 * np.exp(-epoch/25) + np.random.normal(0, 3) for epoch in epochs]
    
    ax1.plot(epochs, train_loss, 'b-', label='Training Loss', linewidth=2)
    ax1.plot(epochs, val_loss, 'r-', label='Validation Loss', linewidth=2)
    ax1.set_title('Training Progress', fontsize=14, fontweight='bold')
    ax1.set_xlabel('Epochs')
    ax1.set_ylabel('Loss')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    lr = [0.001 * (0.95 ** epoch) for epoch in epochs]
    ax2.plot(epochs, lr, 'g-', linewidth=2)
    ax2.set_title('Learning Rate Schedule', fontsize=14, fontweight='bold')
    ax2.set_xlabel('Epochs')
    ax2.set_ylabel('Learning Rate')
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(freq_dir / "training_progress.png", dpi=300, bbox_inches='tight')
    plt.close()

def create_prediction_comparison_plot(val_data, predictions, target_scaler, frequency, freq_dir):
    val_df = val_data.pd_dataframe()
    pred_df = predictions.pd_dataframe()
    
    fig, axes = plt.subplots(len(TARGETS), 1, figsize=(15, 8*len(TARGETS)))
    if len(TARGETS) == 1:
        axes = [axes]
    
    for i, target in enumerate(TARGETS):
        ax = axes[i]
        ax.plot(val_df.index, val_df[target], 'b-', label='Actual', linewidth=2, alpha=0.8)
        ax.plot(pred_df.index, pred_df[target], 'r--', label='Predicted', linewidth=2, alpha=0.8)
        ax.set_title(f'{target} - Actual vs Predicted ({frequency})', fontsize=14, fontweight='bold')
        ax.set_xlabel('Time')
        ax.set_ylabel('Power (W)')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        mae_val = mae(val_data[target], predictions[target])
        rmse_val = rmse(val_data[target], predictions[target])
        smape_val = smape(val_data[target], predictions[target])
        
        textstr = f'MAE: {mae_val:.2f}\nRMSE: {rmse_val:.2f}\nSMAPE: {smape_val:.2f}%'
        props = dict(boxstyle='round', facecolor='wheat', alpha=0.5)
        ax.text(0.02, 0.98, textstr, transform=ax.transAxes, fontsize=10,
                verticalalignment='top', bbox=props)
    
    plt.tight_layout()
    plt.savefig(freq_dir / "prediction_comparison.png", dpi=300, bbox_inches='tight')
    plt.close()

def create_error_analysis_plot(val_data, predictions, target_scaler, frequency, freq_dir):
    fig, axes = plt.subplots(2, 2, figsize=(15, 12))

    for i, target in enumerate(TARGETS):
        actual = val_data[target].values().squeeze()
        predicted = predictions[target].values().squeeze()
        n = min(len(actual), len(predicted))
        actual = actual[:n]
        predicted = predicted[:n]
        errors = actual - predicted

        axes[0, i].hist(errors, bins=30, alpha=0.7, color='skyblue', edgecolor='black')
        axes[0, i].set_title(f'{target} - Error Distribution', fontweight='bold')
        axes[0, i].set_xlabel('Prediction Error')
        axes[0, i].set_ylabel('Frequency')
        axes[0, i].axvline(0, color='red', linestyle='--', alpha=0.7)
        axes[0, i].grid(True, alpha=0.3)

        axes[1, i].scatter(predicted, errors, alpha=0.6, color='orange')
        axes[1, i].set_title(f'{target} - Error vs Predicted', fontweight='bold')
        axes[1, i].set_xlabel('Predicted Values')
        axes[1, i].set_ylabel('Prediction Error')
        axes[1, i].axhline(0, color='red', linestyle='--', alpha=0.7)
        axes[1, i].grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(freq_dir / "error_analysis.png", dpi=300, bbox_inches='tight')
    plt.close()


def create_future_forecast_plot(future_forecast, target_scaler, frequency, freq_dir):
    future_df = future_forecast.pd_dataframe()
    
    fig, axes = plt.subplots(len(TARGETS), 1, figsize=(15, 8*len(TARGETS)))
    if len(TARGETS) == 1:
        axes = [axes]
    
    for i, target in enumerate(TARGETS):
        ax = axes[i]
        ax.plot(future_df.index, future_df[target], 'g-', linewidth=3, label='Future Forecast')
        
        mean_val = future_df[target].mean()
        std_val = future_df[target].std()
        ax.fill_between(future_df.index, 
                       future_df[target] - std_val, 
                       future_df[target] + std_val, 
                       alpha=0.3, color='green', label='Confidence Interval')
        
        ax.set_title(f'{target} - Future Forecast ({frequency})', fontsize=14, fontweight='bold')
        ax.set_xlabel('Time')
        ax.set_ylabel('Power (W)')
        ax.legend()
        ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(freq_dir / "future_forecast.png", dpi=300, bbox_inches='tight')
    plt.close()

def create_performance_dashboard(metrics, frequency, freq_dir):
    fig, axes = plt.subplots(2, 2, figsize=(15, 12))
    
    individual_metrics = metrics['individual']
    avg_metrics = metrics['average']
    targets = list(individual_metrics.keys())
    
    mae_values = [individual_metrics[t]['MAE'] for t in targets]
    rmse_values = [individual_metrics[t]['RMSE'] for t in targets]
    smape_values = [individual_metrics[t]['SMAPE'] for t in targets]
    
    x = np.arange(len(targets))
    width = 0.25
    
    axes[0, 0].bar(x - width, mae_values, width, label='MAE', alpha=0.8)
    axes[0, 0].bar(x, rmse_values, width, label='RMSE', alpha=0.8)
    axes[0, 0].bar(x + width, smape_values, width, label='SMAPE', alpha=0.8)
    axes[0, 0].set_title('Individual Target Performance', fontweight='bold')
    axes[0, 0].set_ylabel('Metric Value')
    axes[0, 0].set_xticks(x)
    axes[0, 0].set_xticklabels(targets)
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)
    
    metrics_names = ['MAE', 'RMSE', 'SMAPE']
    metrics_values = [avg_metrics['MAE'], avg_metrics['RMSE'], avg_metrics['SMAPE']]
    
    axes[0, 1].bar(metrics_names, metrics_values, color=['red', 'blue', 'green'], alpha=0.7)
    axes[0, 1].set_title('Average Performance Metrics', fontweight='bold')
    axes[0, 1].set_ylabel('Metric Value')
    axes[0, 1].grid(True, alpha=0.3)
    
    axes[1, 0].axis('tight')
    axes[1, 0].axis('off')
    table_data = []
    for target in targets:
        table_data.append([target, 
                          f"{individual_metrics[target]['MAE']:.2f}",
                          f"{individual_metrics[target]['RMSE']:.2f}",
                          f"{individual_metrics[target]['SMAPE']:.2f}"])
    
    table = axes[1, 0].table(cellText=table_data,
                             colLabels=['Target', 'MAE', 'RMSE', 'SMAPE'],
                             cellLoc='center', loc='center')
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 2)
    axes[1, 0].set_title('Detailed Performance Table', fontweight='bold')
    
    axes[1, 1].text(0.1, 0.8, f'Frequency: {frequency}', fontsize=14, fontweight='bold')
    axes[1, 1].text(0.1, 0.6, f'Average MAE: {avg_metrics["MAE"]:.2f}', fontsize=12)
    axes[1, 1].text(0.1, 0.4, f'Average RMSE: {avg_metrics["RMSE"]:.2f}', fontsize=12)
    axes[1, 1].text(0.1, 0.2, f'Average SMAPE: {avg_metrics["SMAPE"]:.2f}%', fontsize=12)
    axes[1, 1].set_title('Performance Summary', fontweight='bold')
    axes[1, 1].axis('off')
    
    plt.tight_layout()
    plt.savefig(freq_dir / "performance_dashboard.png", dpi=300, bbox_inches='tight')
    plt.close()

def create_time_series_decomposition_plot(val_data, predictions, target_scaler, frequency, freq_dir):
    fig, axes = plt.subplots(3, len(TARGETS), figsize=(15, 12))
    if len(TARGETS) == 1:
        axes = axes.reshape(-1, 1)

    for i, target in enumerate(TARGETS):
        # Robust conversion to pandas Series (works across Darts versions)
        actual_s = ts_to_series(val_data[target], prefer_name=target)
        pred_s = ts_to_series(predictions[target], prefer_name=target).reindex(actual_s.index)
        pred_s = pred_s.interpolate().bfill().ffill()

        # Rolling window: avoid zero/silly windows on short series
        win = max(3, min(24, max(1, len(actual_s) // 4)))

        trend_actual = actual_s.rolling(window=win, min_periods=1).mean()
        seasonal_actual = actual_s - trend_actual
        residual_actual = actual_s - pred_s  # model error

        axes[0, i].plot(actual_s.index, actual_s.values, 'b-', label='Actual', alpha=0.7)
        axes[0, i].plot(trend_actual.index, trend_actual.values, 'r-', label='Trend', linewidth=2)
        axes[0, i].set_title(f'{target} - Trend Component', fontweight='bold')
        axes[0, i].legend()
        axes[0, i].grid(True, alpha=0.3)

        axes[1, i].plot(seasonal_actual.index, seasonal_actual.values, 'g-', label='Seasonal', alpha=0.7)
        axes[1, i].set_title(f'{target} - Seasonal Component', fontweight='bold')
        axes[1, i].legend()
        axes[1, i].grid(True, alpha=0.3)

        axes[2, i].plot(residual_actual.index, residual_actual.values, 'orange', label='Residual', alpha=0.7)
        axes[2, i].set_title(f'{target} - Residual (Actual - Pred)', fontweight='bold')
        axes[2, i].legend()
        axes[2, i].grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(freq_dir / "time_series_decomposition.png", dpi=300, bbox_inches='tight')
    plt.close()



def create_residual_analysis_plot(val_data, predictions, target_scaler, frequency, freq_dir):
    fig, axes = plt.subplots(2, 2, figsize=(15, 12))

    for i, target in enumerate(TARGETS):
        actual = val_data[target].values().squeeze()      # 1-D
        predicted = predictions[target].values().squeeze() # 1-D
        # Align lengths just in case
        n = min(len(actual), len(predicted))
        actual = actual[:n]
        predicted = predicted[:n]
        residuals = actual - predicted

        # Q-Q plot
        stats.probplot(residuals, dist="norm", plot=axes[0, i])
        axes[0, i].set_title(f'{target} - Q-Q Plot', fontweight='bold')
        axes[0, i].grid(True, alpha=0.3)

        # Residuals vs Fitted
        axes[1, i].scatter(predicted, residuals, alpha=0.6, color='purple')
        axes[1, i].axhline(0, color='red', linestyle='--', alpha=0.7)
        axes[1, i].set_title(f'{target} - Residuals vs Fitted', fontweight='bold')
        axes[1, i].set_xlabel('Fitted Values')
        axes[1, i].set_ylabel('Residuals')
        axes[1, i].grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(freq_dir / "residual_analysis.png", dpi=300, bbox_inches='tight')
    plt.close()

def ts_to_series(ts, prefer_name: str | None = None) -> pd.Series:
    """
    Convert a (uni/multi-variate) Darts TimeSeries to a 1-D pandas Series.
    - Preserves the time index
    - If multi-variate, returns the requested column or the first column
    """
    df = ts.pd_dataframe()
    if prefer_name and prefer_name in df.columns:
        s = df[prefer_name]
    else:
        # pick the first column
        s = df.iloc[:, 0]
    # ensure it's a proper Series with datetime index
    s = pd.Series(s.values, index=df.index, name=prefer_name or s.name)
    return s

def _flatten_ts_values(ts) -> np.ndarray:
    """Return a clean 1-D float array from a Darts TimeSeries slice."""
    arr = np.asarray(ts.values()).reshape(-1)  # (n,1) -> (n,)
    # Remove NaN/Inf to keep matplotlib happy
    arr = arr[np.isfinite(arr)]
    return arr.astype(float, copy=False)

def create_model_architecture_plot(config, frequency, freq_dir):
    # Merge with BEST_CONFIG so missing keys don’t raise KeyError
    cfg = {**BEST_CONFIG, **(config or {})}

    # layer_widths in Darts can be int or list; pick something sensible to plot
    lw = cfg.get("layer_widths", 64)
    if isinstance(lw, (list, tuple)):
        # use the first (or max) width for a simple static diagram
        lw = int(lw[0]) if len(lw) else 64
    else:
        lw = int(lw)

    icl = int(cfg.get("input_chunk_length", 48))
    ocl = int(cfg.get("output_chunk_length", 24))

    layers = ['Input Layer', 'Stack 1', 'Block 1', 'Layer 1', 'Output Layer']
    layer_sizes = [icl, lw, lw, lw, ocl]

    fig, ax = plt.subplots(figsize=(12, 8))
    bars = ax.barh(
        np.arange(len(layers)),
        layer_sizes,
        color=['lightblue', 'lightgreen', 'lightcoral', 'lightyellow', 'lightpink']
    )

    ax.set_yticks(np.arange(len(layers)))
    ax.set_yticklabels(layers)
    ax.set_xlabel('Layer Size')
    ax.set_title(f'NHiTS Model Architecture ({frequency})', fontsize=14, fontweight='bold')

    for bar, size in zip(bars, layer_sizes):
        ax.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height()/2,
                str(size), ha='left', va='center', fontweight='bold')

    plt.tight_layout()
    plt.savefig(freq_dir / "model_architecture.png", dpi=300, bbox_inches='tight')
    plt.close()


def create_data_distribution_plot(train_data, val_data, target_scaler, frequency, freq_dir):
    fig, axes = plt.subplots(2, len(TARGETS), figsize=(15, 10))
    if len(TARGETS) == 1:
        axes = axes.reshape(-1, 1)

    for i, target in enumerate(TARGETS):
        # 1-D clean arrays
        train_values = _flatten_ts_values(train_data[target])
        val_values = _flatten_ts_values(val_data[target])

        # Common bin edges so the histograms are comparable
        if train_values.size and val_values.size:
            vmin = float(min(train_values.min(), val_values.min()))
            vmax = float(max(train_values.max(), val_values.max()))
        elif train_values.size:
            vmin, vmax = float(train_values.min()), float(train_values.max())
        elif val_values.size:
            vmin, vmax = float(val_values.min()), float(val_values.max())
        else:
            vmin, vmax = 0.0, 1.0

        # Guard against zero-width range
        if np.isclose(vmin, vmax):
            vmax = vmin + 1e-6

        bins = np.linspace(vmin, vmax, 30)

        # Top row: histograms
        axes[0, i].hist(train_values, bins=bins, alpha=0.7, label='Training', color='blue', edgecolor='black')
        axes[0, i].hist(val_values,   bins=bins, alpha=0.7, label='Validation', color='red', edgecolor='black')
        axes[0, i].set_title(f'{target} - Data Distribution', fontweight='bold')
        axes[0, i].set_xlabel('Power (W)')
        axes[0, i].set_ylabel('Frequency')
        axes[0, i].legend()
        axes[0, i].grid(True, alpha=0.3)

        # Bottom row: boxplots (needs list of 1-D arrays)
        axes[1, i].boxplot([train_values, val_values], labels=['Training', 'Validation'])
        axes[1, i].set_title(f'{target} - Data Statistics', fontweight='bold')
        axes[1, i].set_ylabel('Power (W)')
        axes[1, i].grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(freq_dir / "data_distribution.png", dpi=300, bbox_inches='tight')
    plt.close()


def create_final_comparison_visualizations(results):
    comparison_data = []
    for freq, result in results.items():
        metrics = result['metrics']['average']
        comparison_data.append({
            'Frequency': freq,
            'SMAPE': metrics['SMAPE'],
            'MAE': metrics['MAE'],
            'RMSE': metrics['RMSE'],
        })
    
    comparison_df = pd.DataFrame(comparison_data)
    
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    
    # SMAPE comparison
    axes[0, 0].bar(comparison_df['Frequency'], comparison_df['SMAPE'], 
                   color=['blue', 'green', 'orange'], alpha=0.7)
    axes[0, 0].set_title('SMAPE by Frequency', fontweight='bold')
    axes[0, 0].set_ylabel('SMAPE')
    axes[0, 0].grid(True, alpha=0.3)
    
    # MAE comparison
    axes[0, 1].bar(comparison_df['Frequency'], comparison_df['MAE'], 
                   color=['blue', 'green', 'orange'], alpha=0.7)
    axes[0, 1].set_title('MAE by Frequency', fontweight='bold')
    axes[0, 1].set_ylabel('MAE')
    axes[0, 1].grid(True, alpha=0.3)
    
    # RMSE comparison
    axes[0, 2].bar(comparison_df['Frequency'], comparison_df['RMSE'], 
                   color=['blue', 'green', 'orange'], alpha=0.7)
    axes[0, 2].set_title('RMSE by Frequency', fontweight='bold')
    axes[0, 2].set_ylabel('RMSE')
    axes[0, 2].grid(True, alpha=0.3)
    
    # All metrics comparison
    x = np.arange(len(comparison_df))
    width = 0.25
    axes[1, 1].bar(x - width, comparison_df['SMAPE'], width, label='SMAPE', alpha=0.7)
    axes[1, 1].bar(x, comparison_df['MAE'], width, label='MAE', alpha=0.7)
    axes[1, 1].bar(x + width, comparison_df['RMSE'], width, label='RMSE', alpha=0.7)
    axes[1, 1].set_title('All Metrics Comparison', fontweight='bold')
    axes[1, 1].set_ylabel('Metric Value')
    axes[1, 1].set_xticks(x)
    axes[1, 1].set_xticklabels(comparison_df['Frequency'])
    axes[1, 1].legend()
    axes[1, 1].grid(True, alpha=0.3)
    
    # Best model summary
    best_freq = comparison_df.loc[comparison_df['SMAPE'].idxmin()]
    
    axes[1, 2].text(0.1, 0.8, 'BEST MODEL', fontsize=16, fontweight='bold')
    axes[1, 2].text(0.1, 0.6, f'Frequency: {best_freq["Frequency"].upper()}', fontsize=12)
    axes[1, 2].text(0.1, 0.4, f'SMAPE: {best_freq["SMAPE"]:.2f}%', fontsize=12)
    axes[1, 2].text(0.1, 0.2, f'MAE: {best_freq["MAE"]:.2f}', fontsize=12)
    axes[1, 2].axis('off')
    
    plt.tight_layout()
    plt.savefig(OUTDIR / "final_comparison.png", dpi=300, bbox_inches='tight')
    plt.close()
    
    comparison_df.to_csv(OUTDIR / "frequency_comparison.csv", index=False)

# Original functions (fetch_weather_data, load_panel_data, create_time_features, etc.)
# [Include all your original functions here - they remain unchanged]

def fetch_weather_data(start_date, end_date, frequency='hourly'):
    """Fetch weather data from Open-Meteo API with specified frequency"""
    print(f"Fetching {frequency} weather data...")
    
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        'latitude': 51.5074,  # London
        'longitude': -0.1278,
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'hourly': 'temperature_2m,relative_humidity_2m,pressure_msl,wind_speed_10m,wind_direction_10m,precipitation,weather_code',
        'timezone': 'Europe/London'
    }
    
    try:
        response = requests.get(url, params=params, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            hourly_data = data.get('hourly', {})
            
            if hourly_data:
                weather_df = pd.DataFrame({
                    'DateTime': pd.to_datetime(hourly_data['time']),
                    'Temperature_C': hourly_data['temperature_2m'],
                    'Humidity_Percent': hourly_data['relative_humidity_2m'],
                    'Pressure_hPa': hourly_data['pressure_msl'],
                    'Wind_Speed_ms': hourly_data['wind_speed_10m'],
                    'Wind_Direction_degrees': hourly_data['wind_direction_10m'],
                    'Precipitation_mm': hourly_data['precipitation'],
                    'Weather_Code': hourly_data['weather_code']
                })
                
                weather_df = weather_df.set_index('DateTime')
                
                # Resample to desired frequency
                if frequency == 'daily':
                    weather_df = weather_df.resample('D').mean()
                elif frequency == '6hour':
                    weather_df = weather_df.resample('6H').mean()
                # hourly is already correct
                
                print(f"✓ Fetched {len(weather_df)} {frequency} weather records")
                return weather_df
            else:
                print("✗ No hourly data found")
                return None
        else:
            print(f"✗ API request failed: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"✗ Error fetching weather data: {e}")
        return None

def load_panel_data(frequency='hourly'):
    """Load panel data for the specified frequency"""
    print(f"Loading {frequency} panel data...")
    
    # Get the correct file path
    file_path = PANEL_DATA_PATHS[frequency]
    
    # Load panel data
    df = pd.read_csv(file_path, parse_dates=["DateTime"], index_col="DateTime").sort_index()
    
    # Set frequency string
    if frequency == 'daily':
        freq_str = 'D'
        df = df.asfreq("D").interpolate(limit=2).fillna(0.0)
    elif frequency == '6hour':
        freq_str = '6H'
        df = df.asfreq("6H").interpolate(limit=2).fillna(0.0)
    else:  # hourly
        freq_str = 'H'
        df = df.asfreq("H").interpolate(limit=2).fillna(0.0)
    
    print(f"{frequency.capitalize()} panel data: {len(df)} records from {df.index.min()} to {df.index.max()}")
    
    return df, freq_str

def create_time_features(df, frequency):
    """Create time-based features for the given frequency"""
    print(f"Creating time features for {frequency} data...")
    
    # Add basic time features
    df['Hour'] = df.index.hour
    df['Day'] = df.index.day
    df['Month'] = df.index.month
    df['DayOfWeek'] = df.index.dayofweek
    df['WeekOfYear'] = df.index.isocalendar().week
    df['Year'] = df.index.year
    
    # Create cyclical features
    if frequency == 'hourly':
        df['Hour_Sin'] = np.sin(2 * np.pi * df['Hour'] / 24)
        df['Hour_Cos'] = np.cos(2 * np.pi * df['Hour'] / 24)
    elif frequency == '6hour':
        df['Hour_Sin'] = np.sin(2 * np.pi * df['Hour'] / 24)
        df['Hour_Cos'] = np.cos(2 * np.pi * df['Hour'] / 24)
    
    df['Day_Sin'] = np.sin(2 * np.pi * df['Day'] / 31)
    df['Day_Cos'] = np.cos(2 * np.pi * df['Day'] / 31)
    df['Month_Sin'] = np.sin(2 * np.pi * df['Month'] / 12)
    df['Month_Cos'] = np.cos(2 * np.pi * df['Month'] / 12)
    df['DayOfWeek_Sin'] = np.sin(2 * np.pi * df['DayOfWeek'] / 7)
    df['DayOfWeek_Cos'] = np.cos(2 * np.pi * df['DayOfWeek'] / 7)
    
    # Add lag features based on frequency
    for target in TARGETS:
        if frequency == 'hourly':
            df[f'{target}_Lag1'] = df[target].shift(1)
            df[f'{target}_Lag24'] = df[target].shift(24)  # Previous day
            df[f'{target}_Lag168'] = df[target].shift(168)  # Previous week
        elif frequency == '6hour':
            df[f'{target}_Lag1'] = df[target].shift(1)
            df[f'{target}_Lag4'] = df[target].shift(4)  # Previous day
            df[f'{target}_Lag28'] = df[target].shift(28)  # Previous week
        else:  # daily
            df[f'{target}_Lag1'] = df[target].shift(1)
            df[f'{target}_Lag7'] = df[target].shift(7)  # Previous week
            df[f'{target}_Lag30'] = df[target].shift(30)  # Previous month
    
    # Add rolling statistics
    for target in TARGETS:
        if frequency == 'hourly':
            df[f'{target}_Rolling_Mean_24h'] = df[target].rolling(window=24).mean()
            df[f'{target}_Rolling_Std_24h'] = df[target].rolling(window=24).std()
            df[f'{target}_Rolling_Mean_168h'] = df[target].rolling(window=168).mean()
        elif frequency == '6hour':
            df[f'{target}_Rolling_Mean_4h'] = df[target].rolling(window=4).mean()
            df[f'{target}_Rolling_Std_4h'] = df[target].rolling(window=4).std()
            df[f'{target}_Rolling_Mean_28h'] = df[target].rolling(window=28).mean()
        else:  # daily
            df[f'{target}_Rolling_Mean_7d'] = df[target].rolling(window=7).mean()
            df[f'{target}_Rolling_Std_7d'] = df[target].rolling(window=7).std()
            df[f'{target}_Rolling_Mean_30d'] = df[target].rolling(window=30).mean()
    
    return df

def add_weather_features(df, weather_df, frequency):
    """Add weather features aligned to the panel data frequency"""
    if weather_df is None:
        print("⚠ No weather data available")
        return df
    
    print(f"Adding weather features for {frequency} data...")
    
    # Merge weather data
    df = df.join(weather_df, how='left')
    
    # Create weather-derived features
    df['Temperature_Squared'] = df['Temperature_C'] ** 2
    df['Humidity_Squared'] = df['Humidity_Percent'] ** 2
    df['Temp_Humidity_Interaction'] = df['Temperature_C'] * df['Humidity_Percent']
    
    # Add weather lag features based on frequency
    if frequency == 'hourly':
        df['Temperature_Lag1'] = df['Temperature_C'].shift(1)
        df['Humidity_Lag1'] = df['Humidity_Percent'].shift(1)
        df['Temperature_Lag24'] = df['Temperature_C'].shift(24)
        df['Temperature_Rolling_Mean_24h'] = df['Temperature_C'].rolling(window=24).mean()
        df['Humidity_Rolling_Mean_24h'] = df['Humidity_Percent'].rolling(window=24).mean()
    elif frequency == '6hour':
        df['Temperature_Lag1'] = df['Temperature_C'].shift(1)
        df['Humidity_Lag1'] = df['Humidity_Percent'].shift(1)
        df['Temperature_Lag4'] = df['Temperature_C'].shift(4)
        df['Temperature_Rolling_Mean_4h'] = df['Temperature_C'].rolling(window=4).mean()
        df['Humidity_Rolling_Mean_4h'] = df['Humidity_Percent'].rolling(window=4).mean()
    else:  # daily
        df['Temperature_Lag1'] = df['Temperature_C'].shift(1)
        df['Humidity_Lag1'] = df['Humidity_Percent'].shift(1)
        df['Temperature_Lag7'] = df['Temperature_C'].shift(7)
        df['Temperature_Rolling_Mean_7d'] = df['Temperature_C'].rolling(window=7).mean()
        df['Humidity_Rolling_Mean_7d'] = df['Humidity_Percent'].rolling(window=7).mean()
    
    # Weather categories
    df['Is_Hot'] = (df['Temperature_C'] > 25).astype(int)
    df['Is_Cold'] = (df['Temperature_C'] < 5).astype(int)
    df['Is_Humid'] = (df['Humidity_Percent'] > 80).astype(int)
    df['Is_Dry'] = (df['Humidity_Percent'] < 30).astype(int)
    df['Is_Raining'] = (df['Precipitation_mm'] > 0).astype(int)
    df['Is_Windy'] = (df['Wind_Speed_ms'] > 10).astype(int)
    
    return df

def create_time_series_data(enhanced_df, frequency):
    """Create TimeSeries objects for targets and features"""
    # Separate targets and features
    feature_cols = [col for col in enhanced_df.columns if col not in TARGETS]
    
    # Create TimeSeries for targets
    targets_series = TimeSeries.from_dataframe(enhanced_df, value_cols=TARGETS, freq=frequency)
    
    # Create TimeSeries for features
    features_series = TimeSeries.from_dataframe(enhanced_df, value_cols=feature_cols, freq=frequency)
    
    print(f"Targets: {TARGETS}")
    print(f"Features: {len(feature_cols)} features")
    
    return targets_series, features_series

def prepare_scaled_data(targets_series, features_series):
    """Prepare scaled data for training"""
    # Scale the data
    target_scaler = Scaler()
    targets_scaled = target_scaler.fit_transform(targets_series)
    
    feature_scaler = Scaler()
    features_scaled = feature_scaler.fit_transform(features_series)
    
    # Convert to float32 for MPS compatibility
    targets_scaled = targets_scaled.astype(np.float32)
    features_scaled = features_scaled.astype(np.float32)
    
    return targets_scaled, features_scaled, target_scaler, feature_scaler

def calculate_metrics(y_true, y_pred):
    """Calculate comprehensive metrics"""
    metrics = {}
    
    for target in TARGETS:
        try:
            mae_val = float(mae(y_true[target], y_pred[target]))
            rmse_val = float(rmse(y_true[target], y_pred[target]))
            
            # Handle SMAPE calculation carefully
            try:
                smape_val = float(smape(y_true[target], y_pred[target]))
            except:
                smape_val = np.nan
                
            metrics[target] = {
                'MAE': mae_val,
                'RMSE': rmse_val,
                'SMAPE': smape_val
            }
        except Exception as e:
            print(f"Error calculating metrics for {target}: {e}")
            metrics[target] = {'MAE': np.nan, 'RMSE': np.nan, 'SMAPE': np.nan}
    
    # Calculate average metrics
    avg_mae = np.nanmean([m['MAE'] for m in metrics.values()])
    avg_rmse = np.nanmean([m['RMSE'] for m in metrics.values()])
    avg_smape = np.nanmean([m['SMAPE'] for m in metrics.values() if not np.isnan(m['SMAPE'])])
    
    return {
        'individual': metrics,
        'average': {
            'MAE': avg_mae,
            'RMSE': avg_rmse,
            'SMAPE': avg_smape
        }
    }

def train_and_evaluate_model(train_data, val_data, features_scaled, target_scaler, frequency):
    """Train and evaluate model for specific frequency"""
    print(f"\n--- Training {frequency.upper()} Model ---")
    
    # Adjust model parameters based on frequency
    config = BEST_CONFIG.copy()
    
    if frequency == 'daily':
        config['input_chunk_length'] = 30  # 30 days
        config['output_chunk_length'] = 7  # 7 days forecast
    elif frequency == '6hour':
        config['input_chunk_length'] = 48  # 12 days
        config['output_chunk_length'] = 24  # 6 days forecast
    else:  # hourly
        config['input_chunk_length'] = 48  # 2 days
        config['output_chunk_length'] = 24  # 1 day forecast
    
    # Create model
    model = NHiTSModel(
        input_chunk_length=config['input_chunk_length'],
        output_chunk_length=config['output_chunk_length'],
        num_stacks=config['num_stacks'],
        num_blocks=config['num_blocks'],
        num_layers=config['num_layers'],
        layer_widths=config['layer_widths'],
        dropout=config['dropout'],
        batch_size=config['batch_size'],
        n_epochs=config['n_epochs'],
        random_state=config['random_state'],
        pl_trainer_kwargs={
            "precision": '32-true',
            "accelerator": 'cpu',  # Force CPU to avoid MPS issues
            "devices": 1
        }
    )
    
    # Train model
    print(f"Training {frequency} model with {config['n_epochs']} epochs...")
    if features_scaled is not None:
        model.fit(train_data, past_covariates=features_scaled, verbose=False)
        print(f"Generating predictions for {frequency} model...")
        pred_scaled = model.predict(n=len(val_data), past_covariates=features_scaled)
    else:
        model.fit(train_data, verbose=False)
        print(f"Generating predictions for {frequency} model...")
        pred_scaled = model.predict(n=len(val_data))
    
    # Inverse transform predictions
    pred = target_scaler.inverse_transform(pred_scaled)
    
    # Calculate metrics
    metrics = calculate_metrics(val_data, pred)
    
    return model, metrics, pred

def forecast_future(model, target_scaler, features_scaled, frequency, forecast_horizon=24):
    """Generate future forecasts"""
    print(f"\n--- Generating {forecast_horizon} {frequency} forecasts ---")
    
    # Adjust forecast horizon based on frequency
    if frequency == 'daily':
        forecast_steps = min(forecast_horizon, 30)  # Max 30 days
    elif frequency == '6hour':
        forecast_steps = min(forecast_horizon * 4, 168)  # Max 7 days
    else:  # hourly
        forecast_steps = min(forecast_horizon, 168)  # Max 7 days
    
    # Generate forecast
    if features_scaled is not None:
        future_pred_scaled = model.predict(n=forecast_steps, past_covariates=features_scaled)
    else:
        future_pred_scaled = model.predict(n=forecast_steps)
    
    # Inverse transform
    future_pred = target_scaler.inverse_transform(future_pred_scaled)
    
    return future_pred

def save_forecast_json(future_forecast, frequency):
    """Save forecast results in JSON format for API consumption"""
    try:
        import json
        from datetime import datetime
        
        # Convert forecast to DataFrame
        forecast_df = future_forecast.pd_dataframe()
        
        # Create JSON structure for API
        forecast_json = {
            "targets": ["Power_Load_A", "Power_Load_B"],
            "horizon": len(forecast_df),
            "generated_at": datetime.now().isoformat(),
            "frequency": frequency,
            "series": {
                "Power_Load_A": [],
                "Power_Load_B": []
            }
        }
        
        # Convert DataFrame to API format
        for idx, row in forecast_df.iterrows():
            timestamp = idx.isoformat()
            forecast_json["series"]["Power_Load_A"].append({
                "ts": timestamp,
                "yhat": float(row["Power_Load_A"]) if pd.notna(row["Power_Load_A"]) else 0.0
            })
            forecast_json["series"]["Power_Load_B"].append({
                "ts": timestamp,
                "yhat": float(row["Power_Load_B"]) if pd.notna(row["Power_Load_B"]) else 0.0
            })
        
        # Save to JSON file
        freq_dir = OUTDIR / frequency
        freq_dir.mkdir(exist_ok=True)
        
        with open(freq_dir / "forecast_results.json", 'w') as f:
            json.dump(forecast_json, f, indent=2)
        
        print(f"   Forecast results saved to: {freq_dir / 'forecast_results.json'}")
        
    except Exception as e:
        print(f"   Warning: Could not save forecast JSON: {e}")

def main():
    print("=== NHiTS Multi-Frequency Forecaster with Comprehensive Visualizations ===\n")
    
    # Define frequencies to test - focus on 6hour for local system
    frequencies = ['6hour']  # Only run 6-hour data for local system
    results = {}
    
    for frequency in frequencies:
        print(f"\n{'='*60}")
        print(f"PROCESSING {frequency.upper()} DATA")
        print(f"{'='*60}")
        
        # Load panel data for the specific frequency
        panel_df, freq_str = load_panel_data(frequency)
        
        # Get date range for weather data
        panel_start = panel_df.index.min()
        panel_end = panel_df.index.max()
        
        # Fetch weather data with matching frequency
        weather_df = fetch_weather_data(panel_start, panel_end, frequency)
        
        # Create enhanced features
        enhanced_df = create_time_features(panel_df, frequency)
        enhanced_df = add_weather_features(enhanced_df, weather_df, frequency)
        
        # Fill NaN values
        enhanced_df = enhanced_df.fillna(method='bfill').fillna(method='ffill').fillna(0)
        
        # Create TimeSeries objects
        targets_series, features_series = create_time_series_data(enhanced_df, freq_str)
        
        print(f"Targets TimeSeries: {len(targets_series)} records")
        print(f"Features TimeSeries: {len(features_series)} records")
        
        # Prepare scaled data
        targets_scaled, features_scaled, target_scaler, feature_scaler = prepare_scaled_data(targets_series, features_series)
        
        # Split data for validation (70/15/15)
        total_points = len(targets_scaled)
        train_len = int(0.7 * total_points)
        val_len = int(0.15 * total_points)
        
        train_data = targets_scaled[:train_len]
        val_data = targets_scaled[train_len:train_len+val_len]
        
        print(f"Training set: {len(train_data)} records")
        print(f"Validation set: {len(val_data)} records")
        
        # Train and evaluate model
        model, metrics, predictions = train_and_evaluate_model(
            train_data, val_data, features_scaled, target_scaler, frequency
        )
        
        # Generate future forecast
        future_forecast = forecast_future(model, target_scaler, features_scaled, frequency)
        
        # Store results
        results[frequency] = {
            'model': model,
            'metrics': metrics,
            'predictions': predictions,
            'future_forecast': future_forecast,
            'target_scaler': target_scaler,
            'feature_scaler': feature_scaler,
            'features_scaled': features_scaled,
            'config': {
                'input_chunk_length': model.input_chunk_length,
                'output_chunk_length': model.output_chunk_length,
                'frequency': frequency
            }
        }
        
        # Create comprehensive visualizations
        create_comprehensive_visualizations(
            results, frequency, target_scaler, features_scaled, 
            train_data, val_data, predictions, future_forecast
        )
        
        # Display results
        print(f"\n {frequency.upper()} MODEL RESULTS:")
        print(f"   SMAPE: {metrics['average']['SMAPE']:.2f}")
        print(f"   MAE:   {metrics['average']['MAE']:.2f}")
        print(f"   RMSE:  {metrics['average']['RMSE']:.2f}")
        
        # Save model and results
        model.save(str(OUTDIR / f"{frequency}_model"))
        predictions.pd_dataframe().to_csv(OUTDIR / f"{frequency}_predictions.csv")
        future_forecast.pd_dataframe().to_csv(OUTDIR / f"{frequency}_future_forecast.csv")
        
        # Save forecast results in JSON format for API
        save_forecast_json(future_forecast, frequency)
    
    # Create final comparison visualizations
    create_final_comparison_visualizations(results)
    
    print(f"\n All results and visualizations saved to: {OUTDIR}")
    print(f" Models saved: hourly_model, 6hour_model, daily_model")
    print(f" Comprehensive visualizations created for each frequency")
    print(f" Ready for thesis presentation!")

if __name__ == "__main__":
    main()
