#!/usr/bin/env python3
"""
Generate basic plots from panel data for dashboard integration
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import numpy as np
from datetime import datetime, timedelta

# Configuration
DATA_DIR = Path("../data/panel_data")
OUTPUT_DIR = Path("../data/plots")
OUTPUT_DIR.mkdir(exist_ok=True)

def load_panel_data():
    """Load 6-hour panel data"""
    csv_path = DATA_DIR / "6hour_wide_panel_data.csv"
    
    if not csv_path.exists():
        print(f"Data file not found: {csv_path}")
        return None
    
    df = pd.read_csv(csv_path)
    df['DateTime'] = pd.to_datetime(df['DateTime'])
    df = df.set_index('DateTime').sort_index()
    
    return df

def create_power_load_plot(df):
    """Create power load visualization"""
    plt.figure(figsize=(15, 8))
    
    # Plot both power loads
    plt.subplot(2, 1, 1)
    plt.plot(df.index, df['Power_Load_A'], label='Power Load A', linewidth=2, alpha=0.8)
    plt.plot(df.index, df['Power_Load_B'], label='Power Load B', linewidth=2, alpha=0.8)
    plt.title('Power Load Over Time', fontsize=16, fontweight='bold')
    plt.ylabel('Power (kW)', fontsize=12)
    plt.legend(fontsize=12)
    plt.grid(True, alpha=0.3)
    
    # Plot combined power
    plt.subplot(2, 1, 2)
    combined_power = df['Power_Load_A'] + df['Power_Load_B']
    plt.plot(df.index, combined_power, color='green', linewidth=2, alpha=0.8)
    plt.title('Combined Power Load', fontsize=16, fontweight='bold')
    plt.ylabel('Total Power (kW)', fontsize=12)
    plt.xlabel('Date', fontsize=12)
    plt.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / 'power_load_trends.png', dpi=300, bbox_inches='tight')
    plt.close()
    print("✓ Power load plot saved")

def create_daily_patterns_plot(df):
    """Create daily patterns visualization"""
    # Extract hour of day (for 6-hour data, we'll use the hour component)
    df['hour'] = df.index.hour
    
    # Calculate daily patterns
    daily_patterns = df.groupby('hour').agg({
        'Power_Load_A': ['mean', 'std'],
        'Power_Load_B': ['mean', 'std']
    }).round(2)
    
    plt.figure(figsize=(12, 6))
    
    hours = daily_patterns.index
    power_a_mean = daily_patterns[('Power_Load_A', 'mean')]
    power_a_std = daily_patterns[('Power_Load_A', 'std')]
    power_b_mean = daily_patterns[('Power_Load_B', 'mean')]
    power_b_std = daily_patterns[('Power_Load_B', 'std')]
    
    plt.plot(hours, power_a_mean, 'o-', label='Power Load A', linewidth=2, markersize=6)
    plt.fill_between(hours, power_a_mean - power_a_std, power_a_mean + power_a_std, alpha=0.3)
    
    plt.plot(hours, power_b_mean, 's-', label='Power Load B', linewidth=2, markersize=6)
    plt.fill_between(hours, power_b_mean - power_b_std, power_b_mean + power_b_std, alpha=0.3)
    
    plt.title('Daily Power Load Patterns (6-Hour Resolution)', fontsize=16, fontweight='bold')
    plt.xlabel('Hour of Day', fontsize=12)
    plt.ylabel('Average Power (kW)', fontsize=12)
    plt.legend(fontsize=12)
    plt.grid(True, alpha=0.3)
    plt.xticks(range(0, 24, 6))
    
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / 'daily_patterns.png', dpi=300, bbox_inches='tight')
    plt.close()
    print("✓ Daily patterns plot saved")

def create_energy_summary_plot(df):
    """Create energy summary visualization"""
    # Calculate energy metrics
    total_energy_a = df['Energy_kWh_Load_A'].sum()
    total_energy_b = df['Energy_kWh_Load_B'].sum()
    avg_power_a = df['Power_Load_A'].mean()
    avg_power_b = df['Power_Load_B'].mean()
    max_power_a = df['Power_Load_A'].max()
    max_power_b = df['Power_Load_B'].max()
    
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 10))
    
    # Energy totals
    ax1.bar(['Load A', 'Load B'], [total_energy_a, total_energy_b], 
            color=['#1f77b4', '#ff7f0e'], alpha=0.8)
    ax1.set_title('Total Energy Consumption', fontsize=14, fontweight='bold')
    ax1.set_ylabel('Energy (kWh)', fontsize=12)
    ax1.grid(True, alpha=0.3)
    
    # Average power
    ax2.bar(['Load A', 'Load B'], [avg_power_a, avg_power_b], 
            color=['#2ca02c', '#d62728'], alpha=0.8)
    ax2.set_title('Average Power', fontsize=14, fontweight='bold')
    ax2.set_ylabel('Power (kW)', fontsize=12)
    ax2.grid(True, alpha=0.3)
    
    # Peak power
    ax3.bar(['Load A', 'Load B'], [max_power_a, max_power_b], 
            color=['#9467bd', '#8c564b'], alpha=0.8)
    ax3.set_title('Peak Power', fontsize=14, fontweight='bold')
    ax3.set_ylabel('Power (kW)', fontsize=12)
    ax3.grid(True, alpha=0.3)
    
    # Power distribution
    ax4.hist([df['Power_Load_A'].dropna(), df['Power_Load_B'].dropna()], 
             bins=20, alpha=0.7, label=['Load A', 'Load B'], 
             color=['#17becf', '#bcbd22'])
    ax4.set_title('Power Distribution', fontsize=14, fontweight='bold')
    ax4.set_xlabel('Power (kW)', fontsize=12)
    ax4.set_ylabel('Frequency', fontsize=12)
    ax4.legend()
    ax4.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / 'energy_summary.png', dpi=300, bbox_inches='tight')
    plt.close()
    print("✓ Energy summary plot saved")

def create_forecast_plot():
    """Create a simple forecast visualization"""
    # Generate a simple forecast based on historical patterns
    df = load_panel_data()
    if df is None:
        return
    
    # Get last 7 days of data
    last_week = df.tail(28)  # 7 days * 4 readings per day (6-hour resolution)
    
    # Simple forecast: use average of last week + some trend
    last_avg_a = last_week['Power_Load_A'].mean()
    last_avg_b = last_week['Power_Load_B'].mean()
    
    # Generate forecast for next 24 hours (4 readings)
    forecast_times = [df.index[-1] + timedelta(hours=6*i) for i in range(1, 5)]
    
    # Simple forecast with some variation
    np.random.seed(42)
    forecast_a = [last_avg_a + np.random.normal(0, 5) for _ in range(4)]
    forecast_b = [last_avg_b + np.random.normal(0, 5) for _ in range(4)]
    
    plt.figure(figsize=(15, 8))
    
    # Plot historical data
    plt.subplot(2, 1, 1)
    plt.plot(last_week.index, last_week['Power_Load_A'], 'b-', label='Power Load A (Historical)', linewidth=2)
    plt.plot(last_week.index, last_week['Power_Load_B'], 'r-', label='Power Load B (Historical)', linewidth=2)
    
    # Plot forecast
    plt.plot(forecast_times, forecast_a, 'b--', label='Power Load A (Forecast)', linewidth=2, alpha=0.7)
    plt.plot(forecast_times, forecast_b, 'r--', label='Power Load B (Forecast)', linewidth=2, alpha=0.7)
    
    plt.title('Power Load Forecast (Next 24 Hours)', fontsize=16, fontweight='bold')
    plt.ylabel('Power (kW)', fontsize=12)
    plt.legend(fontsize=12)
    plt.grid(True, alpha=0.3)
    
    # Combined forecast
    plt.subplot(2, 1, 2)
    combined_historical = last_week['Power_Load_A'] + last_week['Power_Load_B']
    combined_forecast = [a + b for a, b in zip(forecast_a, forecast_b)]
    
    plt.plot(last_week.index, combined_historical, 'g-', label='Combined Power (Historical)', linewidth=2)
    plt.plot(forecast_times, combined_forecast, 'g--', label='Combined Power (Forecast)', linewidth=2, alpha=0.7)
    
    plt.title('Combined Power Load Forecast', fontsize=16, fontweight='bold')
    plt.ylabel('Total Power (kW)', fontsize=12)
    plt.xlabel('Date', fontsize=12)
    plt.legend(fontsize=12)
    plt.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / 'power_forecast.png', dpi=300, bbox_inches='tight')
    plt.close()
    print("✓ Forecast plot saved")

def main():
    """Generate all plots"""
    print("=== Generating Data Plots for Dashboard ===\n")
    
    # Load data
    df = load_panel_data()
    if df is None:
        print("❌ Could not load data. Exiting.")
        return
    
    print(f"✓ Loaded {len(df)} records from {df.index.min()} to {df.index.max()}")
    
    # Generate plots
    create_power_load_plot(df)
    create_daily_patterns_plot(df)
    create_energy_summary_plot(df)
    create_forecast_plot()
    
    print(f"\n🎉 All plots generated successfully!")
    print(f"📁 Output directory: {OUTPUT_DIR}")
    print(f"📊 Generated files:")
    for file in OUTPUT_DIR.glob("*.png"):
        print(f"   - {file.name}")

if __name__ == "__main__":
    main()

