import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import { AuthProvider } from './context/AuthContext.jsx'
import useAuth from './hooks/useAuth.js'
import AppShell from './components/layout/AppShell.jsx'
import Landing from './pages/Landing.jsx'
import { Login, Register, ForgotPassword } from './pages/AuthPages.jsx'
import {
  Dashboard,
  Wardrobe,
  Upload,
  Recommendations,
  Trends,
  Profile,
  Settings,
  NotFound,
} from './pages/WorkspacePages.jsx'

function ProtectedRoutes() {
  const { user, loading } = useAuth()

  if (loading) {
    return <div className="page-stack">Loading your ENSTYRA account...</div>
  }

  return user
    ? <AppShell><Outlet /></AppShell>
    : <Navigate to="/login" replace />
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />

      <Route element={<ProtectedRoutes />}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/wardrobe" element={<Wardrobe />} />
        <Route path="/upload" element={<Upload />} />
        <Route path="/recommendations" element={<Recommendations />} />
        <Route path="/trends" element={<Trends />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/settings" element={<Settings />} />
      </Route>

      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Toaster
          position="top-center"
          toastOptions={{ duration: 2800 }}
        />
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}