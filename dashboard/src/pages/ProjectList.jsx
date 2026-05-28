import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '../api'

export default function ProjectList() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['projects'],
    queryFn: api.projects.list,
  })

  if (isLoading) return <p className="loading">Loading projects…</p>
  if (error) return <p className="error">Error: {error.message}</p>

  return (
    <div>
      <h1 style={{ marginBottom: 16, fontSize: 20, fontWeight: 700 }}>Projects</h1>
      {data?.length === 0 && (
        <p style={{ color: 'var(--text-muted)' }}>
          No projects yet. Run <code>mlvc init &lt;project-name&gt;</code> to create one.
        </p>
      )}
      <div style={{ display: 'grid', gap: 12 }}>
        {data?.map((p) => (
          <Link key={p.id} to={`/projects/${p.name}`} style={{ textDecoration: 'none' }}>
            <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <div style={{ fontWeight: 600, color: 'var(--blue)', marginBottom: 4 }}>{p.name}</div>
                {p.description && <div style={{ color: 'var(--text-muted)', fontSize: 13 }}>{p.description}</div>}
              </div>
              <div style={{ color: 'var(--text-muted)', fontSize: 12 }}>
                {new Date(p.created_at).toLocaleDateString()} · {p.created_by}
              </div>
            </div>
          </Link>
        ))}
      </div>
    </div>
  )
}
