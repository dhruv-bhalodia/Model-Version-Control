import { LineChart, Line, Tooltip, ResponsiveContainer } from 'recharts'

export default function MetricSparkline({ data, metricName, color = '#58a6ff' }) {
  const chartData = data
    .slice()
    .reverse()
    .map((v) => ({ v: v.version_number, val: v.metrics?.[metricName] ?? null }))
    .filter((d) => d.val !== null)

  if (chartData.length < 2) return <span style={{ color: 'var(--text-muted)' }}>—</span>

  return (
    <ResponsiveContainer width={80} height={32}>
      <LineChart data={chartData}>
        <Line
          type="monotone"
          dataKey="val"
          stroke={color}
          strokeWidth={1.5}
          dot={false}
          isAnimationActive={false}
        />
        <Tooltip
          content={({ active, payload }) =>
            active && payload?.[0]
              ? <span style={{ background: 'var(--bg2)', border: '1px solid var(--border)', padding: '2px 6px', fontSize: 11, borderRadius: 4 }}>
                  v{payload[0].payload.v}: {payload[0].value?.toFixed(4)}
                </span>
              : null
          }
        />
      </LineChart>
    </ResponsiveContainer>
  )
}
