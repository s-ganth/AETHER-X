
import { useEffect, useState } from 'react'
import {
  getCurrentUser,
  fetchAuthSession,
  signInWithRedirect,
  signOut,
} from 'aws-amplify/auth'
import './App.css'

function App() {
  const [user, setUser] = useState(null)
  const [backendStatus, setBackendStatus] = useState('Checking...')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    async function checkAuthentication() {
      try {
        const currentUser = await getCurrentUser()
        setUser(currentUser)

        const session = await fetchAuthSession()
        const accessToken = session.tokens?.accessToken?.toString()

        if (!accessToken) {
          throw new Error('Access token is missing.')
        }

        const response = await fetch(
          `${import.meta.env.VITE_API_BASE_URL}/api/me`,
          {
            headers: {
              Authorization: `Bearer ${accessToken}`,
            },
          },
        )

        if (!response.ok) {
          throw new Error(`Backend authentication failed (${response.status}).`)
        }

        const data = await response.json()
        setBackendStatus(
          `Authenticated. User ID: ${data.user_id}`,
        )
      } catch (err) {
        console.error('Authentication check:', err)
        setUser(null)
        setBackendStatus('Not verified')
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }

    checkAuthentication()
  }, [])

  async function handleSignIn() {
    try {
      setError('')
      await signInWithRedirect()
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleSignOut() {
    try {
      await signOut()
    } catch (err) {
      setError(err.message)
    }
  }

  if (loading) {
    return <main><h1>AETHER-X</h1><p>Checking login...</p></main>
  }

  return (
    <main style={{ padding: '40px', textAlign: 'center' }}>
      <h1>AETHER-X</h1>
      <p>Autonomous Enterprise Intelligence Platform</p>

      {user ? (
        <>
          <h2>Welcome, {user.username}</h2>
          <p>Backend: {backendStatus}</p>
          <button onClick={handleSignOut}>Sign out</button>
        </>
      ) : (
        <>
          <p>You are not signed in.</p>
          <button onClick={handleSignIn}>
            Sign in with AWS Cognito
          </button>
        </>
      )}

      {error && <p role="alert">{error}</p>}
    </main>
  )
}

export default App
