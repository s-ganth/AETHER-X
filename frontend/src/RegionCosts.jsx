import { useState } from 'react'
import { fetchAuthSession } from 'aws-amplify/auth'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL

export default function RegionCosts() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function loadRegions() {
    setLoading(true)
    setError('')
    try {
      const session = await fetchAuthSession()
      const token = session.tokens?.accessToken?.toString()
      if (!token) throw new Error('Please sign in again.')

      const response = await fetch(`${API_BASE_URL}/api/v1/costs/regions`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      const body = await response.json()
      if (!response.ok) throw new Error(body.detail || 'Unable to load region costs.')
      setData(body)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const regions = data?.regions.filter((item) => item.amount !== 0) ?? []

  return (
    <div style={{ marginTop: '16px' }}>
      <h3>Region-wise cost</h3>
      <button className="refresh-button" onClick={loadRegions} disabled={loading}>
        {loading ? 'Loading...' : 'Load region costs'}
      </button>

      {error && <p className="notice error-message" role="alert">{error}</p>}

      {data && (
        <div className="table-wrapper">
          <table className="resource-table">
            <thead>
              <tr><th>Region</th><th>Cost ({data.currency})</th></tr>
            </thead>
            <tbody>
              {regions.map((item) => (
                <tr key={item.region}>
                  <td>{item.label}</td>
                  <td>{item.amount.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
