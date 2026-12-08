import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import { Layout } from './components/Layout'
import { SessionExpiredModal } from './components/SessionExpiredModal'
import { ApplicationDetailPage } from './pages/ApplicationDetailPage'
import { ApplicationMapSearchPage } from './pages/ApplicationMapSearchPage'
import { EditApplicationPage } from './pages/EditApplicationPage'
import { ApplicationsPage } from './pages/ApplicationsPage'
import { AuditPage } from './pages/AuditPage'
import { LoginPage } from './pages/LoginPage'
import { NewApplicationPage } from './pages/NewApplicationPage'
import { NotificationsPage } from './pages/NotificationsPage'
import { OrganizationsPage } from './pages/OrganizationsPage'
import { ProfilePage } from './pages/ProfilePage'
import { ReportsPage } from './pages/ReportsPage'
import { UsersJournalPage } from './pages/UsersJournalPage'
import { VerifyPage } from './pages/VerifyPage'

function ProtectedLayout() {
  const { user, loading } = useAuth()
  if (loading) return <div className="splash">Загрузка платформы…</div>
  if (!user) return <Navigate to="/login" replace />
  return <Layout />
}

export default function App() {
  const { user, loading } = useAuth()

  return (
    <>
    <Routes>
      <Route
        path="/login"
        element={
          loading ? (
            <div className="splash">Загрузка…</div>
          ) : user ? (
            <Navigate to="/" replace />
          ) : (
            <LoginPage />
          )
        }
      />
      <Route path="/verify/:token" element={<VerifyPage />} />
      <Route element={<ProtectedLayout />}>
        <Route index element={<ApplicationsPage />} />
        <Route path="/applications/new" element={<NewApplicationPage />} />
        <Route path="/applications/map" element={<ApplicationMapSearchPage />} />
        <Route path="/applications/:id/edit" element={<EditApplicationPage />} />
        <Route path="/applications/:id" element={<ApplicationDetailPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/operators" element={<Navigate to="/profile#operators" replace />} />
        <Route path="/organizations" element={<OrganizationsPage />} />
        <Route path="/users" element={<UsersJournalPage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="/reports" element={<ReportsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    <SessionExpiredModal />
    </>
  )
}
