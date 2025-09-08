import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { TsLine } from "./TsLine"
import { useForecastLatest } from "@/lib/api"
import { formatTime } from "@/lib/time"

interface ForecastCardProps {
  target?: 'Power_Load_A' | 'Power_Load_B' | 'Combined'
  className?: string
}

export function ForecastCard({ target = 'Combined', className }: ForecastCardProps) {
  const { data: forecast, isLoading, error } = useForecastLatest(target)

  if (isLoading) {
    return (
      <Card className={className}>
        <CardHeader>
          <CardTitle>Next 24h Forecast</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-80 flex items-center justify-center">
            <div className="text-muted-foreground">Loading forecast...</div>
          </div>
        </CardContent>
      </Card>
    )
  }

  if (error || !forecast) {
    return (
      <Card className={className}>
        <CardHeader>
          <CardTitle>Next 24h Forecast</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-80 flex items-center justify-center">
            <div className="text-destructive">Failed to load forecast</div>
          </div>
        </CardContent>
      </Card>
    )
  }

  // Prepare chart data
  const chartData = forecast.series.Power_Load_A.map((point, index) => {
    const dataPoint: { ts: string; [key: string]: number | string } = {
      ts: point.ts
    }
    
    if (target === 'Combined') {
      dataPoint['Power_Load_A'] = point.yhat
      dataPoint['Power_Load_B'] = forecast.series.Power_Load_B[index]?.yhat || 0
    } else {
      dataPoint[target] = point.yhat
    }
    
    return dataPoint
  })

  const lines = target === 'Combined' 
    ? [
        { dataKey: 'Power_Load_A', name: 'Panel A' },
        { dataKey: 'Power_Load_B', name: 'Panel B' }
      ]
    : [
        { dataKey: target, name: target }
      ]

  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Next 24h Forecast</CardTitle>
      </CardHeader>
      <CardContent>
        <TsLine 
          series={chartData}
          lines={lines}
          height={320}
          yLabel="Power (kW)"
        />
        <div className="mt-4 text-sm text-muted-foreground">
          Generated at {formatTime(forecast.generated_at)}Z
        </div>
      </CardContent>
    </Card>
  )
}
