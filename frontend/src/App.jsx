import { Navigate, Route, Routes } from 'react-router-dom'

import { ProtectedRoute } from './components/ProtectedRoute.jsx'
import { AppShell } from './components/layout/AppShell.jsx'

import { LoginPage } from './pages/LoginPage.jsx'
import { RegisterPage } from './pages/RegisterPage.jsx'
import { InviteAcceptPage } from './pages/InviteAcceptPage.jsx'
import { DashboardPage } from './pages/DashboardPage.jsx'
import { ProjectsPage } from './pages/ProjectsPage.jsx'
import { KanbanPage } from './pages/KanbanPage.jsx'
import { AnalyticsPage } from './pages/AnalyticsPage.jsx'

function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/invite/accept/:token" element={<InviteAcceptPage />} />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <AppShell />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="projects" element={<ProjectsPage />} />
        <Route path="kanban" element={<KanbanPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  )
}

export default App
