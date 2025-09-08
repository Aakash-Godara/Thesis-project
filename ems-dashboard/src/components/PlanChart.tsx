import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { ComposedChart, Area, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Bar } from 'recharts'
import { formatTime, toLocal } from '@/lib/time'
import { fmtKwh } from '@/lib/format'
import type { OptimizationHour } from '@/lib/types'

interface PlanChartProps {
  schedule: OptimizationHour[]
  className?: string
}

export function PlanChart({ schedule, className }: PlanChartProps) {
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
          <p className="text-sm">PV: {fmtKwh(data.pv_kwh)}</p>
          <p className="text-sm">Grid: {fmtKwh(data.grid_kwh)}</p>
          <p className="text-sm">Battery SOC: {fmtKwh(data.battery_soc)}</p>
          <div className="mt-2">
            <p className="text-xs font-medium">Devices:</p>
            {data.devices.ev && <p className="text-xs">• EV</p>}
            {data.devices.washer && <p className="text-xs">• Washer</p>}
            {data.devices.dishwasher && <p className="text-xs">• Dishwasher</p>}
            {data.devices.heat_pump && <p className="text-xs">• Heat Pump</p>}
          </div>
        </div>
      )
    }
    return null
  }

  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Optimized Schedule - Next 24h</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={schedule}>
              <CartesianGrid strokeDasharray="3 3" className="opacity-30" />
              <XAxis 
                dataKey="ts" 
                tickFormatter={formatXAxisTick}
                className="text-xs"
              />
              <YAxis className="text-xs" />
              <Tooltip content={<CustomTooltip />} />
              
              {/* PV Generation */}
              <Area
                type="monotone"
                dataKey="pv_kwh"
                name="PV Generation"
                stackId="1"
                stroke="#10b981"
                fill="#10b981"
                fillOpacity={0.6}
              />
              
              {/* Grid Import */}
              <Area
                type="monotone"
                dataKey="grid_kwh"
                name="Grid Import"
                stackId="2"
                stroke="#ef4444"
                fill="#ef4444"
                fillOpacity={0.6}
              />
              
              {/* Battery SOC */}
              <Line
                type="monotone"
                dataKey="battery_soc"
                name="Battery SOC"
                stroke="#8b5cf6"
                strokeWidth={2}
                dot={false}
              />
              
              {/* Device bars */}
              <Bar
                dataKey={(entry: OptimizationHour) => {
                  let devicePower = 0
                  if (entry.devices.ev) devicePower += 7
                  if (entry.devices.washer) devicePower += 1.2
                  if (entry.devices.dishwasher) devicePower += 1.5
                  if (entry.devices.heat_pump) devicePower += 4
                  return devicePower
                }}
                name="Device Load"
                fill="#f59e0b"
                fillOpacity={0.8}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  )
}
