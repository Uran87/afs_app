import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'

export function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [unread, setUnread] = useState(0)

  useEffect(() => {
    if (!user) return
    let mounted = true
    const load = async () => {
      try {
        const data = await api.notifications.list()
        if (mounted) setUnread(data.unread_count)
      } catch {
        // уведомления не должны блокировать работу интерфейса
      }
    }
    load()
    const handler = () => load()
    window.addEventListener('notifications:updated', handler)
    const timer = window.setInterval(load, 60000)
    return () => {
      mounted = false
      window.removeEventListener('notifications:updated', handler)
      window.clearInterval(timer)
    }
  }, [user?.id])

  if (!user) return null

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <Link to="/" className="brand">
          <img
            src="/logo-vvs.png"
            alt="Аэрофотосъёмка ГШ ВС"
            className="brand-logo"
          />
          <span className="brand-text">
            Аэрофотосъёмка ГШ ВС
            <small>электронный реестр и контроль материалов</small>
          </span>
        </Link>
        <nav className="nav">
          <NavLink to="/" end>
            Заявки
          </NavLink>
          {user.role === 'applicant' && <NavLink to="/applications/new">Новая заявка</NavLink>}
          {user.role === 'reviewer' && <NavLink to="/applications/map">Карта заявок</NavLink>}
          {user.role !== 'applicant' && <NavLink to="/reports">Отчёты</NavLink>}
          {user.role === 'admin' && <NavLink to="/users">Пользователи</NavLink>}
          {user.role === 'admin' && <NavLink to="/organizations">Организации</NavLink>}
          {user.role === 'admin' && <NavLink to="/audit">Аудит</NavLink>}
          <NavLink to="/profile">Личный кабинет</NavLink>
        </nav>
        <div className="userbox">
          <Link
            to="/notifications"
            className="notification-bell"
            title="Уведомления"
          >
            <span aria-hidden="true">🔔</span>
            {unread > 0 && (
              <span className="notification-count">
                {unread > 99 ? '99+' : unread}
              </span>
            )}
          </Link>
          <Link to="/profile" className="userbox-link" title="Открыть личный кабинет">
            <div className="user-name">{user.display_name}</div>
            <div className="user-role">{user.role_display}</div>
          </Link>
          <button type="button" className="btn btn-ghost btn-small" onClick={handleLogout}>
            Выйти
          </button>
        </div>
      </header>
      <main className="content">
        <Outlet />
      </main>
      <div className="copyright">
        © «Белгеодезия», Аэрофотосъёмка ГШ ВС
      </div>
    </div>
  )
}
