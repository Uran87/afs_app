import { useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '../auth'
import { ApiError } from '../api'

export function SessionExpiredModal() {
  const { user, authRequired, login, logout } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!authRequired) return
    setUsername(user?.username || '')
    setPassword('')
    setError('')
  }, [authRequired, user?.username])

  if (!authRequired) return null

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await login(username.trim(), password)
      window.location.reload()
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Не удалось войти. Проверьте соединение.')
    } finally {
      setBusy(false)
    }
  }

  const exit = async () => {
    await logout()
    window.location.assign('/login')
  }

  return (
    <div className="modal-backdrop" role="presentation">
      <div className="modal-card" role="dialog" aria-modal="true" aria-labelledby="session-title">
        <h2 id="session-title">Сессия устарела</h2>
        <p className="muted">
          Авторизуйтесь заново, чтобы продолжить работу. После входа страница обновится.
        </p>
        <form onSubmit={submit} className="stack">
          <label className="field">
            <span>Логин</span>
            <input
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              autoFocus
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
          <div className="modal-actions">
            <button type="button" className="btn btn-ghost" onClick={exit} disabled={busy}>
              Выйти
            </button>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              {busy ? 'Вход…' : 'Войти'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
