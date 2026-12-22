import { useState } from 'react'
import { fetchAuthSession } from 'aws-amplify/auth'
import CostTrendChart from './CostTrendChart'
import RegionCosts from './RegionCosts'
import SpikeInvestigator from './SpikeInvestigator'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL

export default function CostCard() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function loadCosts() {
    setLoading(true)
    setError('')
    try {
      const session = await fetchAuthSession()
      const token = session.tokens?.accessToken?.toString()
      if (!token) throw new Error('Please sign in again.')

      const response = await fetch(`${API_BASE_URL}/api/v1/costs/summary`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      const body = await response.json()
      if (!response.ok) throw new Error(body.detail || 'Unable to load costs.')
      setData(body)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const services = data?.services.filter((item) => item.amount !== 0) ?? []

  return (
    <article className="content-card" id="cost">
      <p className="eyebrow">FINOPS</p>
      <h2>Cost intelligence</h2>
      <button className="refresh-button" onClick={loadCosts} disabled={loading}>
        {loading ? 'Loading...' : 'Load costs'}
      </button>

      {error && <p className="notice error-message" role="alert">{error}</p>}

      {data && (
        <>
          <h3>
            {data.currency} {data.total.toFixed(4)}
            {data.estimated ? ' (estimated)' : ''}
          </h3>
          <p className="placeholder-text">
            From {data.start_date} to {data.end_date_exclusive} (end date not included)
          </p>
{data.anomalies?.map((item) => (
  <div key={item.date}>
  <p className="notice error-message">
    Cost spike on {item.date}: {data.currency} {item.amount.toFixed(4)} (previous average {item.previous_average.toFixed(4)})
  </p>
  <SpikeInvestigator date={item.date} />
  </div>
))}
          <CostTrendChart daily={data.daily} currency={data.currency} />
          <div className="table-wrapper">
            <table className="resource-table">
              <thead>
                <tr><th>Service</th><th>Cost</th></tr>
              </thead>
              <tbody>
                {services.map((item) => (
                  <tr key={item.service}>
                    <td>{item.service}</td>
                    <td>{item.amount.toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <RegionCosts />
    </article>
  )
}
