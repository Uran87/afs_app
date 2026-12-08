import { useEffect, useState, type FormEvent } from 'react'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import type { Operator } from '../types'

export function OperatorManager() {
  const { user, refresh } = useAuth()
  const [items, setItems] = useState<Operator[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<Operator | null>(null)
  const [fullName, setFullName] = useState('')
  const [phone, setPhone] = useState('')
  const [linkToMe, setLinkToMe] = useState(false)
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      setItems(await api.operators.list())
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Не удалось загрузить операторов.',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (user?.role !== 'applicant') return
    load()
  }, [user?.role])

  if (!user || user.role !== 'applicant') return null
  if (!user.organization) {
    return (
      <div className="alert alert-warn">
        У вашей учётной записи не указана организация. Обратитесь к администратору.
      </div>
    )
  }

  const linkedToMe = items.find((item) => item.user === user.id)
  const linkDisabled = Boolean(linkedToMe && linkedToMe.id !== editing?.id)

  const openCreate = () => {
    setEditing(null)
    setFullName('')
    setPhone('')
    setLinkToMe(false)
    setFormError('')
    setModalOpen(true)
  }

  const openEdit = (operator: Operator) => {
    setEditing(operator)
    setFullName(operator.full_name)
    setPhone(operator.phone)
    setLinkToMe(operator.user === user.id)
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
    if (!fullName.trim()) {
      setFormError('Укажите ФИО оператора.')
      return
    }
    if (!phone.trim()) {
      setFormError('Укажите телефон оператора.')
      return
    }
    setSaving(true)
    try {
      const payload = {
        full_name: fullName.trim(),
        phone: phone.trim(),
        link_to_me: linkToMe,
      }
      if (editing) {
        await api.operators.update(editing.id, payload)
      } else {
        await api.operators.create(payload)
      }
      await Promise.all([load(), refresh()])
      setModalOpen(false)
      setEditing(null)
    } catch (err) {
      setFormError(
        err instanceof ApiError ? err.detail : 'Не удалось сохранить оператора.',
      )
    } finally {
      setSaving(false)
    }
  }

  const remove = async (operator: Operator) => {
    if (!window.confirm(`Удалить оператора «${operator.full_name}»?`)) return
    setError('')
    try {
      await api.operators.remove(operator.id)
      await Promise.all([load(), refresh()])
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Не удалось удалить оператора.',
      )
    }
  }

  return (
    <div className="operator-manager">
      <div className="operator-manager-head">
        <p className="muted small">
          Сотрудники организации, которых можно выбрать оператором БЛА при
          оформлении заявки.
        </p>
        <button type="button" className="btn btn-primary btn-small" onClick={openCreate}>
          Добавить оператора
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <p className="muted">Загрузка операторов…</p>
      ) : items.length === 0 ? (
        <div className="operator-empty">
          <p className="muted">
            Операторов пока нет. Добавьте первого оператора БЛА.
          </p>
          <button type="button" className="btn btn-primary btn-small" onClick={openCreate}>
            Добавить оператора
          </button>
        </div>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>ФИО</th>
                <th>Телефон</th>
                <th>Учётная запись</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((operator) => {
                const isSelf = operator.user === user.id
                return (
                  <tr
                    key={operator.id}
                    className={isSelf ? undefined : 'clickable-row'}
                    tabIndex={isSelf ? undefined : 0}
                    role={isSelf ? undefined : 'button'}
                    onClick={isSelf ? undefined : () => openEdit(operator)}
                    onKeyDown={
                      isSelf
                        ? undefined
                        : (event) => {
                            if (event.key === 'Enter' || event.key === ' ') {
                              event.preventDefault()
                              openEdit(operator)
                            }
                          }
                    }
                  >
                    <td>{operator.full_name}</td>
                    <td>{operator.phone || '—'}</td>
                    <td>
                      {isSelf ? (
                        <span className="badge badge-ok">Это вы</span>
                      ) : operator.linked_user_name ? (
                        operator.linked_user_name
                      ) : (
                        <span className="muted">Оператор вашей организации</span>
                      )}
                    </td>
                    <td className="actions">
                      {!isSelf && (
                        <div className="row-actions">
                          <button
                            type="button"
                            className="btn btn-ghost btn-small"
                            onClick={(event) => {
                              event.stopPropagation()
                              openEdit(operator)
                            }}
                          >
                            Изменить
                          </button>
                          <button
                            type="button"
                            className="btn btn-ghost btn-small btn-danger-text"
                            onClick={(event) => {
                              event.stopPropagation()
                              remove(operator)
                            }}
                          >
                            Удалить
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                )
              })}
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
            aria-labelledby="operator-modal-title"
          >
            <h2 id="operator-modal-title">
              {editing ? 'Редактирование оператора' : 'Новый оператор БЛА'}
            </h2>
            <form className="stack" onSubmit={save}>
              <label className="field">
                <span>ФИО</span>
                <input
                  value={fullName}
                  onChange={(event) => setFullName(event.target.value)}
                  maxLength={255}
                  autoFocus
                  required
                />
              </label>
              <label className="field">
                <span>Телефон</span>
                <input
                  type="tel"
                  value={phone}
                  onChange={(event) => setPhone(event.target.value)}
                  maxLength={50}
                  placeholder="+375 (29) 123-45-67"
                  required
                />
              </label>
              <label className={`checkbox${linkDisabled ? ' is-disabled' : ''}`}>
                <input
                  type="checkbox"
                  checked={linkToMe}
                  disabled={linkDisabled}
                  onChange={(event) => setLinkToMe(event.target.checked)}
                />
                <span>Это моя учётная запись</span>
              </label>
              {linkDisabled && (
                <p className="muted small">
                  Ваша учётная запись уже привязана к оператору{' '}
                  {linkedToMe?.full_name}.
                </p>
              )}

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
