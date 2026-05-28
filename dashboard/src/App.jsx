import { Routes, Route, NavLink } from 'react-router-dom'
import ProjectList from './pages/ProjectList'
import VersionList from './pages/VersionList'
import VersionDetail from './pages/VersionDetail'
import DiffPage from './pages/DiffPage'
import DriftPage from './pages/DriftPage'
import QueryPage from './pages/QueryPage'
import styles from './App.module.css'

export default function App() {
  return (
    <div className={styles.layout}>
      <nav className={styles.nav}>
        <span className={styles.logo}>mlvc</span>
        <NavLink to="/" end>Projects</NavLink>
      </nav>
      <main className={styles.main}>
        <Routes>
          <Route path="/" element={<ProjectList />} />
          <Route path="/projects/:project" element={<VersionList />} />
          <Route path="/projects/:project/versions/:version" element={<VersionDetail />} />
          <Route path="/projects/:project/diff" element={<DiffPage />} />
          <Route path="/projects/:project/drift" element={<DriftPage />} />
          <Route path="/projects/:project/query" element={<QueryPage />} />
        </Routes>
      </main>
    </div>
  )
}
