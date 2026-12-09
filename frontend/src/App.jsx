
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

const METRIC_INFO = {
  cpu_utilization: {
    label: 'CPU Utilization',
    description: 'Processor utilization',
    color: '#38bdf8',
  },
  network_in: {
    label: 'Network In',
    description: 'Incoming network traffic',
    color: '#22c55e',
  },
  network_out: {
    label: 'Network Out',
    description: 'Outgoing network traffic',
    color: '#a78bfa',
  },
  status_check_failed: {
    label: 'Status Check Failed',
    description: 'Combined EC2 status check failures',
    color: '#f97316',
  },
  status_check_failed_instance: {
    label: 'Instance Check Failed',
    description: 'Instance reachability failures',
    color: '#eab308',
  },
  status_check_failed_system: {
    label: 'System Check Failed',
    description: 'AWS system reachability failures',
    color: '#ef4444',
  },
}

function getResourceStatus(resource) {
  return String(resource.status || 'Unknown').toLowerCase()
}

function getHealthClass(status) {
  const value = String(status || 'unknown').toLowerCase()

  if (value === 'ok' || value === 'passed') return 'running'
  if (value === 'impaired' || value === 'failed') return 'critical'
  if (value === 'initializing' || value === 'insufficient-data') {
    return 'pending'
  }

  return 'unknown'
}

function formatDate(value) {
  if (!value) return '—'

  const date = new Date(value)

  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleString()
}

function formatMetricValue(value, unit) {
  const number = Number(value)

  if (!Number.isFinite(number)) return '—'

  if (unit === 'Percent') return `${number.toFixed(1)}%`
  if (unit === 'Bytes') {
    if (number >= 1024 ** 3) {
      return `${(number / 1024 ** 3).toFixed(2)} GB`
    }

    if (number >= 1024 ** 2) {
      return `${(number / 1024 ** 2).toFixed(2)} MB`
    }

    if (number >= 1024) {
      return `${(number / 1024).toFixed(2)} KB`
    }

    return `${number.toFixed(0)} Bytes`
  }

  return `${number.toFixed(0)}`
}

function MetricChart({ datapoints, unit, color, label }) {
  const width = 720
  const height = 230
  const padding = 42
  const chartWidth = width - padding * 2
  const chartHeight = height - padding * 2

  const values = datapoints.map((point) => Number(point.value) || 0)
  const maximum = Math.max(...values, 1)
  const minimum = Math.min(0, ...values)
  const range = maximum - minimum || 1

  const coordinates = datapoints.map((point, index) => {
    const value = Number(point.value) || 0
    const x = padding + (
      datapoints.length === 1
        ? chartWidth / 2
        : (index / (datapoints.length - 1)) * chartWidth
    )
    const y = padding + chartHeight - (
      ((value - minimum) / range) * chartHeight
    )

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
      : date.toLocaleTimeString([], {
        hour: '2-digit',
        minute: '2-digit',
      })
  }

  return (
    <div className="cpu-chart-container">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`${label} over time`}
        style={{ width: '100%', height: 'auto', display: 'block' }}
      >
        {[0, 1, 2, 3, 4].map((step) => {
          const y = padding + (step / 4) * chartHeight
          const value = maximum - (step / 4) * range

          return (
            <g key={step}>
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
                x={padding - 9}
                y={y + 4}
                textAnchor="end"
                fontSize="10"
                fill="currentColor"
                opacity="0.7"
              >
                {unit === 'Percent'
                  ? `${value.toFixed(0)}%`
                  : formatMetricValue(value, unit)}
              </text>
            </g>
          )
        })}

        {coordinates.length > 1 && (
          <polyline
            points={linePoints}
            fill="none"
            stroke={color}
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
            fill={color}
          >
            <title>
              {`${formatMetricValue(point.value, unit)} at ${formatTime(point.timestamp)}`}
            </title>
          </circle>
        ))}
      </svg>

      <div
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
  const [instanceDetails, setInstanceDetails] = useState(null)
  const [detailsLoading, setDetailsLoading] = useState(false)
  const [detailsError, setDetailsError] = useState('')

  const [instanceStatus, setInstanceStatus] = useState(null)
  const [statusLoading, setStatusLoading] = useState(false)
  const [statusError, setStatusError] = useState('')
  const [statusRefreshKey, setStatusRefreshKey] = useState(0)

  // Day 21: Multi-metric CloudWatch monitoring
  const [selectedHours, setSelectedHours] = useState(1)
  const [cloudwatchMetrics, setCloudwatchMetrics] = useState({})
  const [monitoringInfo, setMonitoringInfo] = useState(null)
  const [metricsLoading, setMetricsLoading] = useState(false)
  const [metricsError, setMetricsError] = useState('')
  const [metricsRefreshKey, setMetricsRefreshKey] = useState(0)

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

  const loadAwsRegions = useCallback(async (
    accessToken,
    preferredRegion = 'us-east-1',
  ) => {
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

      const nextRegion = regions.includes(preferredRegion)
        ? preferredRegion
        : regions.includes('us-east-1')
          ? 'us-east-1'
          : regions[0] || 'us-east-1'

      setSelectedRegion(nextRegion)
      return nextRegion
    } catch (err) {
      console.error('AWS region loading:', err)
      setRegionError(err.message || 'Unable to load AWS regions.')
      setAvailableRegions([])
      setSelectedRegion('us-east-1')
      return 'us-east-1'
    } finally {
      setRegionLoading(false)
    }
  }, [])

  const loadAwsInstances = useCallback(async (accessToken, region) => {
    setAwsLoading(true)
    setAwsError('')

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/resources/aws/ec2?region=${encodeURIComponent(region)}`,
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

        const [, region] = await Promise.all([
          loadResources(accessToken),
          loadAwsRegions(accessToken),
        ])

        await loadAwsInstances(accessToken, region)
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
  }, [loadResources, loadAwsRegions, loadAwsInstances])

  // Day 21: Load all six CloudWatch metrics from the multi-metric API.
  useEffect(() => {
    let cancelled = false

    async function loadCloudwatchMetrics() {
      if (!selectedInstanceId) {
        setCloudwatchMetrics({})
        setMonitoringInfo(null)
        setMetricsError('')
        setMetricsLoading(false)
        return
      }

      setMetricsLoading(true)
      setMetricsError('')
      setCloudwatchMetrics({})
      setMonitoringInfo(null)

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
          `${API_BASE_URL}/api/v1/resources/aws/ec2/${encodeURIComponent(selectedInstanceId)}/metrics?${query}`,
          {
            headers: {
              Authorization: `Bearer ${accessToken}`,
              Accept: 'application/json',
            },
          },
        )

        if (!response.ok) {
          throw new Error(
            `CloudWatch metrics API failed (${response.status}).`,
          )
        }

        const data = await response.json()

        if (!cancelled) {
          setCloudwatchMetrics(data.metrics || {})
          setMonitoringInfo(data.monitoring || null)
        }
      } catch (err) {
        console.error('CloudWatch multi-metric loading:', err)

        if (!cancelled) {
          setCloudwatchMetrics({})
          setMonitoringInfo(null)
          setMetricsError(
            err.message || 'Unable to load CloudWatch metrics.',
          )
        }
      } finally {
        if (!cancelled) {
          setMetricsLoading(false)
        }
      }
    }

    loadCloudwatchMetrics()

    return () => {
      cancelled = true
    }
  }, [
    selectedInstanceId,
    selectedRegion,
    selectedHours,
    metricsRefreshKey,
  ])

  // EC2 instance details
  useEffect(() => {
    let cancelled = false

    async function loadInstanceDetails() {
      if (!selectedInstanceId) {
        setInstanceDetails(null)
        setDetailsError('')
        setDetailsLoading(false)
        return
      }

      setDetailsLoading(true)
      setDetailsError('')

      try {
        const session = await fetchAuthSession()
        const accessToken = session.tokens?.accessToken?.toString()

        if (!accessToken) {
          throw new Error('Access token is missing.')
        }

        const query = new URLSearchParams({ region: selectedRegion })

        const response = await fetch(
          `${API_BASE_URL}/api/v1/resources/aws/ec2/${encodeURIComponent(selectedInstanceId)}?${query}`,
          {
            headers: {
              Authorization: `Bearer ${accessToken}`,
              Accept: 'application/json',
            },
          },
        )

        if (!response.ok) {
          throw new Error(
            `EC2 instance details API failed (${response.status}).`,
          )
        }

        const data = await response.json()

        if (!cancelled) {
          setInstanceDetails(data.instance || null)
        }
      } catch (err) {
        console.error('EC2 instance details:', err)

        if (!cancelled) {
          setInstanceDetails(null)
          setDetailsError(
            err.message || 'Unable to load EC2 instance details.',
          )
        }
      } finally {
        if (!cancelled) {
          setDetailsLoading(false)
        }
      }
    }

    loadInstanceDetails()

    return () => {
      cancelled = true
    }
  }, [selectedInstanceId, selectedRegion])

  // Day 20: EC2 system and instance status checks
  useEffect(() => {
    let cancelled = false

    async function loadInstanceStatus() {
      if (!selectedInstanceId) {
        setInstanceStatus(null)
        setStatusError('')
        setStatusLoading(false)
        return
      }

      setStatusLoading(true)
      setStatusError('')
      setInstanceStatus(null)

      try {
        const session = await fetchAuthSession()
        const accessToken = session.tokens?.accessToken?.toString()

        if (!accessToken) {
          throw new Error('Access token is missing.')
        }

        const query = new URLSearchParams({
          region: selectedRegion,
        })

        const response = await fetch(
          `${API_BASE_URL}/api/v1/resources/aws/ec2/${encodeURIComponent(selectedInstanceId)}/status?${query}`,
          {
            headers: {
              Authorization: `Bearer ${accessToken}`,
              Accept: 'application/json',
            },
          },
        )

        if (!response.ok) {
          throw new Error(
            `EC2 status checks API failed (${response.status}).`,
          )
        }

        const data = await response.json()

        if (!cancelled) {
          setInstanceStatus(data.instance_status || null)
        }
      } catch (err) {
        console.error('EC2 status checks:', err)

        if (!cancelled) {
          setInstanceStatus(null)
          setStatusError(
            err.message || 'Unable to load EC2 status checks.',
          )
        }
      } finally {
        if (!cancelled) {
          setStatusLoading(false)
        }
      }
    }

    loadInstanceStatus()

    return () => {
      cancelled = true
    }
  }, [selectedInstanceId, selectedRegion, statusRefreshKey])

  async function handleRegionChange(event) {
    const region = event.target.value

    setSelectedRegion(region)
    setSelectedInstanceId('')
    setInstanceDetails(null)
    setDetailsError('')
    setInstanceStatus(null)
    setStatusError('')
    setCloudwatchMetrics({})
    setMonitoringInfo(null)
    setMetricsError('')

    try {
      const session = await fetchAuthSession()
      const accessToken = session.tokens?.accessToken?.toString()

      if (!accessToken) {
        throw new Error('Access token is missing.')
      }

      await loadAwsInstances(accessToken, region)
    } catch (err) {
      setAwsError(
        err.message || 'Unable to load EC2 instances for this region.',
      )
    }
  }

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
      setInstanceDetails(null)
      setDetailsError('')
      setInstanceStatus(null)
      setStatusError('')
      setSelectedInstanceId('')
      setCloudwatchMetrics({})
      setMonitoringInfo(null)
      setMetricsError('')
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

      setMetricsRefreshKey((current) => current + 1)
      setStatusRefreshKey((current) => current + 1)

      const [, region] = await Promise.all([
        loadResources(accessToken),
        loadAwsRegions(accessToken, selectedRegion),
      ])

      await loadAwsInstances(accessToken, region)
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

  const metricKeys = Object.keys(METRIC_INFO)

  const hasMetricDatapoints = metricKeys.some(
    (key) => Array.isArray(cloudwatchMetrics[key]) &&
      cloudwatchMetrics[key].length > 0,
  )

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
              metricsLoading ||
              statusLoading
            }
          >
            {resourceLoading || awsLoading || metricsLoading || statusLoading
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

        {/* Registered resources */}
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

        {/* AWS EC2 discovery */}
        <section className="content-card" id="aws-ec2">
          <div className="section-heading">
            <div>
              <p className="eyebrow">AWS CLOUD DISCOVERY</p>
              <h2>EC2 Instances</h2>
              <label
                className="region-selector"
                style={{
                  display: 'grid',
                  gap: '6px',
                  marginTop: '12px',
                  maxWidth: '280px',
                }}
              >
                <span className="metric-label">AWS region</span>
                <select
                  value={selectedRegion}
                  onChange={handleRegionChange}
                  disabled={
                    regionLoading ||
                    awsLoading ||
                    availableRegions.length === 0
                  }
                  style={{
                    padding: '10px',
                    borderRadius: '8px',
                    maxWidth: '100%',
                  }}
                >
                  {availableRegions.length === 0 ? (
                    <option value="us-east-1">us-east-1 (fallback)</option>
                  ) : (
                    availableRegions.map((region) => (
                      <option key={region} value={region}>
                        {region}
                      </option>
                    ))
                  )}
                </select>
              </label>
            </div>
            <span className="resource-count">
              {awsInstances.length} instances
            </span>
          </div>

          {regionError && (
            <div className="notice error-message" role="alert">
              {regionError}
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
                    <th>Details</th>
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
                      <td>{instance.availability_zone || 'Unknown'}</td>
                      <td>
                        <button
                          type="button"
                          className="refresh-button"
                          onClick={() =>
                            setSelectedInstanceId(instance.instance_id)
                          }
                        >
                          View details
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* EC2 instance details */}
        <section className="content-card" id="ec2-instance-details">
          <div className="section-heading">
            <div>
              <p className="eyebrow">EC2 RESOURCE INTELLIGENCE</p>
              <h2>Instance details</h2>
              <p className="placeholder-text">
                Read-only configuration and network information · {selectedRegion}
              </p>
            </div>
            <span className="resource-count">
              {selectedInstanceId || 'No instance selected'}
            </span>
          </div>

          {detailsLoading ? (
            <div className="empty-state">
              <p>Loading EC2 instance details...</p>
            </div>
          ) : detailsError ? (
            <div className="notice error-message" role="alert">
              {detailsError}
            </div>
          ) : !instanceDetails ? (
            <div className="empty-state">
              <h3>No instance details available</h3>
              <p>
                Select an EC2 instance above to inspect its configuration.
                If the selected AWS region has no instances, this panel
                remains empty.
              </p>
            </div>
          ) : (
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                gap: '18px',
              }}
            >
              <article className="metric-card">
                <span className="metric-label">Instance identity</span>
                <strong style={{ fontSize: '16px' }}>
                  {instanceDetails.name || 'Unnamed'}
                </strong>
                <small>{instanceDetails.instance_id}</small>
                <small>{instanceDetails.instance_type || 'Unknown type'}</small>
                <small>State: {instanceDetails.state || 'Unknown'}</small>
              </article>

              <article className="metric-card">
                <span className="metric-label">Placement & platform</span>
                <strong style={{ fontSize: '16px' }}>
                  {instanceDetails.availability_zone || '—'}
                </strong>
                <small>Architecture: {instanceDetails.architecture || '—'}</small>
                <small>
                  Platform: {instanceDetails.platform_details ||
                    instanceDetails.platform ||
                    'Linux/UNIX or unspecified'}
                </small>
                <small>
                  Launch time: {formatDate(instanceDetails.launch_time)}
                </small>
              </article>

              <article className="metric-card">
                <span className="metric-label">Network</span>
                <small>Private IP: {instanceDetails.private_ip_address || '—'}</small>
                <small>Public IP: {instanceDetails.public_ip_address || '—'}</small>
                <small>Private DNS: {instanceDetails.private_dns_name || '—'}</small>
                <small>Public DNS: {instanceDetails.public_dns_name || '—'}</small>
              </article>

              <article className="metric-card">
                <span className="metric-label">Network placement</span>
                <small>VPC: {instanceDetails.vpc_id || '—'}</small>
                <small>Subnet: {instanceDetails.subnet_id || '—'}</small>
                <small>Key pair: {instanceDetails.key_name || '—'}</small>
                <small>Monitoring: {instanceDetails.monitoring_state || '—'}</small>
                <small>
                  Root device: {instanceDetails.root_device_type || '—'}{' '}
                  {instanceDetails.root_device_name || ''}
                </small>
              </article>

              <article
                className="metric-card"
                style={{ gridColumn: '1 / -1' }}
              >
                <span className="metric-label">Security groups</span>
                {instanceDetails.security_groups?.length ? (
                  <ul style={{ margin: '10px 0 0', paddingLeft: '20px' }}>
                    {instanceDetails.security_groups.map((group) => (
                      <li key={group.group_id || group.group_name}>
                        {group.group_name || 'Unnamed'} (
                        {group.group_id || 'No ID'})
                      </li>
                    ))}
                  </ul>
                ) : (
                  <small>No security groups returned.</small>
                )}
              </article>

              <article
                className="metric-card"
                style={{ gridColumn: '1 / -1' }}
              >
                <span className="metric-label">Resource tags</span>
                {Object.keys(instanceDetails.tags || {}).length ? (
                  <div
                    style={{
                      display: 'flex',
                      flexWrap: 'wrap',
                      gap: '8px',
                      marginTop: '10px',
                    }}
                  >
                    {Object.entries(instanceDetails.tags).map(([key, value]) => (
                      <span key={key} className="resource-count">
                        {key}: {value}
                      </span>
                    ))}
                  </div>
                ) : (
                  <small>No tags assigned.</small>
                )}
              </article>
            </div>
          )}
        </section>

        {/* Day 20: EC2 health status checks */}
        <section className="content-card" id="ec2-health">
          <div className="section-heading">
            <div>
              <p className="eyebrow">AWS EC2 · INFRASTRUCTURE HEALTH</p>
              <h2>EC2 Status Checks</h2>
              <p className="placeholder-text">
                AWS system and instance reachability checks · {selectedRegion}
              </p>
            </div>

            <span className="resource-count">
              {selectedInstanceId || 'No instance selected'}
            </span>
          </div>

          {statusLoading ? (
            <div className="empty-state">
              <p>Retrieving EC2 status checks from AWS...</p>
            </div>
          ) : statusError ? (
            <div className="notice error-message" role="alert">
              {statusError}
            </div>
          ) : !selectedInstanceId ? (
            <div className="empty-state">
              <h3>No EC2 instance selected</h3>
              <p>
                Select an EC2 instance to retrieve its system and instance
                status checks.
              </p>
            </div>
          ) : !instanceStatus ? (
            <div className="empty-state">
              <h3>No status information returned</h3>
              <p>
                AWS did not return status information for this instance.
                Check the instance state and try refreshing.
              </p>
            </div>
          ) : (
            <>
              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                  gap: '18px',
                }}
              >
                <article className="metric-card">
                  <span className="metric-label">System status</span>
                  <strong style={{ fontSize: '22px' }}>
                    {instanceStatus.system_status?.status || 'Unknown'}
                  </strong>
                  <small>AWS infrastructure health</small>
                  <span
                    className={`status-badge ${getHealthClass(instanceStatus.system_status?.status)}`}
                  >
                    {instanceStatus.system_status?.status || 'Unknown'}
                  </span>
                </article>

                <article className="metric-card">
                  <span className="metric-label">Instance status</span>
                  <strong style={{ fontSize: '22px' }}>
                    {instanceStatus.instance_status?.status || 'Unknown'}
                  </strong>
                  <small>EC2 instance reachability health</small>
                  <span
                    className={`status-badge ${getHealthClass(instanceStatus.instance_status?.status)}`}
                  >
                    {instanceStatus.instance_status?.status || 'Unknown'}
                  </span>
                </article>

                <article className="metric-card">
                  <span className="metric-label">EC2 state</span>
                  <strong style={{ fontSize: '22px' }}>
                    {instanceStatus.instance_state?.name || 'Unknown'}
                  </strong>
                  <small>
                    State code: {instanceStatus.instance_state?.code ?? '—'}
                  </small>
                  <small>
                    Availability zone: {instanceStatus.availability_zone || '—'}
                  </small>
                </article>
              </div>

              <div style={{ marginTop: '24px' }}>
                <h3>System check details</h3>

                {instanceStatus.system_status?.details?.length ? (
                  <div className="table-wrapper">
                    <table className="resource-table">
                      <thead>
                        <tr>
                          <th>Check</th>
                          <th>Result</th>
                        </tr>
                      </thead>
                      <tbody>
                        {instanceStatus.system_status.details.map((detail, index) => (
                          <tr key={`system-${detail.name || index}`}>
                            <td>{detail.name || 'Unknown check'}</td>
                            <td>
                              <span className={`status-badge ${getHealthClass(detail.status)}`}>
                                {detail.status || 'Unknown'}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="placeholder-text">
                    No system check details were returned.
                  </p>
                )}
              </div>

              <div style={{ marginTop: '24px' }}>
                <h3>Instance check details</h3>

                {instanceStatus.instance_status?.details?.length ? (
                  <div className="table-wrapper">
                    <table className="resource-table">
                      <thead>
                        <tr>
                          <th>Check</th>
                          <th>Result</th>
                        </tr>
                      </thead>
                      <tbody>
                        {instanceStatus.instance_status.details.map((detail, index) => (
                          <tr key={`instance-${detail.name || index}`}>
                            <td>{detail.name || 'Unknown check'}</td>
                            <td>
                              <span className={`status-badge ${getHealthClass(detail.status)}`}>
                                {detail.status || 'Unknown'}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="placeholder-text">
                    No instance check details were returned.
                  </p>
                )}
              </div>

              <div style={{ marginTop: '24px' }}>
                <h3>Scheduled events</h3>

                {instanceStatus.events?.length ? (
                  <div className="table-wrapper">
                    <table className="resource-table">
                      <thead>
                        <tr>
                          <th>Event</th>
                          <th>Description</th>
                          <th>Not before</th>
                          <th>Not after</th>
                        </tr>
                      </thead>
                      <tbody>
                        {instanceStatus.events.map((event, index) => (
                          <tr key={`${event.code || 'event'}-${index}`}>
                            <td>{event.code || 'AWS event'}</td>
                            <td>{event.description || '—'}</td>
                            <td>{formatDate(event.not_before)}</td>
                            <td>{formatDate(event.not_after)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="placeholder-text">
                    AWS returned no scheduled events for this instance.
                  </p>
                )}
              </div>
            </>
          )}
        </section>

        {/* Day 21: Multi-metric CloudWatch monitoring */}
        <section className="content-card" id="monitoring">
          <div className="section-heading">
            <div>
              <p className="eyebrow">OBSERVABILITY · AMAZON CLOUDWATCH</p>
              <h2>EC2 Detailed Monitoring</h2>
              <p className="placeholder-text">
                CPU, network and infrastructure health metrics · {selectedRegion}
              </p>
            </div>

            <span className="resource-count">
              {metricKeys.reduce(
                (total, key) => total + (cloudwatchMetrics[key]?.length || 0),
                0,
              )} data points
            </span>
          </div>

          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: '12px',
              margin: '18px 0',
            }}
          >
            <label style={{ display: 'grid', gap: '6px', minWidth: '220px' }}>
              <span className="metric-label">EC2 instance</span>
              <select
                value={selectedInstanceId}
                onChange={(event) => setSelectedInstanceId(event.target.value)}
                disabled={awsLoading || awsInstances.length === 0}
                style={{
                  padding: '10px',
                  borderRadius: '8px',
                  maxWidth: '100%',
                }}
              >
                {awsInstances.length === 0 ? (
                  <option value="">No EC2 instances available</option>
                ) : (
                  awsInstances.map((instance) => (
                    <option
                      key={instance.instance_id}
                      value={instance.instance_id}
                    >
                      {instance.name || 'Unnamed'} ({instance.instance_id})
                    </option>
                  ))
                )}
              </select>
            </label>

            <label style={{ display: 'grid', gap: '6px', minWidth: '140px' }}>
              <span className="metric-label">Time range</span>
              <select
                value={selectedHours}
                onChange={(event) =>
                  setSelectedHours(Number(event.target.value))
                }
                style={{ padding: '10px', borderRadius: '8px' }}
              >
                <option value={1}>Last 1 hour</option>
                <option value={3}>Last 3 hours</option>
                <option value={6}>Last 6 hours</option>
                <option value={24}>Last 24 hours</option>
              </select>
            </label>
          </div>

          {monitoringInfo && (
            <div
              className="notice"
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                gap: '12px',
                alignItems: 'center',
              }}
            >
              <strong>Monitoring configuration:</strong>
              <span>
                {monitoringInfo.detailed_monitoring
                  ? 'Detailed monitoring enabled'
                  : monitoringInfo.state === 'disabled'
                    ? 'Basic monitoring'
                    : `Monitoring state: ${monitoringInfo.state}`}
              </span>
              <span>
                Metric period: {monitoringInfo.metric_period_seconds} seconds
              </span>
            </div>
          )}

          {metricsError && (
            <div className="notice error-message" role="alert">
              {metricsError}
            </div>
          )}

          {metricsLoading || awsLoading ? (
            <div className="empty-state">
              <p>
                {awsLoading
                  ? 'Loading EC2 instances...'
                  : 'Loading CloudWatch metrics...'}
              </p>
            </div>
          ) : awsError ? (
            <div className="empty-state">
              <h3>EC2 discovery unavailable</h3>
              <p>
                Resolve the AWS EC2 discovery error before loading CloudWatch
                metrics.
              </p>
            </div>
          ) : !selectedInstanceId ? (
            <div className="empty-state">
              <h3>No EC2 instance selected</h3>
              <p>
                Select an EC2 instance to retrieve its CloudWatch metrics.
              </p>
            </div>
          ) : metricsError ? (
            <div className="empty-state">
              <h3>CloudWatch metrics unavailable</h3>
              <p>
                The metrics request failed. Review the error above and retry
                after resolving the issue.
              </p>
              <button
                className="refresh-button"
                onClick={() => setMetricsRefreshKey((current) => current + 1)}
              >
                Retry metrics
              </button>
            </div>
          ) : !hasMetricDatapoints ? (
            <div className="empty-state">
              <div className="empty-icon">◉</div>
              <h3>No CloudWatch datapoints returned</h3>
              <p>
                No datapoints were returned for this instance in the selected
                time range. This is not the same as a zero metric value.
                Check instance activity, monitoring configuration and
                CloudWatch metric availability.
              </p>
            </div>
          ) : (
            <>
              <div className="metrics-grid">
                {metricKeys.map((key) => {
                  const points = cloudwatchMetrics[key] || []
                  const info = METRIC_INFO[key]
                  const latestPoint = points[points.length - 1]

                  return (
                    <article className="metric-card" key={key}>
                      <span className="metric-label">{info.label}</span>
                      <strong>
                        {latestPoint
                          ? formatMetricValue(
                            latestPoint.value,
                            latestPoint.unit,
                          )
                          : '—'}
                      </strong>
                      <small>{info.description}</small>
                      <small>
                        {points.length} datapoints
                      </small>
                    </article>
                  )
                })}
              </div>

              {metricKeys.map((key) => {
                const points = cloudwatchMetrics[key] || []
                const info = METRIC_INFO[key]

                if (points.length === 0) {
                  return (
                    <div key={key} style={{ marginTop: '24px' }}>
                      <h3>{info.label}</h3>
                      <p className="placeholder-text">
                        No datapoints returned for this metric.
                      </p>
                    </div>
                  )
                }

                const latestPoint = points[points.length - 1]
                const numericValues = points
                  .map((point) => Number(point.value))
                  .filter(Number.isFinite)

                const average = numericValues.reduce(
                  (total, value) => total + value,
                  0,
                ) / numericValues.length

                const peak = Math.max(...numericValues)
                const unit = latestPoint.unit

                return (
                  <div key={key} style={{ marginTop: '30px' }}>
                    <div className="section-heading">
                      <div>
                        <h3>{info.label}</h3>
                        <p className="placeholder-text">
                          {info.description} · {unit}
                        </p>
                      </div>
                      <span className="resource-count">
                        {points.length} points
                      </span>
                    </div>

                    <div className="metrics-grid">
                      <article className="metric-card">
                        <span className="metric-label">Latest</span>
                        <strong>
                          {formatMetricValue(latestPoint.value, unit)}
                        </strong>
                        <small>Most recent datapoint</small>
                      </article>

                      <article className="metric-card">
                        <span className="metric-label">Average</span>
                        <strong>
                          {formatMetricValue(average, unit)}
                        </strong>
                        <small>Selected time range</small>
                      </article>

                      <article className="metric-card">
                        <span className="metric-label">Peak</span>
                        <strong>
                          {formatMetricValue(peak, unit)}
                        </strong>
                        <small>Selected time range</small>
                      </article>
                    </div>

                    <MetricChart
                      datapoints={points}
                      unit={unit}
                      color={info.color}
                      label={info.label}
                    />

                    <p className="placeholder-text">
                      Source: AWS CloudWatch · {info.label} · {unit}
                    </p>
                  </div>
                )
              })}
            </>
          )}
        </section>

        <section className="secondary-grid">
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
