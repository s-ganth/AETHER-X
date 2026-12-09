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

function CpuChart({ datapoints }) {
  const width = 720
  const height = 250
  const padding = 42
  const chartWidth = width - padding * 2
  const chartHeight = height - padding * 2

  const coordinates = datapoints.map((point, index) => {
    const value = Math.min(
      100,
      Math.max(0, Number(point.cpu_utilization) || 0),
    )
    const x = padding + (
      datapoints.length === 1
        ? chartWidth / 2
        : (index / (datapoints.length - 1)) * chartWidth
    )
    const y = padding + chartHeight - (value / 100) * chartHeight

    return { x, y, value, timestamp: point.timestamp }
  })

  const linePoints = coordinates
    .map((point) => `${point.x},${point.y}`)
    .join(' ')

  const formatTime = (timestamp) => {
    if (!timestamp) return '—'
    const date = new Date(timestamp)
    return Number.isNaN(date.getTime())
      ? '—'
      : date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  return (
    <div className="cpu-chart-container">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="EC2 CPU utilization over time"
        style={{ width: '100%', height: 'auto', display: 'block' }}
      >
        {[0, 25, 50, 75, 100].map((value) => {
          const y = padding + chartHeight - (value / 100) * chartHeight
          return (
            <g key={value}>
              <line
                x1={padding}
                y1={y}
                x2={width - padding}
                y2={y}
                stroke="currentColor"
                opacity="0.14"
                strokeDasharray="4 5"
              />
              <text
                x={padding - 10}
                y={y + 4}
                textAnchor="end"
                fontSize="11"
                fill="currentColor"
                opacity="0.7"
              >
                {value}%
              </text>
            </g>
          )
        })}
        {coordinates.length > 1 && (
          <polyline
            points={linePoints}
            fill="none"
            stroke="#38bdf8"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        )}
        {coordinates.map((point, index) => (
          <circle
            key={`${point.timestamp || 'point'}-${index}`}
            cx={point.x}
            cy={point.y}
            r="4"
            fill="#38bdf8"
          >
            <title>{`${point.value.toFixed(1)}% at ${formatTime(point.timestamp)}`}</title>
          </circle>
        ))}
      </svg>
      <div
        className="cpu-chart-time-labels"
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          padding: '0 5.8%',
          fontSize: '12px',
          opacity: 0.7,
        }}
      >
        <span>{formatTime(datapoints[0]?.timestamp)}</span>
        <span>{formatTime(datapoints[datapoints.length - 1]?.timestamp)}</span>
      </div>
    </div>
  )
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

  const [availableRegions, setAvailableRegions] = useState([])
  const [selectedRegion, setSelectedRegion] = useState('us-east-1')
  const [regionLoading, setRegionLoading] = useState(false)
  const [regionError, setRegionError] = useState('')

  const [selectedInstanceId, setSelectedInstanceId] = useState('')
  const [selectedHours, setSelectedHours] = useState(1)
  const [cpuDatapoints, setCpuDatapoints] = useState([])
  const [cpuLoading, setCpuLoading] = useState(false)
  const [cpuError, setCpuError] = useState('')
  const [cpuRefreshKey, setCpuRefreshKey] = useState(0)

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

  const loadAvailableRegions = useCallback(async (accessToken) => {
    setRegionLoading(true)
    setRegionError('')

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/resources/aws/regions`,
        {
          headers: {
            Authorization: `Bearer ${accessToken}`,
            Accept: 'application/json',
          },
        },
      )

      if (!response.ok) {
        throw new Error(`AWS regions API failed (${response.status}).`)
      }

      const data = await response.json()
      const regions = Array.isArray(data.regions) ? data.regions : []

      setAvailableRegions(regions)
      return regions
    } catch (err) {
      console.error('AWS region loading:', err)
      setRegionError(err.message || 'Unable to load AWS regions.')
      setAvailableRegions([])
      return []
    } finally {
      setRegionLoading(false)
    }
  }, [])

  const loadAwsInstances = useCallback(async (accessToken, region) => {
    setAwsLoading(true)
    setAwsError('')

    try {
      const query = new URLSearchParams({ region })

      const response = await fetch(
        `${API_BASE_URL}/api/v1/resources/aws/ec2?${query}`,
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
      const instances = Array.isArray(data.instances) ? data.instances : []

      setAwsInstances(instances)

      setSelectedInstanceId((currentInstanceId) => {
        const currentStillExists = instances.some(
          (instance) => instance.instance_id === currentInstanceId,
        )

        return currentStillExists
          ? currentInstanceId
          : instances[0]?.instance_id || ''
      })
    } catch (err) {
      console.error('AWS EC2 loading:', err)
      setAwsError(err.message)
      setAwsInstances([])
      setSelectedInstanceId('')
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

        const regions = await loadAvailableRegions(accessToken)

        const initialRegion = regions.includes('us-east-1')
          ? 'us-east-1'
          : regions[0] || 'us-east-1'

        setSelectedRegion(initialRegion)

        await Promise.all([
          loadResources(accessToken),
          loadAwsInstances(accessToken, initialRegion),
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
  }, [loadResources, loadAwsInstances, loadAvailableRegions])

  useEffect(() => {
    let cancelled = false

    async function loadCpuMetrics() {
      if (!selectedInstanceId) {
        setCpuDatapoints([])
        setCpuError('')
        setCpuLoading(false)
        return
      }

      setCpuLoading(true)
      setCpuError('')

      try {
        const session = await fetchAuthSession()
        const accessToken = session.tokens?.accessToken?.toString()

        if (!accessToken) {
          throw new Error('Access token is missing.')
        }

        const query = new URLSearchParams({
          region: selectedRegion,
          hours: String(selectedHours),
        })

        const response = await fetch(
          `${API_BASE_URL}/api/v1/resources/aws/ec2/${encodeURIComponent(selectedInstanceId)}/cpu?${query}`,
          {
            headers: {
              Authorization: `Bearer ${accessToken}`,
              Accept: 'application/json',
            },
          },
        )

        if (!response.ok) {
          throw new Error(`CloudWatch CPU API failed (${response.status}).`)
        }

        const data = await response.json()

        if (!cancelled) {
          setCpuDatapoints(
            Array.isArray(data.datapoints) ? data.datapoints : [],
          )
        }
      } catch (err) {
        console.error('CloudWatch CPU metrics:', err)

        if (!cancelled) {
          setCpuDatapoints([])
          setCpuError(err.message || 'Unable to load CPU metrics.')
        }
      } finally {
        if (!cancelled) {
          setCpuLoading(false)
        }
      }
    }

    loadCpuMetrics()

    return () => {
      cancelled = true
    }
  }, [
    selectedInstanceId,
    selectedHours,
    selectedRegion,
    cpuRefreshKey,
  ])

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
      setAvailableRegions([])
      setSelectedRegion('us-east-1')
      setSelectedInstanceId('')
      setCpuDatapoints([])
      setCpuError('')
      setBackendStatus('Disconnected')
      setError('')
      setResourceError('')
      setAwsError('')
      setRegionError('')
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

      setCpuRefreshKey((current) => current + 1)

      const regions = await loadAvailableRegions(accessToken)

      const region = regions.includes(selectedRegion)
        ? selectedRegion
        : regions[0] || selectedRegion

      setSelectedRegion(region)

      await Promise.all([
        loadResources(accessToken),
        loadAwsInstances(accessToken, region),
      ])
    } catch (err) {
      setResourceError(err.message)
    }
  }

  async function handleRegionChange(event) {
    const region = event.target.value

    setSelectedRegion(region)
    setAwsInstances([])
    setSelectedInstanceId('')
    setCpuDatapoints([])
    setCpuError('')
    setAwsError('')

    try {
      const session = await fetchAuthSession()
      const accessToken = session.tokens?.accessToken?.toString()

      if (!accessToken) {
        throw new Error('Access token is missing.')
      }

      await loadAwsInstances(accessToken, region)
    } catch (err) {
      setAwsError(err.message || 'Unable to load EC2 instances.')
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
            disabled={
              resourceLoading ||
              awsLoading ||
              cpuLoading ||
              regionLoading
            }
          >
            {resourceLoading ||
            awsLoading ||
            cpuLoading ||
            regionLoading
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
                      <tr
                        key={
                          resource.resource_id ||
                          resource.id ||
                          index
                        }
                      >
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
                AWS region: {selectedRegion}
              </p>
            </div>

            <div
              style={{
                display: 'grid',
                gap: '8px',
                justifyItems: 'end',
              }}
            >
              <label style={{ display: 'grid', gap: '5px' }}>
                <span className="metric-label">AWS region</span>

                <select
                  value={selectedRegion}
                  onChange={handleRegionChange}
                  disabled={
                    regionLoading ||
                    availableRegions.length === 0
                  }
                  style={{
                    padding: '9px',
                    borderRadius: '8px',
                    minWidth: '170px',
                  }}
                >
                  {availableRegions.length === 0 ? (
                    <option value={selectedRegion}>
                      {selectedRegion}
                    </option>
                  ) : (
                    availableRegions.map((region) => (
                      <option key={region} value={region}>
                        {region}
                      </option>
                    ))
                  )}
                </select>
              </label>

              <span className="resource-count">
                {awsInstances.length} instances
              </span>
            </div>
          </div>

          {regionError && (
            <div className="notice error-message" role="alert">
              AWS region list: {regionError}
            </div>
          )}

          {awsError && (
            <div className="notice error-message" role="alert">
              {awsError}
            </div>
          )}

          {awsLoading ? (
            <div className="empty-state">
              <p>Discovering AWS EC2 instances...</p>
            </div>
          ) : awsError ? (
            <div className="empty-state">
              <div className="empty-icon">!</div>
              <h3>EC2 discovery unavailable</h3>
              <p>
                Check AWS permissions and the selected region,
                then refresh.
              </p>
            </div>
          ) : awsInstances.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">☁</div>
              <h3>No EC2 instances found</h3>
              <p>
                AWS connection returned successfully, but no EC2
                instances were found in {selectedRegion}.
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

        <section className="content-card" id="monitoring">
          <div className="section-heading">
            <div>
              <p className="eyebrow">
                OBSERVABILITY · AMAZON CLOUDWATCH
              </p>
              <h2>EC2 CPU monitoring</h2>
              <p className="placeholder-text">
                CPU utilization for the selected EC2 instance ·{' '}
                {selectedRegion}
              </p>
            </div>

            <span className="resource-count">
              {cpuDatapoints.length} data points
            </span>
          </div>

          <div
            className="cpu-monitoring-controls"
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: '12px',
              margin: '18px 0',
            }}
          >
            <label
              style={{
                display: 'grid',
                gap: '6px',
                minWidth: '220px',
              }}
            >
              <span className="metric-label">EC2 instance</span>

              <select
                value={selectedInstanceId}
                onChange={(event) =>
                  setSelectedInstanceId(event.target.value)
                }
                disabled={
                  awsLoading ||
                  awsInstances.length === 0
                }
                style={{
                  padding: '10px',
                  borderRadius: '8px',
                  maxWidth: '100%',
                }}
              >
                {awsInstances.length === 0 ? (
                  <option value="">
                    No EC2 instances available
                  </option>
                ) : (
                  awsInstances.map((instance) => (
                    <option
                      key={instance.instance_id}
                      value={instance.instance_id}
                    >
                      {instance.name || 'Unnamed'} (
                      {instance.instance_id})
                    </option>
                  ))
                )}
              </select>
            </label>

            <label
              style={{
                display: 'grid',
                gap: '6px',
                minWidth: '140px',
              }}
            >
              <span className="metric-label">Time range</span>

              <select
                value={selectedHours}
                onChange={(event) =>
                  setSelectedHours(Number(event.target.value))
                }
                style={{
                  padding: '10px',
                  borderRadius: '8px',
                }}
              >
                <option value={1}>Last 1 hour</option>
                <option value={3}>Last 3 hours</option>
                <option value={6}>Last 6 hours</option>
                <option value={24}>Last 24 hours</option>
              </select>
            </label>
          </div>

          {cpuError && (
            <div className="notice error-message" role="alert">
              {cpuError}
            </div>
          )}

          {awsLoading || cpuLoading ? (
            <div className="empty-state">
              <p>
                {awsLoading
                  ? 'Loading EC2 instances...'
                  : 'Loading CloudWatch CPU metrics...'}
              </p>
            </div>
          ) : awsError ? (
            <div className="empty-state">
              <h3>EC2 discovery unavailable</h3>
              <p>
                Resolve the AWS EC2 discovery error before
                loading CPU metrics.
              </p>
            </div>
          ) : awsInstances.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">◉</div>
              <h3>No EC2 instance available for monitoring</h3>
              <p>
                AWS discovery returned zero instances in{' '}
                {selectedRegion}. CPU metrics will appear here
                when an EC2 instance is available. No sample
                values are being presented as live AWS data.
              </p>
            </div>
          ) : cpuDatapoints.length === 0 ? (
            <div className="empty-state">
              <h3>No CloudWatch datapoints returned</h3>
              <p>
                The instance was found, but CloudWatch returned
                no CPU data for this time range. Try a longer
                range or check whether the instance has
                published monitoring metrics.
              </p>
            </div>
          ) : (
            <>
              <div className="metrics-grid">
                <article className="metric-card">
                  <span className="metric-label">Latest CPU</span>
                  <strong>
                    {Number(
                      cpuDatapoints[
                        cpuDatapoints.length - 1
                      ].cpu_utilization,
                    ).toFixed(1)}
                    %
                  </strong>
                  <small>Most recent datapoint</small>
                </article>

                <article className="metric-card">
                  <span className="metric-label">Average CPU</span>
                  <strong>
                    {(
                      cpuDatapoints.reduce(
                        (total, point) =>
                          total +
                          Number(point.cpu_utilization || 0),
                        0,
                      ) / cpuDatapoints.length
                    ).toFixed(1)}
                    %
                  </strong>
                  <small>Selected time range</small>
                </article>

                <article className="metric-card">
                  <span className="metric-label">Peak CPU</span>
                  <strong>
                    {Math.max(
                      ...cpuDatapoints.map(
                        (point) =>
                          Number(point.cpu_utilization || 0),
                      ),
                    ).toFixed(1)}
                    %
                  </strong>
                  <small>Selected time range</small>
                </article>
              </div>

              <CpuChart datapoints={cpuDatapoints} />

              <p className="placeholder-text">
                Source: AWS CloudWatch · Metric: CPUUtilization ·
                Unit: Percent
              </p>
            </>
          )}
        </section>

        <section className="secondary-grid">
          <article className="content-card" id="cost">
            <p className="eyebrow">FINOPS</p>
            <h2>Cost intelligence</h2>
            <p className="placeholder-text">
              AWS cost analysis and anomaly detection are not
              connected yet.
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