const API_KEY = import.meta.env.VITE_API_KEY || 'dev-api-key-change-in-production'
const BASE = import.meta.env.VITE_API_URL || ''

async function apiFetch(path, opts = {}) {
  const res = await fetch(`${BASE}${path}`, {
    ...opts,
    headers: { 'X-API-Key': API_KEY, 'Content-Type': 'application/json', ...opts.headers },
  })
  if (!res.ok) {
    const body = await res.text()
    throw new Error(`${res.status} ${res.statusText}: ${body}`)
  }
  return res.json()
}

export const api = {
  projects: {
    list: () => apiFetch('/api/v1/projects/'),
  },
  versions: {
    list: (project, limit = 50) =>
      apiFetch(`/api/v1/projects/${project}/versions/?limit=${limit}`),
    get: (project, version) =>
      apiFetch(`/api/v1/projects/${project}/versions/${version}`),
    diff: (project, v1, v2) =>
      apiFetch(`/api/v1/projects/${project}/versions/${v1}/diff/${v2}`),
  },
  query: {
    ask: (project, question) =>
      apiFetch(`/api/v1/projects/${project}/query/`, {
        method: 'POST',
        body: JSON.stringify({ question }),
      }),
  },
  drift: {
    list: (project) => apiFetch(`/api/v1/projects/${project}/drift`),
  },
}
