
import { useCallback, useEffect, useState } from 'react'
import {
  getCurrentUser,
  fetchAuthSession,
  fetchUserAttributes,
  signInWithRedirect,
  signOut,
} from 'aws-amplify/auth'
import './App.css'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL

function getResourceStatus(resource) {
  return String(resource.status || 'Unknown').toLowerCase()
}

function App() {
  const [user, setUser] = useState(null)
  const [backendStatus, setBackendStatus] = useState('Checking...')

  const [resources, setResources] = useState([])
  const [resourceLoading, setResourceLoading] = useState(false)
  const [resourceError, setResourceError] = useState('')

  const [awsInstances, setAwsInstances] = useState([])
  const [awsLoading, setAwsLoading] = useState(false)
  const [awsError, setAwsError] = useState('')

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadResources = useCallback(async (accessToken) => {
    setResourceLoading(true)
    setResourceError('')

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/resources/`,
        {
          headers: {
            Authorization: `Bearer ${accessToken}`,
            Accept: 'application/json',
          },
        },
      )

      if (!response.ok) {
        throw new Error(`Resource API failed (${response.status}).`)
      }

      const data = await response.json()
      setResources(Array.isArray(data.resources) ? data.resources : [])
    } catch (err) {
      console.error('Resource loading:', err)
      setResourceError(err.message)
    } finally {
      setResourceLoading(false)
    }
  }, [])

  const loadAwsInstances = useCallback(async (accessToken) => {
    setAwsLoading(true)
    setAwsError('')

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/resources/aws/ec2?region=us-east-1`,
        {
          headers: {
            Authorization: `Bearer ${accessToken}`,
            Accept: 'application/json',
          },
        },
      )

      if (!response.ok) {
        throw new Error(`AWS EC2 API failed (${response.status}).`)
      }

      const data = await response.json()

      setAwsInstances(
        Array.isArray(data.instances) ? data.instances : [],
      )
    } catch (err) {
      console.error('AWS EC2 loading:', err)
      setAwsError(err.message)
    } finally {
      setAwsLoading(false)
    }
  }, [])

  useEffect(() => {
    async function checkAuthentication() {
      let authenticatedUser = null

      try {
        const currentUser = await getCurrentUser()
        authenticatedUser = currentUser

        setUser({
          ...currentUser,
          displayName: 'Account',
        })

        try {
          const attributes = await fetchUserAttributes()

          setUser({
            ...currentUser,
            displayName:
              attributes.email ||
              attributes.preferred_username ||
              'Account',
          })
        } catch (attributeError) {
          console.error(
            'User attribute lookup failed:',
            attributeError,
          )
        }

        const session = await fetchAuthSession()
        const accessToken = session.tokens?.accessToken?.toString()

        if (!accessToken) {
          throw new Error('Access token is missing.')
        }

        const response = await fetch(`${API_BASE_URL}/api/me`, {
          headers: {
            Authorization: `Bearer ${accessToken}`,
          },
        })

        if (!response.ok) {
          throw new Error(
            `Backend authentication failed (${response.status}).`,
          )
        }

        setBackendStatus('Connected')

        await Promise.all([
          loadResources(accessToken),
          loadAwsInstances(accessToken),
        ])
      } catch (err) {
        console.error('Authentication check:', err)

        if (!authenticatedUser) {
          setUser(null)
        }

        setBackendStatus('Not verified')
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }

    checkAuthentication()
  }, [loadResources, loadAwsInstances])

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
      await signOut({ global: true })

      setUser(null)
      setResources([])
      setAwsInstances([])
      setBackendStatus('Disconnected')
      setError('')
      setResourceError('')
      setAwsError('')
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleRefresh() {
    try {
      const session = await fetchAuthSession()
      const accessToken = session.tokens?.accessToken?.toString()

      if (!accessToken) {
        throw new Error('Access token is missing.')
      }

      await Promise.all([
        loadResources(accessToken),
        loadAwsInstances(accessToken),
      ])
    } catch (err) {
      setResourceError(err.message)
    }
  }

  const runningCount = resources.filter((resource) =>
    ['running', 'active'].includes(getResourceStatus(resource)),
  ).length

  const stoppedCount = resources.filter((resource) =>
    ['stopped', 'inactive'].includes(getResourceStatus(resource)),
  ).length

  const alertCount = resources.filter((resource) =>
    ['error', 'failed', 'unhealthy', 'critical'].includes(
      getResourceStatus(resource),
    ),
  ).length

  const displayName = user?.displayName || 'Account'

  if (loading) {
    return (
      <main className="loading-screen">
        <div className="loading-logo">AX</div>
        <h1>AETHER-X</h1>
        <p>Initializing cloud intelligence...</p>
      </main>
    )
  }

  if (!user) {
    return (
      <main className="login-screen">
        <div className="login-card">
          <div className="brand-mark">AX</div>
          <p className="eyebrow">CLOUD INTELLIGENCE PLATFORM</p>
          <h1>AETHER-X</h1>
          <p className="login-description">
            Autonomous Enterprise Intelligence Platform
          </p>
          <button className="primary-button" onClick={handleSignIn}>
            Sign in with AWS Cognito
          </button>
          {error && (
            <p className="error-message" role="alert">{error}</p>
          )}
          <p className="login-footer">Secure enterprise access</p>
        </div>
      </main>
    )
  }

  return (
    <div className="dashboard-layout">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">AX</div>
          <div>
            <h2>AETHER-X</h2>
            <span>INTELLIGENCE</span>
          </div>
        </div>

        <p className="nav-label">WORKSPACE</p>
        <nav className="navigation">
          <a className="nav-item active" href="#overview">
            <span>◫</span> Overview
          </a>
          <a className="nav-item" href="#resources">
            <span>▦</span> Cloud resources
          </a>
          <a className="nav-item" href="#aws-ec2">
            <span>☁</span> AWS EC2
          </a>
          <a className="nav-item" href="#monitoring">
            <span>◉</span> Monitoring
          </a>
          <a className="nav-item" href="#cost">
            <span>◇</span> Cost intelligence
          </a>
          <a className="nav-item" href="#incidents">
            <span>⚑</span> Incidents
          </a>
        </nav>

        <div className="sidebar-bottom">
          <div className="connection-indicator">
            <span className="status-dot" />
            <div>
              <strong>Backend</strong>
              <small>{backendStatus}</small>
            </div>
          </div>
          <button className="signout-button" onClick={handleSignOut}>
            Sign out
          </button>
        </div>
      </aside>

      <main className="dashboard-main" id="overview">
        <header className="topbar">
          <div>
            <p className="eyebrow">CLOUD OPERATIONS</p>
            <h1>Overview</h1>
          </div>
          <div className="user-profile">
            <div className="avatar">
              {displayName.charAt(0).toUpperCase()}
            </div>
            <div>
              <strong>{displayName}</strong>
              <small>Signed in</small>
            </div>
          </div>
        </header>

        <section className="welcome-section">
          <div>
            <p className="eyebrow">COMMAND CENTER</p>
            <h2>Cloud intelligence at a glance.</h2>
            <p>Monitor your infrastructure from one workspace.</p>
          </div>
          <button
            className="refresh-button"
            onClick={handleRefresh}
            disabled={resourceLoading || awsLoading}
          >
            {resourceLoading || awsLoading
              ? 'Refreshing...'
              : '↻ Refresh data'}
          </button>
        </section>

        {error && (
          <div className="notice error-message" role="alert">
            {error}
          </div>
        )}

        <section className="metrics-grid">
          <article className="metric-card">
            <span className="metric-label">Total resources</span>
            <strong>{resources.length}</strong>
            <small>Registered resources</small>
          </article>
          <article className="metric-card">
            <span className="metric-label">Running</span>
            <strong>{runningCount}</strong>
            <small>Active resources</small>
          </article>
          <article className="metric-card">
            <span className="metric-label">Stopped</span>
            <strong>{stoppedCount}</strong>
            <small>Inactive resources</small>
          </article>
          <article className="metric-card">
            <span className="metric-label">Alerts</span>
            <strong>{alertCount}</strong>
            <small>Resources needing attention</small>
          </article>
        </section>

        <section className="content-card" id="resources">
          <div className="section-heading">
            <div>
              <p className="eyebrow">APPLICATION DATABASE</p>
              <h2>Registered resources</h2>
            </div>
            <span className="resource-count">
              {resources.length} resources
            </span>
          </div>

          {resourceError && (
            <div className="notice error-message" role="alert">
              {resourceError}
            </div>
          )}

          {resourceLoading ? (
            <div className="empty-state">
              <p>Loading registered resources...</p>
            </div>
          ) : resources.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">▦</div>
              <h3>No registered resources yet</h3>
              <p>
                No application resources have been registered through
                the AETHER-X API.
              </p>
            </div>
          ) : (
            <div className="table-wrapper">
              <table className="resource-table">
                <thead>
                  <tr>
                    <th>Resource</th>
                    <th>Type</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {resources.map((resource, index) => {
                    const status = getResourceStatus(resource)

                    return (
                      <tr key={resource.resource_id || resource.id || index}>
                        <td>
                          {resource.name ||
                            resource.resource_name ||
                            resource.id ||
                            `Resource ${index + 1}`}
                        </td>
                        <td>
                          {resource.type ||
                            resource.resource_type ||
                            'Unknown'}
                        </td>
                        <td>
                          <span className={`status-badge ${status}`}>
                            {resource.status || 'Unknown'}
                          </span>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="content-card" id="aws-ec2">
          <div className="section-heading">
            <div>
              <p className="eyebrow">AWS CLOUD DISCOVERY</p>
              <h2>EC2 Instances</h2>
              <p className="placeholder-text">
                AWS region: us-east-1
              </p>
            </div>
            <span className="resource-count">
              {awsInstances.length} instances
            </span>
          </div>

          {awsError && (
            <div className="notice error-message" role="alert">
              {awsError}
            </div>
          )}

          {awsLoading ? (
            <div className="empty-state">
              <p>Discovering AWS EC2 instances...</p>
            </div>
          ) : awsInstances.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">☁</div>
              <h3>No EC2 instances found</h3>
              <p>
                AWS connection returned successfully, but no EC2
                instances were found in us-east-1.
              </p>
            </div>
          ) : (
            <div className="table-wrapper">
              <table className="resource-table">
                <thead>
                  <tr>
                    <th>Instance name</th>
                    <th>Instance ID</th>
                    <th>Type</th>
                    <th>State</th>
                    <th>Availability Zone</th>
                  </tr>
                </thead>
                <tbody>
                  {awsInstances.map((instance) => (
                    <tr key={instance.instance_id}>
                      <td>{instance.name || 'Unnamed'}</td>
                      <td>{instance.instance_id}</td>
                      <td>{instance.instance_type || 'Unknown'}</td>
                      <td>
                        <span
                          className={`status-badge ${String(
                            instance.state || 'unknown',
                          ).toLowerCase()}`}
                        >
                          {instance.state || 'Unknown'}
                        </span>
                      </td>
                      <td>
                        {instance.availability_zone || 'Unknown'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="secondary-grid">
          <article className="content-card" id="monitoring">
            <p className="eyebrow">OBSERVABILITY</p>
            <h2>Monitoring</h2>
            <p className="placeholder-text">
              CloudWatch CPU metrics will be connected in Day 16.
            </p>
          </article>
          <article className="content-card" id="cost">
            <p className="eyebrow">FINOPS</p>
            <h2>Cost intelligence</h2>
            <p className="placeholder-text">
              AWS cost analysis and anomaly detection are not connected yet.
            </p>
          </article>
        </section>

        <footer className="dashboard-footer">
          AETHER-X · Autonomous Enterprise Intelligence Platform
          <span>Development environment</span>
        </footer>
      </main>
    </div>
  )
}

export default App
