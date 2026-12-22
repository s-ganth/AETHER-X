import { useState } from 'react'
import { fetchAuthSession } from 'aws-amplify/auth'
import AiExplain from './AiExplain'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL

export default function SpikeInvestigator({ date }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function investigate() {
    setLoading(true)
    setError('')
    try {
      const session = await fetchAuthSession()
      const token = session.tokens?.accessToken?.toString()
      if (!token) throw new Error('Please sign in again.')

      const response = await fetch(
        `${API_BASE_URL}/api/v1/costs/investigate?date=${date}`,
        { headers: { Authorization: `Bearer ${token}` } },
      )
      const body = await response.json()
      if (!response.ok) throw new Error(body.detail || 'Unable to investigate.')
      setData(body)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ marginBottom: '12px' }}>
      <button className="refresh-button" onClick={investigate} disabled={loading}>
        {loading ? 'Investigating...' : 'Investigate'}
      </button>
      <AiExplain date={date} />

      {error && <p className="notice error-message" role="alert">{error}</p>}

      {data && (
        <>
          <p className="placeholder-text">
            Evidence for {data.date}: total {data.currency} {data.spike_total.toFixed(4)},
            previous average {data.baseline_average_total.toFixed(4)}
            ({data.baseline_days_used} days). Read-only: nothing is changed in AWS.
          </p>
          {data.contributors.length === 0 ? (
            <p className="placeholder-text">No service or region stands out.</p>
          ) : (
            <div className="table-wrapper">
              <table className="resource-table">
                <thead>
                  <tr>
                    <th>Service</th><th>Region</th><th>Cost</th><th>Before</th><th>Share</th>
                  </tr>
                </thead>
                <tbody>
                  {data.contributors.map((item) => (
                    <tr key={`${item.service}-${item.region}`}>
                      <td>{item.service}</td>
                      <td>{item.region}</td>
                      <td>{item.spike_amount.toFixed(4)}</td>
                      <td>{item.baseline_average.toFixed(4)}</td>
                      <td>{item.share_of_increase_pct ?? '-'}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  )
}
