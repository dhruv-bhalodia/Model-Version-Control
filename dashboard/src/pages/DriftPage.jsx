import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'

export default function DriftPage() {
  const { project } = useParams()
  const { data, isLoading, error } = useQuery({
    queryKey: ['drift', project],
    queryFn: () => api.drift.list(project),
  })

  if (isLoading) return <p className="loading">Loading drift events…</p>
  if (error) return <p className="error">Error: {error.message}</p>

  const events = data ?? []

  return (
    <div>
      <div style={{ marginBottom: 16, fontSize: 13, color: 'var(--text-muted)' }}>
        <Link to="/">Projects</Link> / <Link to={`/projects/${project}`}>{project}</Link> / drift
      </div>
      <h1 style={{ fontSize: 20, fontWeight: 700, marginBottom: 16 }}>Drift Events</h1>

      {events.length === 0 ? (
        <p style={{ color: 'var(--text-muted)' }}>No drift events recorded. The monitoring sidecar hasn't detected any issues yet.</p>
      ) : (
        <div className="card" style={{ padding: 0 }}>
          <table>
            <thead>
              <tr>
                <th>Version</th>
                <th>Type</th>
                <th>Feature</th>
                <th>Test</th>
                <th>Score / Threshold</th>
                <th>Detected</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {events.map((e) => (
                <tr key={e.id}>
                  <td><Link to={`/projects/${project}/versions/${e.version_number}`}>v{e.version_number}</Link></td>
                  <td>
                    <span className={e.drift_type === 'data_drift' ? 'badge badge-blue' : 'badge badge-red'}>
                      {e.drift_type.replace('_', ' ')}
                    </span>
                  </td>
                  <td style={{ fontFamily: 'monospace', fontSize: 12 }}>{e.feature_name ?? '—'}</td>
                  <td style={{ color: 'var(--text-muted)' }}>{e.test_name}</td>
                  <td style={{ fontFamily: 'monospace', fontSize: 12 }}>
                    <span className="negative">{e.test_value?.toFixed(4)}</span>
                    <span style={{ color: 'var(--text-muted)' }}> / {e.threshold?.toFixed(4)}</span>
                  </td>
                  <td style={{ color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
                    {new Date(e.detected_at).toLocaleString()}
                  </td>
                  <td>
                    {e.resolved_at
                      ? <span className="badge badge-green">Resolved</span>
                      : <span className="badge badge-red">Active</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
