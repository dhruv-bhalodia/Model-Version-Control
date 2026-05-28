import { useQuery } from '@tanstack/react-query'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useState } from 'react'
import { api } from '../api'

export default function DiffPage() {
  const { project } = useParams()
  const [params, setParams] = useSearchParams()
  const [v1, setV1] = useState(params.get('v1') || '')
  const [v2, setV2] = useState(params.get('v2') || '')
  const [comparing, setComparing] = useState(!!(params.get('v1') && params.get('v2')))

  const { data: diff, isLoading, error } = useQuery({
    queryKey: ['diff', project, v1, v2],
    queryFn: () => api.versions.diff(project, v1, v2),
    enabled: comparing && !!v1 && !!v2,
  })

  function handleCompare() {
    setParams({ v1, v2 })
    setComparing(true)
  }

  return (
    <div>
      <div style={{ marginBottom: 16, fontSize: 13, color: 'var(--text-muted)' }}>
        <Link to="/">Projects</Link> / <Link to={`/projects/${project}`}>{project}</Link> / diff
      </div>
      <h1 style={{ fontSize: 20, fontWeight: 700, marginBottom: 16 }}>Compare Versions</h1>

      <div style={{ display: 'flex', gap: 8, marginBottom: 24 }}>
        <input placeholder="v1 (e.g. 2)" value={v1} onChange={e => setV1(e.target.value)} style={{ width: 100 }} />
        <span style={{ alignSelf: 'center', color: 'var(--text-muted)' }}>→</span>
        <input placeholder="v2 (e.g. 3)" value={v2} onChange={e => setV2(e.target.value)} style={{ width: 100 }} />
        <button className="primary" onClick={handleCompare}>Compare</button>
      </div>

      {isLoading && <p className="loading">Comparing…</p>}
      {error && <p className="error">Error: {error.message}</p>}

      {diff && (
        <>
          {diff.is_precision_recall_tradeoff && (
            <div className="card" style={{ borderColor: 'var(--yellow)', marginBottom: 16 }}>
              <strong style={{ color: 'var(--yellow)' }}>⚠ Precision/Recall tradeoff detected.</strong>
              <p style={{ marginTop: 4, color: 'var(--text-muted)', fontSize: 13 }}>
                This pattern typically indicates a decision threshold change, not model degradation.
              </p>
            </div>
          )}

          <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
            {diff.improvement_count > 0 && <span className="badge badge-green">↑ {diff.improvement_count} improved</span>}
            {diff.regression_count > 0  && <span className="badge badge-red">↓ {diff.regression_count} regressed</span>}
          </div>

          <div className="card" style={{ padding: 0, marginBottom: 16 }}>
            <table>
              <thead>
                <tr>
                  <th>Metric</th>
                  <th>v{v1}</th>
                  <th>v{v2}</th>
                  <th>Delta</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {diff.metrics.map((m) => (
                  <tr key={m.name}>
                    <td style={{ fontWeight: 600 }}>{m.name}</td>
                    <td style={{ fontFamily: 'monospace' }}>{m.v1 != null ? m.v1.toFixed(4) : '—'}</td>
                    <td style={{ fontFamily: 'monospace' }}>{m.v2 != null ? m.v2.toFixed(4) : '—'}</td>
                    <td style={{ fontFamily: 'monospace' }} className={deltaClass(m)}>
                      {m.delta != null ? (m.delta >= 0 ? '+' : '') + m.delta.toFixed(4) : '—'}
                    </td>
                    <td>{statusBadge(m)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {(diff.features_added.length > 0 || diff.features_removed.length > 0) && (
            <div className="card" style={{ marginBottom: 16 }}>
              <h3 style={{ marginBottom: 8, fontSize: 14 }}>Feature Changes</h3>
              {diff.features_added.map(f => <div key={f} className="positive">+ {f}</div>)}
              {diff.features_removed.map(f => <div key={f} className="negative">- {f}</div>)}
            </div>
          )}

          {Object.keys(diff.hyperparams_changed ?? {}).length > 0 && (
            <div className="card">
              <h3 style={{ marginBottom: 8, fontSize: 14 }}>Hyperparameter Changes</h3>
              {Object.entries(diff.hyperparams_changed).map(([k, [old, nw]]) => (
                <div key={k} style={{ fontSize: 13, padding: '2px 0' }}>
                  <strong>{k}</strong>: <span style={{ color: 'var(--red)' }}>{String(old)}</span> → <span style={{ color: 'var(--green)' }}>{String(nw)}</span>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}

function deltaClass(m) {
  if (m.is_regression === true) return 'negative'
  if (m.is_regression === false) return 'positive'
  return 'neutral'
}

function statusBadge(m) {
  if (m.is_regression === true) return <span className="badge badge-red">↓ Regression</span>
  if (m.is_regression === false) return <span className="badge badge-green">↑ Improved</span>
  return <span style={{ color: 'var(--text-muted)', fontSize: 12 }}>—</span>
}
