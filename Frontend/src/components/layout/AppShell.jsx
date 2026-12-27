
import { NavLink, useNavigate } from 'react-router-dom'
import {
  BarChart3,
  DoorOpen,
  LayoutDashboard,
  Plus,
  Shirt,
  Sparkles,
  UserRound,
} from 'lucide-react'
import useAuth from '../../hooks/useAuth.js'
import Brand from '../common/Brand.jsx'

const links = [
  { to: '/dashboard', label: 'Overview', Icon: LayoutDashboard },
  { to: '/wardrobe', label: 'My wardrobe', Icon: Shirt },
  { to: '/recommendations', label: 'AI Recommendations', Icon: Sparkles },
  { to: '/trends', label: 'Trend edit', Icon: BarChart3 },
]

export default function AppShell({ children }) {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()

  function logout() {
    signOut()
    navigate('/login')
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Brand />

        <p className="nav-caption">YOUR SPACE</p>

        <nav className="side-nav" aria-label="Main navigation">
          {links.map(({ to, label, Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `nav-link${isActive ? ' active' : ''}`
              }
            >
              <Icon size={18} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-prompt">
          <Sparkles size={17} />
          <p>Good style starts with what you already own.</p>
          <NavLink to="/recommendations">
            Find your next look →
          </NavLink>
        </div>

        <div className="sidebar-account">
          <NavLink to="/profile" className="profile-account">
            <span className="avatar">
              {(user?.name || 'A').slice(0, 1).toUpperCase()}
            </span>
            <span>
              <strong>{user?.name}</strong>
              <small>Personal wardrobe</small>
            </span>
          </NavLink>

          <button aria-label="Sign out" onClick={logout}>
            <DoorOpen size={16} />
          </button>
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div className="mobile-brand">
            <Brand />
          </div>

          <p>Your style, considered</p>

          <div className="topbar-actions">
            <NavLink
              className="button button-dark small-button"
              to="/upload"
            >
              <Plus size={15} /> Add a piece
            </NavLink>

            <NavLink
              className="profile-link"
              to="/profile"
              aria-label="Profile"
            >
              <UserRound size={19} />
            </NavLink>

            <button
              className="desktop-logout"
              onClick={logout}
              aria-label="Sign out"
            >
              <DoorOpen size={17} />
            </button>
          </div>
        </header>

        <nav className="mobile-nav" aria-label="Mobile navigation">
          {links.map(({ to, label, Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) => isActive ? 'current' : ''}
            >
              <Icon size={17} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <main className="page-content">{children}</main>
      </section>
    </div>
  )
}
