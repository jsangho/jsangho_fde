import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useApp } from './AppContext'
import AppLayout from './layout/AppLayout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Projects from './pages/Projects'
import Gantt from './pages/Gantt'
import Kanban from './pages/Kanban'
import Docs from './pages/Docs'
import Agent from './pages/Agent'
import Permissions from './pages/Permissions'
import Mcp from './pages/Mcp'
import Llm from './pages/Llm'

function RequireAuth({ children }) {
  const { user, booting } = useApp()
  const loc = useLocation()
  if (booting) return null
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />
  return children
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/projects" element={<Projects />} />
        <Route path="/gantt" element={<Gantt />} />
        <Route path="/kanban" element={<Kanban />} />
        <Route path="/docs" element={<Docs />} />
        <Route path="/agent" element={<Agent />} />
        <Route path="/admin/permissions" element={<Permissions />} />
        <Route path="/admin/mcp" element={<Mcp />} />
        <Route path="/admin/llm" element={<Llm />} />
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  )
}
