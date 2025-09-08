import React, { useState, useEffect } from 'react';

interface PlotInfo {
  name: string;
  title: string;
  description: string;
}

interface PlotsData {
  data_plots: PlotInfo[];
  nhits_plots: PlotInfo[];
}

const PlotsSection: React.FC = () => {
  const [plots, setPlots] = useState<PlotsData | null>(null);
  const [selectedPlot, setSelectedPlot] = useState<string>('power_trends');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchPlots();
  }, []);

  const fetchPlots = async () => {
    try {
      const response = await fetch('http://localhost:8000/api/v1/plots-available');
      if (!response.ok) {
        throw new Error('Failed to fetch plots');
      }
      const data = await response.json();
      setPlots(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch plots');
    } finally {
      setLoading(false);
    }
  };

  const getPlotUrl = (plotName: string) => {
    return `http://localhost:8000/api/v1/plots/image/${plotName}`;
  };

  if (loading) {
    return (
      <div className="bg-white p-6 rounded-lg shadow">
        <h3 className="text-xl font-semibold mb-4">📊 Data Visualizations</h3>
        <div className="flex items-center justify-center h-64">
          <div className="text-center">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto mb-4"></div>
            <p className="text-gray-600">Loading plots...</p>
          </div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white p-6 rounded-lg shadow">
        <h3 className="text-xl font-semibold mb-4">📊 Data Visualizations</h3>
        <div className="text-center text-red-600">
          <p>❌ Error loading plots: {error}</p>
          <button 
            onClick={fetchPlots}
            className="mt-4 px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white p-6 rounded-lg shadow">
      <h3 className="text-xl font-semibold mb-4 flex items-center gap-2">
        📊 Data Visualizations
        <span className="px-2 py-1 bg-green-100 text-green-800 text-xs rounded">Real Data</span>
      </h3>
      
      {/* Plot Categories */}
      <div className="mb-6">
        <div className="flex space-x-4 border-b">
          <button
            onClick={() => setSelectedPlot('data')}
            className={`pb-2 px-1 border-b-2 font-medium text-sm ${
              selectedPlot === 'data' || plots?.data_plots.some(p => p.name === selectedPlot)
                ? 'border-blue-500 text-blue-600'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            📈 Data Analysis
          </button>
          <button
            onClick={() => setSelectedPlot('nhits')}
            className={`pb-2 px-1 border-b-2 font-medium text-sm ${
              plots?.nhits_plots.some(p => p.name === selectedPlot)
                ? 'border-blue-500 text-blue-600'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            🤖 ML Forecasts
          </button>
        </div>
      </div>

      {/* Data Plots */}
      {(selectedPlot === 'data' || plots?.data_plots.some(p => p.name === selectedPlot)) && (
        <div className="mb-6">
          <h4 className="font-semibold mb-3">Data Analysis Plots</h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {plots?.data_plots.map((plot) => (
              <div
                key={plot.name}
                className={`p-4 border rounded-lg cursor-pointer transition-colors ${
                  selectedPlot === plot.name
                    ? 'border-blue-500 bg-blue-50'
                    : 'border-gray-200 hover:border-gray-300'
                }`}
                onClick={() => setSelectedPlot(plot.name)}
              >
                <h5 className="font-semibold text-lg">{plot.title}</h5>
                <p className="text-sm text-gray-600 mt-1">{plot.description}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* NHITS Plots */}
      {plots?.nhits_plots.some(p => p.name === selectedPlot) && (
        <div className="mb-6">
          <h4 className="font-semibold mb-3">ML Forecasting Plots</h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {plots?.nhits_plots.map((plot) => (
              <div
                key={plot.name}
                className={`p-4 border rounded-lg cursor-pointer transition-colors ${
                  selectedPlot === plot.name
                    ? 'border-blue-500 bg-blue-50'
                    : 'border-gray-200 hover:border-gray-300'
                }`}
                onClick={() => setSelectedPlot(plot.name)}
              >
                <h5 className="font-semibold text-lg">{plot.title}</h5>
                <p className="text-sm text-gray-600 mt-1">{plot.description}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Plot Display */}
      <div className="mt-6">
        <div className="bg-gray-50 rounded-lg p-4">
          <h4 className="font-semibold mb-2">
            {plots?.data_plots.find(p => p.name === selectedPlot)?.title ||
             plots?.nhits_plots.find(p => p.name === selectedPlot)?.title ||
             'Selected Plot'}
          </h4>
          <div className="bg-white rounded border p-4">
            <img
              src={getPlotUrl(selectedPlot)}
              alt={selectedPlot}
              className="w-full h-auto max-h-96 object-contain"
              onError={(e) => {
                const target = e.target as HTMLImageElement;
                target.src = 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNDAwIiBoZWlnaHQ9IjIwMCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cmVjdCB3aWR0aD0iMTAwJSIgaGVpZ2h0PSIxMDAlIiBmaWxsPSIjZjNmNGY2Ii8+PHRleHQgeD0iNTAlIiB5PSI1MCUiIGZvbnQtZmFtaWx5PSJBcmlhbCIgZm9udC1zaXplPSIxNCIgZmlsbD0iIzk5YTNhZiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZHk9Ii4zZW0iPkltYWdlIG5vdCBhdmFpbGFibGU8L3RleHQ+PC9zdmc+';
              }}
            />
          </div>
        </div>
      </div>
    </div>
  );
};

export default PlotsSection;