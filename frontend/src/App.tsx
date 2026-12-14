import type { ReactNode } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import type { Role } from './api/types'
import { HOME, useAuth } from './auth/AuthContext'
import { Layout, useTheme } from './components/Layout'
import { Skeleton } from './components/ui'
import { AdminDashboardPage, AuditPage, ImportsPage } from './pages/AdminPages'
import { AuthPage } from './pages/AuthPage'
import { CoursePage } from './pages/CoursePage'
import { CoursesPage } from './pages/CoursesPage'
import { EnrollmentPage } from './pages/EnrollmentPage'
import { ModelPage } from './pages/ModelPage'
import { MyPredictionPage } from './pages/MyPredictionPage'
import { NotificationsPage, TeacherDashboardPage } from './pages/TeacherPages'
import { ProfilePage } from './pages/ProfilePage'
import { UsersPage } from './pages/UsersPage'

function Guard({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <main><Skeleton /></main>
  if (!user) return <Navigate to="/login" replace />
  if (roles && !roles.includes(user.role)) return <Navigate to={HOME[user.role]} replace />
  return <>{children}</>
}

export default function App() {
  const { user, loading } = useAuth()
  useTheme()
  const staff: Role[] = ['teacher', 'admin']
  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to={HOME[user.role]} replace /> : <AuthPage />} />
      <Route element={<Guard><Layout /></Guard>}>
        <Route path="/dashboard" element={<Guard roles={['teacher']}><TeacherDashboardPage /></Guard>} />
        <Route path="/notifications" element={<Guard roles={['teacher']}><NotificationsPage /></Guard>} />
        <Route path="/courses" element={<Guard roles={staff}><CoursesPage /></Guard>} />
        <Route path="/courses/:id" element={<Guard roles={staff}><CoursePage /></Guard>} />
        <Route path="/enrollments/:id" element={<EnrollmentPage />} />
        <Route path="/me" element={<Guard roles={['student']}><MyPredictionPage /></Guard>} />
        <Route path="/admin" element={<Guard roles={['admin']}><AdminDashboardPage /></Guard>} />
        <Route path="/admin/users" element={<Guard roles={['admin']}><UsersPage /></Guard>} />
        <Route path="/admin/model" element={<Guard roles={['admin']}><ModelPage /></Guard>} />
        <Route path="/admin/imports" element={<Guard roles={['admin']}><ImportsPage /></Guard>} />
        <Route path="/admin/audit" element={<Guard roles={['admin']}><AuditPage /></Guard>} />
        <Route path="/profile" element={<ProfilePage />} />
      </Route>
      <Route path="*" element={loading ? null : <Navigate to={user ? HOME[user.role] : '/login'} replace />} />
    </Routes>
  )
}
