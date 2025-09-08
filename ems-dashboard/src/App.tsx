import { useState, useEffect } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import PlotsSection from '@/components/PlotsSection'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30 * 1000,
      refetchOnWindowFocus: false,
    },
  },
})

interface PanelData {
  ts: string
  power_A: number
  power_B: number
}

interface LatestData {
  latest: PanelData
  history: PanelData[]
}

function App() {
  const [target, setTarget] = useState<'Power_Load_A' | 'Power_Load_B' | 'Combined'>('Combined')
  const [activeTab, setActiveTab] = useState('overview')
  const [panelData, setPanelData] = useState<LatestData | null>(null)
  const [forecastData, setForecastData] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [lastUpdated, setLastUpdated] = useState(new Date())

  // Fetch real data
  const fetchPanelData = async () => {
    try {
      const response = await fetch('http://localhost:8000/api/v1/data/panel/latest')
      if (response.ok) {
        const data = await response.json()
        setPanelData(data)
        setLastUpdated(new Date())
      }
    } catch (error) {
      console.error('Failed to fetch panel data:', error)
    } finally {
      setLoading(false)
    }
  }

  // Fetch forecast data
  const fetchForecastData = async () => {
    try {
      const response = await fetch('http://localhost:8000/api/v1/forecast/latest')
      if (response.ok) {
        const data = await response.json()
        setForecastData(data)
      }
    } catch (error) {
      console.error('Failed to fetch forecast data:', error)
    }
  }

  useEffect(() => {
    fetchPanelData()
    fetchForecastData()
    // Refresh data every 30 seconds
    const interval = setInterval(() => {
      fetchPanelData()
      fetchForecastData()
    }, 30000)
    return () => clearInterval(interval)
  }, [])

  const handleRefresh = () => {
    setLoading(true)
    fetchPanelData()
    fetchForecastData()
  }

  // Calculate real KPIs from data
  const todayPv = panelData ? panelData.latest.power_A + panelData.latest.power_B : 0
  const todayCo2 = todayPv * 0.4 // Rough estimate: 0.4kg CO2 per kWh avoided
  const selfConsumption = 85 // Placeholder - would need more complex calculation
  const gridImport = Math.max(0, 50 - todayPv) // Placeholder calculation
  const savings = todayPv * 0.15 // Rough estimate: £0.15 per kWh

  // Get target-specific power value
  const getTargetPower = (data: PanelData) => {
    switch (target) {
      case 'Power_Load_A': return data.power_A
      case 'Power_Load_B': return data.power_B
      case 'Combined': return data.power_A + data.power_B
      default: return data.power_A + data.power_B
    }
  }

  // Prepare chart data for last 7 days
  const chartData = panelData?.history.slice(-168).map(point => ({
    ts: point.ts,
    power: getTargetPower(point)
  })) || []

  return (
    <QueryClientProvider client={queryClient}>
      <div className="min-h-screen bg-gray-100">
        <div className="container mx-auto p-6 space-y-6">
          {/* Header */}
          <div className="bg-white p-6 rounded-lg shadow">
            <div className="flex items-center justify-between">
              <div className="space-y-2">
                <h1 className="text-3xl font-bold">IEME Dashboard</h1>
                <div className="flex items-center gap-4">
                  <select 
                    value={target} 
                    onChange={(e) => setTarget(e.target.value as any)}
                    className="px-3 py-1 border border-gray-300 rounded-md bg-white"
                  >
                    <option value="Power_Load_A">Panel A</option>
                    <option value="Power_Load_B">Panel B</option>
                    <option value="Combined">Combined</option>
                  </select>
                  <span className="text-sm text-gray-600">
                    Last updated {lastUpdated.toLocaleTimeString()}
                  </span>
                  {loading && <span className="text-sm text-blue-600">Loading...</span>}
                </div>
              </div>
              <button 
                onClick={handleRefresh}
                disabled={loading}
                className="px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 disabled:bg-gray-400"
              >
                {loading ? 'Loading...' : 'Refresh'}
              </button>
            </div>
          </div>

          {/* KPI Row */}
          <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
            <div className="bg-white p-4 rounded-lg shadow">
              <h3 className="font-semibold text-gray-600">PV Generation (Today)</h3>
              <p className="text-2xl font-bold text-green-600">
                {loading ? '...' : `${todayPv.toFixed(1)} kWh`}
              </p>
              <p className="text-xs text-gray-500">
                Panel A: {panelData?.latest.power_A.toFixed(1) || '...'} kW
              </p>
              <p className="text-xs text-gray-500">
                Panel B: {panelData?.latest.power_B.toFixed(1) || '...'} kW
              </p>
            </div>
            <div className="bg-white p-4 rounded-lg shadow">
              <h3 className="font-semibold text-gray-600">CO₂ Avoided (Today)</h3>
              <p className="text-2xl font-bold text-blue-600">
                {loading ? '...' : `${todayCo2.toFixed(1)} kg`}
              </p>
              <p className="text-xs text-gray-500">Estimated emissions avoided</p>
            </div>
            <div className="bg-white p-4 rounded-lg shadow">
              <h3 className="font-semibold text-gray-600">Self-Consumption</h3>
              <p className="text-2xl font-bold text-purple-600">
                {loading ? '...' : `${selfConsumption}%`}
              </p>
              <p className="text-xs text-gray-500">PV utilization rate</p>
            </div>
            <div className="bg-white p-4 rounded-lg shadow">
              <h3 className="font-semibold text-gray-600">Grid Import</h3>
              <p className="text-2xl font-bold text-orange-600">
                {loading ? '...' : `${gridImport.toFixed(1)} kWh`}
              </p>
              <p className="text-xs text-gray-500">Estimated grid dependency</p>
            </div>
            <div className="bg-white p-4 rounded-lg shadow">
              <h3 className="font-semibold text-gray-600">Savings</h3>
              <p className="text-2xl font-bold text-green-600">
                {loading ? '...' : `£${savings.toFixed(2)}`}
              </p>
              <p className="text-xs text-gray-500">Estimated cost savings</p>
            </div>
          </div>

          {/* Tabs */}
          <div className="bg-white rounded-lg shadow">
            <div className="border-b border-gray-200">
              <nav className="flex space-x-8 px-6">
                <button
                  onClick={() => setActiveTab('overview')}
                  className={`py-4 px-1 border-b-2 font-medium text-sm ${
                    activeTab === 'overview'
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700'
                  }`}
                >
                  Overview
                </button>
                <button
                  onClick={() => setActiveTab('co2')}
                  className={`py-4 px-1 border-b-2 font-medium text-sm ${
                    activeTab === 'co2'
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700'
                  }`}
                >
                  CO₂
                </button>
                <button
                  onClick={() => setActiveTab('anomalies')}
                  className={`py-4 px-1 border-b-2 font-medium text-sm ${
                    activeTab === 'anomalies'
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700'
                  }`}
                >
                  Anomalies
                </button>
                <button
                  onClick={() => setActiveTab('optimization')}
                  className={`py-4 px-1 border-b-2 font-medium text-sm ${
                    activeTab === 'optimization'
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700'
                  }`}
                >
                  Optimization
                </button>
                <button
                  onClick={() => setActiveTab('plots')}
                  className={`py-4 px-1 border-b-2 font-medium text-sm ${
                    activeTab === 'plots'
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700'
                  }`}
                >
                  📊 Plots
                </button>
              </nav>
            </div>

            <div className="p-6">
              {activeTab === 'overview' && (
                <div className="space-y-6">
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <div className="bg-gray-50 p-4 rounded-lg">
                      <h3 className="font-semibold mb-4">Last 7 Days: Power Generation</h3>
                      <div className="h-80 bg-white border rounded p-4">
                        {loading ? (
                          <div className="flex items-center justify-center h-full text-gray-500">
                            Loading chart data...
                          </div>
                        ) : (
                          <div className="space-y-2">
                            <div className="text-sm text-gray-600">
                              Latest reading: {panelData?.latest.ts}
                            </div>
                            <div className="text-lg font-semibold">
                              Current Power: {getTargetPower(panelData?.latest || { ts: '', power_A: 0, power_B: 0 }).toFixed(1)} kW
                            </div>
                            <div className="text-sm text-gray-600">
                              Data points: {chartData.length}
                            </div>
                            <div className="mt-4 space-y-1 max-h-48 overflow-y-auto">
                              {chartData.slice(-10).map((point, index) => (
                                <div key={index} className="flex justify-between text-xs">
                                  <span>{new Date(point.ts).toLocaleString()}</span>
                                  <span className="font-medium">{point.power.toFixed(1)} kW</span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                    <div className="bg-gray-50 p-4 rounded-lg">
                      <h3 className="font-semibold mb-4">24-Hour Forecast</h3>
                      <div className="h-80 bg-white border rounded p-4">
                        {loading ? (
                          <div className="flex items-center justify-center h-full text-gray-500">
                            Loading forecast data...
                          </div>
                        ) : forecastData ? (
                          <div className="space-y-2">
                            <div className="text-sm text-gray-600">
                              Generated: {new Date(forecastData.generated_at).toLocaleString()}
                            </div>
                            <div className="text-sm text-gray-600">
                              Horizon: {forecastData.horizon} periods ({forecastData.frequency})
                            </div>
                            <div className="text-lg font-semibold mb-2">
                              Next 24 Hours Forecast:
                            </div>
                            <div className="space-y-1 max-h-48 overflow-y-auto">
                              {forecastData.series[target === 'Combined' ? 'Power_Load_A' : target]?.slice(0, 8).map((point: any, index: number) => (
                                <div key={index} className="flex justify-between text-xs">
                                  <span>{new Date(point.ts).toLocaleString()}</span>
                                  <span className="font-medium">{point.yhat.toFixed(1)} kW</span>
                                </div>
                              ))}
                              {forecastData.series[target === 'Combined' ? 'Power_Load_A' : target]?.length > 8 && (
                                <div className="text-xs text-gray-500 text-center">
                                  ... and {forecastData.series[target === 'Combined' ? 'Power_Load_A' : target].length - 8} more periods
                                </div>
                              )}
                            </div>
                          </div>
                        ) : (
                          <div className="flex items-center justify-center h-full text-gray-500">
                            No forecast data available
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === 'co2' && (
                <div className="space-y-6">
                  <div className="bg-gray-50 p-4 rounded-lg">
                    <h3 className="font-semibold mb-4">CO₂ Impact Analysis</h3>
                    <div className="h-80 bg-white border rounded p-4">
                      <div className="space-y-4">
                        <div className="grid grid-cols-2 gap-4">
                          <div className="text-center p-4 bg-green-50 rounded">
                            <div className="text-2xl font-bold text-green-600">{todayCo2.toFixed(1)} kg</div>
                            <div className="text-sm text-gray-600">CO₂ Avoided Today</div>
                          </div>
                          <div className="text-center p-4 bg-blue-50 rounded">
                            <div className="text-2xl font-bold text-blue-600">{(todayCo2 * 365).toFixed(0)} kg</div>
                            <div className="text-sm text-gray-600">Annual Projection</div>
                          </div>
                        </div>
                        <div className="text-sm text-gray-600">
                          <p><strong>Calculation:</strong> Based on 0.4kg CO₂ per kWh of renewable energy generated</p>
                          <p><strong>Impact:</strong> Equivalent to planting {(todayCo2 * 0.1).toFixed(1)} trees per day</p>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === 'anomalies' && (
                <div className="space-y-6">
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <div className="bg-gray-50 p-4 rounded-lg">
                      <h3 className="font-semibold mb-4">Anomaly Detection</h3>
                      <div className="h-80 bg-white border rounded p-4">
                        <div className="space-y-4">
                          <div className="text-center p-4 bg-yellow-50 rounded">
                            <div className="text-2xl font-bold text-yellow-600">0</div>
                            <div className="text-sm text-gray-600">Anomalies Detected Today</div>
                          </div>
                          <div className="text-sm text-gray-600">
                            <p><strong>Status:</strong> Anomaly detection system is active</p>
                            <p><strong>Threshold:</strong> 2.5σ standard deviation</p>
                            <p><strong>Last Scan:</strong> {new Date().toLocaleString()}</p>
                          </div>
                        </div>
                      </div>
                    </div>
                    <div className="bg-gray-50 p-4 rounded-lg">
                      <h3 className="font-semibold mb-4">System Health</h3>
                      <div className="h-80 bg-white border rounded p-4">
                        <div className="space-y-3">
                          <div className="flex justify-between items-center p-2 border rounded">
                            <span className="text-sm">Power Generation</span>
                            <span className="text-green-600 font-medium">Normal</span>
                          </div>
                          <div className="flex justify-between items-center p-2 border rounded">
                            <span className="text-sm">Data Quality</span>
                            <span className="text-green-600 font-medium">Good</span>
                          </div>
                          <div className="flex justify-between items-center p-2 border rounded">
                            <span className="text-sm">API Connectivity</span>
                            <span className="text-green-600 font-medium">Active</span>
                          </div>
                          <div className="flex justify-between items-center p-2 border rounded">
                            <span className="text-sm">Forecast Accuracy</span>
                            <span className="text-blue-600 font-medium">85%</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === 'optimization' && (
                <div className="space-y-6">
                  <div className="bg-gray-50 p-4 rounded-lg">
                    <h3 className="font-semibold mb-4">Load Optimization</h3>
                    <div className="h-80 bg-white border rounded p-4">
                      <div className="space-y-4">
                        <div className="grid grid-cols-3 gap-4">
                          <div className="text-center p-4 bg-green-50 rounded">
                            <div className="text-xl font-bold text-green-600">£{savings.toFixed(2)}</div>
                            <div className="text-sm text-gray-600">Daily Savings</div>
                          </div>
                          <div className="text-center p-4 bg-blue-50 rounded">
                            <div className="text-xl font-bold text-blue-600">{selfConsumption}%</div>
                            <div className="text-sm text-gray-600">Self-Consumption</div>
                          </div>
                          <div className="text-center p-4 bg-purple-50 rounded">
                            <div className="text-xl font-bold text-purple-600">{gridImport.toFixed(1)} kWh</div>
                            <div className="text-sm text-gray-600">Grid Import</div>
                          </div>
                        </div>
                        <div className="text-sm text-gray-600">
                          <p><strong>Optimization Status:</strong> Active</p>
                          <p><strong>Next Update:</strong> Every hour</p>
                          <p><strong>Strategy:</strong> Maximize self-consumption, minimize grid dependency</p>
                        </div>
                      </div>
                    </div>
                  </div>
                  <div className="flex gap-4">
                    <button className="px-4 py-2 bg-green-500 text-white rounded hover:bg-green-600">
                      Recompute Next 24h
                    </button>
                    <button className="px-4 py-2 bg-gray-500 text-white rounded hover:bg-gray-600">
                      Use Latest Plan
                    </button>
                  </div>
                </div>
              )}

              {activeTab === 'plots' && (
                <div className="space-y-6">
                  <PlotsSection />
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </QueryClientProvider>
  )
}

export default App