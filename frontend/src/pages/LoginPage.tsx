import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { ApiError } from '../api'

const DEMO = [
  ['user', 'user123', 'Заявитель'],
  ['officer', 'officer123', 'Офицер Конторы'],
  ['chief', 'chief123', 'Начальник Конторы'],
  ['geodesy', 'geodesy123', 'Белгеодезия'],
  ['admin', 'admin123', 'Администратор'],
  ['reviewer', 'reviewer123', 'Рецензент'],
]

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [username, setUsername] = useState('user')
  const [password, setPassword] = useState('user123')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(username.trim(), password)
      navigate('/')
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Не удалось войти. Проверьте соединение.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-brand">
          <img src="/logo-vvs.png" alt="Аэрофотосъёмка ГШ ВС" className="brand-logo" />
          <div>
            <h1>Аэрофотосъёмка ГШ ВС</h1>
            <p>Электронный реестр заявок, разрешений и материалов</p>
          </div>
        </div>
        <form onSubmit={submit} className="stack">
          <label className="field">
            <span>Логин</span>
            <input
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              required
            />
          </label>
          <label className="field">
            <span>Пароль</span>
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              required
            />
          </label>
          {error && <div className="alert alert-error">{error}</div>}
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? 'Вход…' : 'Войти'}
          </button>
        </form>
        <div className="demo-box">
          <div className="demo-title">Демо-аккаунты</div>
          <div className="demo-grid">
            {DEMO.map(([login, pass, role]) => (
              <button
                key={login}
                type="button"
                className="demo-item"
                onClick={() => {
                  setUsername(login)
                  setPassword(pass)
                }}
              >
                <strong>{login}</strong>
                <span>{role}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
