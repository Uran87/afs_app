import { useEffect, useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import type { AdminOrganization, UserJournalItem } from '../types'

type UserOrdering =
  | '-date'
  | 'date'
  | 'name'
  | '-name'
  | 'status'
  | '-status'
type ModalMode = 'create' | 'edit' | 'password' | null

const ROLES = [
  ['applicant', 'Заявитель'],
  ['officer', 'Офицер Конторы'],
  ['chief', 'Начальник Конторы'],
  ['geodesy', 'ГП «Белгеодезия»'],
  ['admin', 'Администратор'],
  ['reviewer', 'Рецензент'],
]

function fmtDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString('ru-RU') : '—'
}

function fmtDateTime(value: string | null) {
  return value
    ? new Date(value).toLocaleString('ru-RU', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      })
    : 'не входил'
}

export function UsersJournalPage() {
  const { user } = useAuth()
  const [items, setItems] = useState<UserJournalItem[]>([])
  const [organizations, setOrganizations] = useState<AdminOrganization[]>([])
  const [ordering, setOrdering] = useState<UserOrdering>('-date')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const [mode, setMode] = useState<ModalMode>(null)
  const [editing, setEditing] = useState<UserJournalItem | null>(null)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [passwordConfirm, setPasswordConfirm] = useState('')
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [role, setRole] = useState('applicant')
  const [organizationId, setOrganizationId] = useState<number | ''>('')
  const [isActive, setIsActive] = useState(true)
  const [mustChange, setMustChange] = useState(false)
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const loadUsers = async () => {
    setLoading(true)
    setError('')
    try {
      setItems(await api.adminUsers.list(ordering, search))
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Не удалось загрузить журнал.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (user?.role !== 'admin') return
    loadUsers()
  }, [ordering, search, user?.role])

  useEffect(() => {
    if (user?.role !== 'admin') return
    api.adminOrganizations
      .list()
      .then(setOrganizations)
      .catch(() => undefined)
  }, [user?.role])

  if (user?.role !== 'admin') return <Navigate to="/" replace />

  const toggleOrdering = (field: 'date' | 'name' | 'status') => {
    setOrdering((current) => {
      if (field === 'date') return current === '-date' ? 'date' : '-date'
      if (field === 'name') return current === 'name' ? '-name' : 'name'
      return current === 'status' ? '-status' : 'status'
    })
  }

  const sortMark = (field: 'date' | 'name' | 'status') => {
    if (field === 'date') {
      if (ordering === 'date') return '▲'
      if (ordering === '-date') return '▼'
    }
    if (field === 'name') {
      if (ordering === 'name') return '▲'
      if (ordering === '-name') return '▼'
    }
    if (field === 'status') {
      if (ordering === 'status') return '▲'
      if (ordering === '-status') return '▼'
    }
    return '↕'
  }

  const ariaSort = (
    field: 'date' | 'name' | 'status',
  ): 'ascending' | 'descending' | 'none' => {
    if (field === 'date') {
      if (ordering === 'date') return 'ascending'
      if (ordering === '-date') return 'descending'
    }
    if (field === 'name') {
      if (ordering === 'name') return 'ascending'
      if (ordering === '-name') return 'descending'
    }
    if (field === 'status') {
      if (ordering === 'status') return 'ascending'
      if (ordering === '-status') return 'descending'
    }
    return 'none'
  }

  const resetForm = () => {
    setEditing(null)
    setUsername('')
    setPassword('')
    setPasswordConfirm('')
    setFullName('')
    setEmail('')
    setPhone('')
    setRole('applicant')
    setOrganizationId('')
    setIsActive(true)
    setMustChange(false)
    setFormError('')
  }

  const openCreate = () => {
    resetForm()
    setMustChange(true)
    setMode('create')
  }

  const openEdit = (item: UserJournalItem) => {
    resetForm()
    setEditing(item)
    setUsername(item.username)
    setFullName(item.full_name)
    setEmail(item.email)
    setPhone(item.phone)
    setRole(item.role)
    setOrganizationId(item.organization ?? '')
    setIsActive(item.is_active)
    setMustChange(item.must_change_password)
    setMode('edit')
  }

  const openPassword = (item: UserJournalItem) => {
    resetForm()
    setEditing(item)
    setUsername(item.username)
    setMustChange(true)
    setMode('password')
  }

  const closeModal = () => {
    if (saving) return
    setMode(null)
    setEditing(null)
    setFormError('')
  }

  const saveUser = async (event: FormEvent) => {
    event.preventDefault()
    setFormError('')
    if (mode === 'create' && !username.trim()) {
      setFormError('Укажите логин.')
      return
    }
    if (mode === 'create' && password.length < 8) {
      setFormError('Пароль должен содержать не менее 8 символов.')
      return
    }
    setSaving(true)
    try {
      const payload = {
        full_name: fullName.trim(),
        email: email.trim(),
        phone: phone.trim(),
        role,
        organization: organizationId === '' ? null : Number(organizationId),
        is_active: isActive,
        must_change_password: mustChange,
      }
      if (mode === 'edit' && editing) {
        await api.adminUsers.update(editing.id, payload)
      } else {
        await api.adminUsers.create({
          ...payload,
          username: username.trim(),
          password,
        })
      }
      await loadUsers()
      setMode(null)
      setEditing(null)
    } catch (err) {
      setFormError(
        err instanceof ApiError ? err.detail : 'Не удалось сохранить пользователя.',
      )
    } finally {
      setSaving(false)
    }
  }

  const savePassword = async (event: FormEvent) => {
    event.preventDefault()
    if (!editing) return
    setFormError('')
    if (password.length < 8) {
      setFormError('Пароль должен содержать не менее 8 символов.')
      return
    }
    if (password !== passwordConfirm) {
      setFormError('Пароль и подтверждение не совпадают.')
      return
    }
    setSaving(true)
    try {
      await api.adminUsers.resetPassword(editing.id, password, mustChange)
      await loadUsers()
      setMode(null)
      setEditing(null)
    } catch (err) {
      setFormError(
        err instanceof ApiError ? err.detail : 'Не удалось сбросить пароль.',
      )
    } finally {
      setSaving(false)
    }
  }

  const activeCount = items.filter((item) => item.is_active).length

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Журнал пользователей</h1>
          <p className="muted">
            Все учётные записи платформы: роли, организации, контакты и активность.
          </p>
        </div>
        <div className="page-head-actions">
          {!loading && (
            <div className="journal-summary">
              <span>Всего: <strong>{items.length}</strong></span>
              <span>Активных: <strong>{activeCount}</strong></span>
            </div>
          )}
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            Добавить пользователя
          </button>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <form
        className="list-search"
        onSubmit={(event) => {
          event.preventDefault()
          setSearch(searchInput.trim())
        }}
      >
        <input
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
          placeholder="Поиск по логину, ФИО или e-mail"
        />
        <button type="submit" className="btn btn-ghost">
          Найти
        </button>
        {search && (
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => {
              setSearchInput('')
              setSearch('')
            }}
          >
            Сбросить
          </button>
        )}
      </form>

      {loading ? (
        <div className="panel muted">Загрузка журнала…</div>
      ) : items.length === 0 ? (
        <div className="panel empty">
          <h3>Пользователей пока нет</h3>
          <p className="muted">
            {search ? 'По вашему запросу ничего не найдено.' : 'Создайте первого пользователя.'}
          </p>
        </div>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Логин</th>
                <th aria-sort={ariaSort('name')}>
                  <button
                    type="button"
                    className="th-sort"
                    onClick={() => toggleOrdering('name')}
                  >
                    ФИО <span className="sort-mark">{sortMark('name')}</span>
                  </button>
                </th>
                <th>Роль</th>
                <th>Организация</th>
                <th>Контакты</th>
                <th aria-sort={ariaSort('date')}>
                  <button
                    type="button"
                    className="th-sort"
                    onClick={() => toggleOrdering('date')}
                  >
                    Зарегистрирован <span className="sort-mark">{sortMark('date')}</span>
                  </button>
                </th>
                <th>Последний вход</th>
                <th aria-sort={ariaSort('status')}>
                  <button
                    type="button"
                    className="th-sort"
                    onClick={() => toggleOrdering('status')}
                  >
                    Статус <span className="sort-mark">{sortMark('status')}</span>
                  </button>
                </th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr
                  key={item.id}
                  className="clickable-row"
                  tabIndex={0}
                  role="button"
                  onClick={() => openEdit(item)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault()
                      openEdit(item)
                    }
                  }}
                >
                  <td className="mono">{item.username}</td>
                  <td>{item.display_name}</td>
                  <td>{item.role_display}</td>
                  <td>{item.organization_name || '—'}</td>
                  <td>
                    <div className="contact-cell">
                      {item.email && <span>{item.email}</span>}
                      {item.phone && <span className="muted">{item.phone}</span>}
                      {!item.email && !item.phone && <span className="muted">—</span>}
                    </div>
                  </td>
                  <td>{fmtDate(item.date_joined)}</td>
                  <td>{fmtDateTime(item.last_login)}</td>
                  <td>
                    <span className={`badge ${item.is_active ? 'badge-ok' : 'status-rejected'}`}>
                      {item.is_active ? 'Активен' : 'Заблокирован'}
                    </span>
                  </td>
                  <td className="actions">
                    <div className="row-actions">
                      <button
                        type="button"
                        className="btn btn-ghost btn-small"
                        onClick={(event) => {
                          event.stopPropagation()
                          openEdit(item)
                        }}
                      >
                        Изменить
                      </button>
                      <button
                        type="button"
                        className="btn btn-ghost btn-small"
                        onClick={(event) => {
                          event.stopPropagation()
                          openPassword(item)
                        }}
                      >
                        Пароль
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {mode && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) closeModal()
          }}
        >
          <div
            className="modal-card user-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="user-modal-title"
          >
            <h2 id="user-modal-title">
              {mode === 'create'
                ? 'Новый пользователь'
                : mode === 'edit'
                  ? 'Редактирование пользователя'
                  : 'Сброс пароля'}
            </h2>

            {mode === 'password' ? (
              <form className="stack" onSubmit={savePassword}>
                <p className="muted small">
                  Пользователь: <strong>{editing?.display_name}</strong> ({editing?.username})
                </p>
                <label className="field">
                  <span>Новый пароль</span>
                  <input
                    type="password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    minLength={8}
                    autoFocus
                    required
                  />
                </label>
                <label className="field">
                  <span>Повторите пароль</span>
                  <input
                    type="password"
                    value={passwordConfirm}
                    onChange={(event) => setPasswordConfirm(event.target.value)}
                    minLength={8}
                    required
                  />
                </label>
                <label className="checkbox">
                  <input
                    type="checkbox"
                    checked={mustChange}
                    onChange={(event) => setMustChange(event.target.checked)}
                  />
                  <span>Потребовать смену пароля при входе</span>
                </label>
                {formError && <div className="alert alert-error">{formError}</div>}
                <div className="modal-actions">
                  <button type="button" className="btn btn-ghost" onClick={closeModal} disabled={saving}>
                    Отмена
                  </button>
                  <button type="submit" className="btn btn-primary" disabled={saving}>
                    {saving ? 'Сохранение…' : 'Сбросить пароль'}
                  </button>
                </div>
              </form>
            ) : (
              <form className="stack" onSubmit={saveUser}>
                {mode === 'edit' && (
                  <p className="muted small">Логин: <strong>{editing?.username}</strong></p>
                )}
                {mode === 'create' && (
                  <label className="field">
                    <span>Логин</span>
                    <input
                      value={username}
                      onChange={(event) => setUsername(event.target.value)}
                      autoComplete="off"
                      required
                    />
                  </label>
                )}
                <label className="field">
                  <span>ФИО</span>
                  <input
                    value={fullName}
                    onChange={(event) => setFullName(event.target.value)}
                    maxLength={255}
                  />
                </label>
                <div className="grid-2">
                  <label className="field">
                    <span>E-mail</span>
                    <input
                      type="email"
                      value={email}
                      onChange={(event) => setEmail(event.target.value)}
                    />
                  </label>
                  <label className="field">
                    <span>Телефон</span>
                    <input
                      type="tel"
                      value={phone}
                      onChange={(event) => setPhone(event.target.value)}
                      maxLength={50}
                    />
                  </label>
                </div>
                <div className="grid-2">
                  <label className="field">
                    <span>Роль</span>
                    <select value={role} onChange={(event) => setRole(event.target.value)}>
                      {ROLES.map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="field">
                    <span>Организация</span>
                    <select
                      value={organizationId}
                      onChange={(event) =>
                        setOrganizationId(
                          event.target.value ? Number(event.target.value) : '',
                        )
                      }
                    >
                      <option value="">— не указана —</option>
                      {organizations.map((organization) => (
                        <option key={organization.id} value={organization.id}>
                          {organization.name}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                {mode === 'create' && (
                  <label className="field">
                    <span>Пароль</span>
                    <input
                      type="password"
                      value={password}
                      onChange={(event) => setPassword(event.target.value)}
                      minLength={8}
                      autoComplete="new-password"
                      required
                    />
                  </label>
                )}
                <label className="checkbox">
                  <input
                    type="checkbox"
                    checked={isActive}
                    onChange={(event) => setIsActive(event.target.checked)}
                  />
                  <span>Учётная запись активна</span>
                </label>
                <label className="checkbox">
                  <input
                    type="checkbox"
                    checked={mustChange}
                    onChange={(event) => setMustChange(event.target.checked)}
                  />
                  <span>Потребовать смену пароля при входе</span>
                </label>
                {formError && <div className="alert alert-error">{formError}</div>}
                <div className="modal-actions">
                  <button type="button" className="btn btn-ghost" onClick={closeModal} disabled={saving}>
                    Отмена
                  </button>
                  <button type="submit" className="btn btn-primary" disabled={saving}>
                    {saving ? 'Сохранение…' : 'Сохранить'}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
