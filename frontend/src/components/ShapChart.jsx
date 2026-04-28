import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
} from 'recharts'

const TOOLTIP_STYLE = {
  background: '#FDFAF7',
  border: '1px solid #DDD5C8',
  borderRadius: '2px',
  fontFamily: 'DM Mono, monospace',
  fontSize: '11px',
  color: '#1A1410',
  padding: '8px 12px',
  boxShadow: '0 2px 8px rgba(26,20,16,0.08)',
}

/**
 * Horizontal bar chart showing which features influence bias the most.
 * @param {Array<[string,number]>} features - sorted [name, value] pairs
 * @param {string} color - domain color hex
 */
export default function ShapChart({ features, color }) {
  if (!features || features.length === 0) return null

  const data   = features.map(([name, value]) => ({ name, value }))
  const barH   = Math.max(160, data.length * 32)
  const yWidth = Math.max(...data.map((d) => d.name.length)) * 5.5 + 8

  return (
    <ResponsiveContainer width="100%" height={barH}>
      <BarChart
        data={data}
        layout="vertical"
        margin={{ top: 4, right: 40, left: 0, bottom: 4 }}
      >
        <XAxis
          type="number"
          domain={[0, 'auto']}
          tick={{ fill: '#9C8E82', fontSize: 9, fontFamily: 'DM Mono, monospace' }}
          axisLine={{ stroke: '#DDD5C8' }}
          tickLine={false}
          tickCount={5}
        />
        <YAxis
          type="category"
          dataKey="name"
          width={Math.min(yWidth, 120)}
          tick={{ fill: '#4A3F35', fontSize: 9, fontFamily: 'DM Mono, monospace' }}
          axisLine={false}
          tickLine={false}
        />
        <Tooltip
          cursor={{ fill: 'rgba(26,20,16,0.03)' }}
          contentStyle={TOOLTIP_STYLE}
          labelStyle={{ color: '#7A6E64', marginBottom: 4 }}
          formatter={(val) => [val.toFixed(4), 'Influence score']}
        />
        <Bar dataKey="value" radius={[0, 2, 2, 0]} barSize={10}>
          {data.map((entry, i) => (
            <Cell key={entry.name} fill={color} fillOpacity={1 - i * 0.07} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
