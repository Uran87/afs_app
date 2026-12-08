import { useEffect, useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import type { AdminOrganization } from '../types'

export function OrganizationsPage() {
  const { user } = useAuth()
  const [items, setItems] = useState<AdminOrganization[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<AdminOrganization | null>(null)
  const [name, setName] = useState('')
  const [unp, setUnp] = useState('')
  const [address, setAddress] = useState('')
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      setItems(await api.adminOrganizations.list())
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Не удалось загрузить организации.',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (user?.role !== 'admin') return
    load()
  }, [user?.role])

  if (user?.role !== 'admin') return <Navigate to="/" replace />

  const openCreate = () => {
    setEditing(null)
    setName('')
    setUnp('')
    setAddress('')
    setFormError('')
    setModalOpen(true)
  }

  const openEdit = (organization: AdminOrganization) => {
    setEditing(organization)
    setName(organization.name)
    setUnp(organization.unp)
    setAddress(organization.address)
    setFormError('')
    setModalOpen(true)
  }

  const closeModal = () => {
    if (saving) return
    setModalOpen(false)
    setEditing(null)
    setFormError('')
  }

  const save = async (event: FormEvent) => {
    event.preventDefault()
    setFormError('')
    if (!name.trim()) {
      setFormError('Укажите наименование организации.')
      return
    }
    setSaving(true)
    try {
      const payload = {
        name: name.trim(),
        unp: unp.trim(),
        address: address.trim(),
      }
      if (editing) {
        await api.adminOrganizations.update(editing.id, payload)
      } else {
        await api.adminOrganizations.create(payload)
      }
      await load()
      setModalOpen(false)
      setEditing(null)
    } catch (err) {
      setFormError(
        err instanceof ApiError ? err.detail : 'Не удалось сохранить организацию.',
      )
    } finally {
      setSaving(false)
    }
  }

  const remove = async (organization: AdminOrganization) => {
    if (
      !window.confirm(
        `Удалить организацию «${organization.name}»? Действие необратимо.`,
      )
    ) {
      return
    }
    setError('')
    try {
      await api.adminOrganizations.remove(organization.id)
      await load()
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Не удалось удалить организацию.',
      )
    }
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Организации</h1>
          <p className="muted">
            Справочник организаций: заявители, операторы БЛА и заявки
            привязываются к организации.
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={openCreate}>
          Добавить организацию
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="panel muted">Загрузка…</div>
      ) : items.length === 0 ? (
        <div className="panel empty">
          <h3>Организаций пока нет</h3>
          <p className="muted">Добавьте первую организацию в справочник.</p>
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            Добавить организацию
          </button>
        </div>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Наименование</th>
                <th>УНП</th>
                <th>Адрес</th>
                <th>Пользователи</th>
                <th>Операторы</th>
                <th>Заявки</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((organization) => (
                <tr
                  key={organization.id}
                  className="clickable-row"
                  tabIndex={0}
                  role="button"
                  onClick={() => openEdit(organization)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault()
                      openEdit(organization)
                    }
                  }}
                >
                  <td>{organization.name}</td>
                  <td className="mono">{organization.unp || '—'}</td>
                  <td>{organization.address || '—'}</td>
                  <td>{organization.users_count}</td>
                  <td>{organization.operators_count}</td>
                  <td>{organization.applications_count}</td>
                  <td className="actions">
                    <div className="row-actions">
                      <button
                        type="button"
                        className="btn btn-ghost btn-small"
                        onClick={(event) => {
                          event.stopPropagation()
                          openEdit(organization)
                        }}
                      >
                        Изменить
                      </button>
                      <button
                        type="button"
                        className="btn btn-ghost btn-small btn-danger-text"
                        onClick={(event) => {
                          event.stopPropagation()
                          remove(organization)
                        }}
                      >
                        Удалить
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {modalOpen && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) closeModal()
          }}
        >
          <div
            className="modal-card"
            role="dialog"
            aria-modal="true"
            aria-labelledby="organization-modal-title"
          >
            <h2 id="organization-modal-title">
              {editing ? 'Редактирование организации' : 'Новая организация'}
            </h2>
            <form className="stack" onSubmit={save}>
              <label className="field">
                <span>Наименование</span>
                <input
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  maxLength={255}
                  autoFocus
                  required
                />
              </label>
              <label className="field">
                <span>УНП</span>
                <input
                  value={unp}
                  onChange={(event) => setUnp(event.target.value)}
                  maxLength={20}
                />
              </label>
              <label className="field">
                <span>Адрес</span>
                <input
                  value={address}
                  onChange={(event) => setAddress(event.target.value)}
                  maxLength={500}
                />
              </label>

              {formError && <div className="alert alert-error">{formError}</div>}

              <div className="modal-actions">
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={closeModal}
                  disabled={saving}
                >
                  Отмена
                </button>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? 'Сохранение…' : 'Сохранить'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
