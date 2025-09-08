import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { formatTime, toLocal } from '@/lib/time'
import { cn } from '@/lib/utils'

interface TsLineProps {
  series: Array<{ ts: string; [k: string]: number | string }>
  lines: Array<{ dataKey: string; name: string; color?: string }>
  height?: number
  yLabel?: string
  tz?: string
  className?: string
}

const colors = [
  'hsl(var(--primary))',
  'hsl(var(--destructive))',
  'hsl(var(--secondary))',
  '#10b981',
  '#f59e0b',
  '#8b5cf6'
]

export function TsLine({ 
  series, 
  lines, 
  height = 320, 
  tz = "Europe/London",
  className 
}: TsLineProps) {
  const formatXAxisTick = (tickItem: string) => {
    return formatTime(tickItem, tz)
  }

  const formatTooltipLabel = (label: string) => {
    const localTime = toLocal(label, tz)
    return `${localTime.format('MMM DD, HH:mm')} (${tz})`
  }

  return (
    <div className={cn("w-full", className)} style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={series}>
          <CartesianGrid strokeDasharray="3 3" className="opacity-30" />
          <XAxis 
            dataKey="ts" 
            tickFormatter={formatXAxisTick}
            className="text-xs"
          />
          <YAxis className="text-xs" />
          <Tooltip 
            labelFormatter={formatTooltipLabel}
            contentStyle={{
              backgroundColor: 'hsl(var(--card))',
              border: '1px solid hsl(var(--border))',
              borderRadius: '6px'
            }}
          />
          <Legend />
          {lines.map((line, index) => (
            <Line
              key={line.dataKey}
              type="monotone"
              dataKey={line.dataKey}
              name={line.name}
              stroke={line.color || colors[index % colors.length]}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
