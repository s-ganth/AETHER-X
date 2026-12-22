import { useState } from 'react'
import { fetchAuthSession } from 'aws-amplify/auth'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL

export default function AiExplain({ date }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function explain() {
    setLoading(true)
    setError('')
    try {
      const session = await fetchAuthSession()
      const token = session.tokens?.accessToken?.toString()
      if (!token) throw new Error('Please sign in again.')

      const response = await fetch(
        `${API_BASE_URL}/api/v1/costs/explain?date=${date}`,
        { headers: { Authorization: `Bearer ${token}` } },
      )
      const body = await response.json()
      if (!response.ok) throw new Error(body.detail || 'Unable to get an AI explanation.')
      setData(body)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ marginTop: '8px' }}>
      <button className="refresh-button" onClick={explain} disabled={loading}>
        {loading ? 'Asking AI...' : 'Explain with AI'}
      </button>

      {error && <p className="notice error-message" role="alert">{error}</p>}

      {data && (
        <div>
          <p style={{ whiteSpace: 'pre-wrap' }}>{data.summary}</p>
          <p className="placeholder-text">
            AI-generated ({data.model}). Recommendations only: nothing is changed
            in AWS. A person must review and decide.
          </p>
        </div>
      )}
    </div>
  )
}
