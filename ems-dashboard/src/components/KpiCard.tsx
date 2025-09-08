import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { AreaChart, Area, ResponsiveContainer } from 'recharts'
import { cn } from "@/lib/utils"

interface KpiCardProps {
  title: string
  value: string
  delta?: { sign: "up" | "down"; text: string }
  footnote?: string
  spark?: Array<{ ts: string; v: number }>
  className?: string
}

export function KpiCard({ title, value, delta, footnote, spark, className }: KpiCardProps) {
  return (
    <Card className={cn("", className)}>
      <CardContent className="p-5">
        <div className="flex items-center justify-between">
          <div className="space-y-1">
            <p className="text-sm font-medium text-muted-foreground">{title}</p>
            <p className="text-2xl md:text-3xl font-bold">{value}</p>
            {delta && (
              <Badge 
                variant={delta.sign === "up" ? "success" : "destructive"}
                className="text-xs"
              >
                {delta.sign === "up" ? "▲" : "▼"} {delta.text}
              </Badge>
            )}
          </div>
          {spark && spark.length > 0 && (
            <div className="h-12 w-20">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={spark}>
                  <Area
                    type="monotone"
                    dataKey="v"
                    stroke="hsl(var(--primary))"
                    fill="hsl(var(--primary))"
                    fillOpacity={0.2}
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
        {footnote && (
          <p className="text-xs text-muted-foreground mt-2">{footnote}</p>
        )}
      </CardContent>
    </Card>
  )
}



