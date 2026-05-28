import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import MetricSparkline from '../components/MetricSparkline'

export default function VersionList() {
  const { project } = useParams()
  const { data, isLoading, error } = useQuery({
    queryKey: ['versions', project],
    queryFn: () => api.versions.list(project),
  })

  if (isLoading) return <p className="loading">Loading versions…</p>
  if (error) return <p className="error">Error: {error.message}</p>

  const versions = data ?? []
  const metricNames = [...new Set(versions.flatMap((v) => Object.keys(v.metrics ?? {})))].sort()

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
        <div>
          <Link to="/" style={{ color: 'var(--text-muted)', fontSize: 13 }}>Projects</Link>
          <span style={{ color: 'var(--text-muted)', margin: '0 6px' }}>/</span>
          <span style={{ fontWeight: 700, fontSize: 20 }}>{project}</span>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <Link to={`/projects/${project}/query`}><button className="primary">✦ Ask AI</button></Link>
          <Link to={`/projects/${project}/drift`}><button>Drift events</button></Link>
        </div>
      </div>

      {versions.length === 0 ? (
        <p style={{ color: 'var(--text-muted)' }}>No versions yet. Run <code>mlvc commit</code> to add one.</p>
      ) : (
        <div className="card" style={{ padding: 0 }}>
          <table>
            <thead>
              <tr>
                <th>Version</th>
                <th>Message</th>
                <th>Author</th>
                <th>Date</th>
                {metricNames.map((m) => <th key={m}>{m}</th>)}
                <th>Trend</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {versions.map((v) => (
                <tr key={v.id}>
                  <td>
                    <Link to={`/projects/${project}/versions/${v.version_number}`}>
                      <span className="badge badge-blue">v{v.version_number}</span>
                    </Link>
                  </td>
                  <td style={{ maxWidth: 320 }}>
                    <span style={{ color: 'var(--text)', fontSize: 13 }}>{v.commit_message}</span>
                    <br />
                    <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{v.artifact_hash?.slice(0, 8)}</span>
                  </td>
                  <td style={{ color: 'var(--text-muted)' }}>{v.author}</td>
                  <td style={{ color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
                    {new Date(v.created_at).toLocaleDateString()}
                  </td>
                  {metricNames.map((m) => {
                    const val = v.metrics?.[m]
                    return <td key={m} style={{ fontFamily: 'monospace', fontSize: 13 }}>{val != null ? val.toFixed(4) : '—'}</td>
                  })}
                  <td>
                    {metricNames[0] && (
                      <MetricSparkline data={versions} metricName={metricNames[0]} />
                    )}
                  </td>
                  <td>
                    <Link to={`/projects/${project}/diff?v1=${v.version_number}&v2=${Math.max(1, v.version_number - 1)}`}>
                      <button style={{ fontSize: 12, padding: '3px 8px' }}>diff</button>
                    </Link>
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
