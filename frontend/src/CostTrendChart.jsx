export default function CostTrendChart({ daily, currency }) {
  if (!daily?.length) return <p className="placeholder-text">No daily cost data.</p>

  const width = 720
  const height = 200
  const max = Math.max(...daily.map((day) => day.amount), 0)
  const step = width / daily.length

  return (
    <div style={{ marginTop: '16px' }}>
      <h3>Daily cost trend</h3>
      <p className="placeholder-text">
        Highest day: {currency} {max.toFixed(4)}
      </p>
      <svg viewBox={`0 0 ${width} ${height}`} width="100%" role="img" aria-label="Daily cost bar chart">
        {daily.map((day, index) => {
          const barHeight = max > 0 ? (Math.max(day.amount, 0) / max) * (height - 10) : 0
          return (
            <rect
              key={day.date}
              x={index * step + 2}
              y={height - barHeight - 2}
              width={Math.max(step - 4, 1)}
              height={barHeight + 2}
              fill="#38bdf8"
            >
              <title>{`${day.date}: ${currency} ${day.amount.toFixed(4)}`}</title>
            </rect>
          )
        })}
      </svg>
      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
        <small>{daily[0].date}</small>
        <small>{daily[daily.length - 1].date}</small>
      </div>
    </div>
  )
}
