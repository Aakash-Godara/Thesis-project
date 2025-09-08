import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { ComposedChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Scatter } from 'recharts'
import { formatTime, toLocal } from '@/lib/time'
import { fmtKw, fmtZ } from '@/lib/format'
import type { Anomaly, GenerationPoint, ForecastPoint } from '@/lib/types'

interface AnomalyPlotProps {
  generation: GenerationPoint[]
  forecast: ForecastPoint[]
  anomalies: Anomaly[]
  target: 'Power_Load_A' | 'Power_Load_B'
  className?: string
}

export function AnomalyPlot({ generation, forecast, anomalies, target, className }: AnomalyPlotProps) {
  // Combine generation and forecast data
  const chartData = generation.map((genPoint, index) => {
    const forecastPoint = forecast[index]
    const anomaly = anomalies.find(a => a.ts === genPoint.ts && a.target === target)
    
    return {
      ts: genPoint.ts,
      actual: target === 'Power_Load_A' ? genPoint.power_A : genPoint.power_B,
      forecast: forecastPoint?.yhat || 0,
      anomaly: anomaly ? anomaly.z : null,
      residual: anomaly?.residual || null
    }
  })

  const formatXAxisTick = (tickItem: string) => {
    return formatTime(tickItem, 'Europe/London')
  }

  const formatTooltipLabel = (label: string) => {
    const localTime = toLocal(label, 'Europe/London')
    return `${localTime.format('MMM DD, HH:mm')} (Europe/London)`
  }

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload
      return (
        <div className="bg-card border border-border rounded-lg p-3 shadow-lg">
          <p className="font-medium">{formatTooltipLabel(label)}</p>
          <p className="text-sm">Actual: {fmtKw(data.actual)}</p>
          <p className="text-sm">Forecast: {fmtKw(data.forecast)}</p>
          {data.anomaly && (
            <>
              <p className="text-sm text-destructive">Anomaly: {fmtZ(data.anomaly)}</p>
              <p className="text-sm text-destructive">Residual: {fmtKw(data.residual)}</p>
            </>
          )}
        </div>
      )
    }
    return null
  }

  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Anomaly Detection - {target}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" className="opacity-30" />
              <XAxis 
                dataKey="ts" 
                tickFormatter={formatXAxisTick}
                className="text-xs"
              />
              <YAxis className="text-xs" />
              <Tooltip content={<CustomTooltip />} />
              
              {/* Actual power line */}
              <Line
                type="monotone"
                dataKey="actual"
                name="Actual"
                stroke="hsl(var(--primary))"
                strokeWidth={2}
                dot={false}
              />
              
              {/* Forecast line */}
              <Line
                type="monotone"
                dataKey="forecast"
                name="Forecast"
                stroke="hsl(var(--muted-foreground))"
                strokeWidth={2}
                strokeDasharray="5 5"
                dot={false}
              />
              
              {/* Anomaly scatter */}
              <Scatter
                dataKey="anomaly"
                fill="hsl(var(--destructive))"
                r={4}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  )
}
