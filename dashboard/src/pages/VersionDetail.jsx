import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'

export default function VersionDetail() {
  const { project, version } = useParams()
  const { data: v, isLoading, error } = useQuery({
    queryKey: ['version', project, version],
    queryFn: () => api.versions.get(project, version),
  })

  if (isLoading) return <p className="loading">Loading…</p>
  if (error) return <p className="error">Error: {error.message}</p>

  return (
    <div>
      <div style={{ marginBottom: 16, fontSize: 13, color: 'var(--text-muted)' }}>
        <Link to="/">Projects</Link> / <Link to={`/projects/${project}`}>{project}</Link> / v{v.version_number}
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <span className="badge badge-blue" style={{ fontSize: 16, padding: '4px 12px' }}>v{v.version_number}</span>
        <span style={{ fontWeight: 600, fontSize: 18 }}>{v.commit_message}</span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
        <div className="card">
          <h3 style={{ marginBottom: 12, fontSize: 14, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '.05em' }}>Details</h3>
          <Row label="Author" value={v.author} />
          <Row label="Date" value={new Date(v.created_at).toLocaleString()} />
          <Row label="Format" value={v.artifact_format} />
          <Row label="Size" value={humanSize(v.artifact_size)} />
          <Row label="Hash" value={<code style={{ fontSize: 12 }}>{v.artifact_hash?.slice(0, 16)}…</code>} />
        </div>

        <div className="card">
          <h3 style={{ marginBottom: 12, fontSize: 14, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '.05em' }}>Metrics</h3>
          {Object.keys(v.metrics ?? {}).length === 0
            ? <span style={{ color: 'var(--text-muted)' }}>No metrics recorded.</span>
            : Object.entries(v.metrics).sort().map(([k, val]) => (
              <Row key={k} label={k} value={<span style={{ fontFamily: 'monospace' }}>{val.toFixed(4)}</span>} />
            ))}
        </div>
      </div>

      <div style={{ display: 'flex', gap: 8 }}>
        <Link to={`/projects/${project}/diff?v1=${Math.max(1, v.version_number - 1)}&v2=${v.version_number}`}>
          <button className="primary">Compare with previous</button>
        </Link>
        <Link to={`/projects/${project}`}><button>← All versions</button></Link>
      </div>
    </div>
  )
}

function Row({ label, value }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0', borderBottom: '1px solid var(--border)' }}>
      <span style={{ color: 'var(--text-muted)' }}>{label}</span>
      <span>{value}</span>
    </div>
  )
}

function humanSize(bytes) {
  if (!bytes) return '—'
  for (const unit of ['B', 'KB', 'MB', 'GB']) {
    if (bytes < 1024) return `${bytes.toFixed(1)} ${unit}`
    bytes /= 1024
  }
  return `${bytes.toFixed(1)} TB`
}
