import { useEffect, useState, type FormEvent } from 'react'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import type { Aircraft } from '../types'

export function AircraftManager() {
  const { user } = useAuth()
  const [items, setItems] = useState<Aircraft[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<Aircraft | null>(null)
  const [aircraftType, setAircraftType] = useState('')
  const [registrationNumber, setRegistrationNumber] = useState('')
  const [serialNumber, setSerialNumber] = useState('')
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      setItems(await api.aircraft.list())
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Не удалось загрузить авиапарк.',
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

  const openCreate = () => {
    setEditing(null)
    setAircraftType('')
    setRegistrationNumber('')
    setSerialNumber('')
    setFormError('')
    setModalOpen(true)
  }

  const openEdit = (item: Aircraft) => {
    setEditing(item)
    setAircraftType(item.aircraft_type)
    setRegistrationNumber(item.registration_number)
    setSerialNumber(item.serial_number)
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
    if (!aircraftType.trim()) {
      setFormError('Укажите тип ВС / БПЛА.')
      return
    }
    if (!registrationNumber.trim()) {
      setFormError('Укажите регистрационный номер.')
      return
    }
    setSaving(true)
    try {
      const payload = {
        aircraft_type: aircraftType.trim(),
        registration_number: registrationNumber.trim(),
        serial_number: serialNumber.trim(),
      }
      if (editing) {
        await api.aircraft.update(editing.id, payload)
      } else {
        await api.aircraft.create(payload)
      }
      await load()
      setModalOpen(false)
      setEditing(null)
    } catch (err) {
      setFormError(
        err instanceof ApiError ? err.detail : 'Не удалось сохранить БЛА.',
      )
    } finally {
      setSaving(false)
    }
  }

  const remove = async (item: Aircraft) => {
    if (
      !window.confirm(
        `Удалить БЛА «${item.aircraft_type} · ${item.registration_number}»?`,
      )
    ) {
      return
    }
    setError('')
    try {
      await api.aircraft.remove(item.id)
      await load()
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Не удалось удалить БЛА.',
      )
    }
  }

  return (
    <div className="operator-manager">
      <div className="operator-manager-head">
        <p className="muted small">
          Воздушные суда и БПЛА организации, которые можно указать в заявках на
          аэрофотосъёмку.
        </p>
        <button
          type="button"
          className="btn btn-primary btn-small"
          onClick={openCreate}
        >
          Добавить БЛА
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <p className="muted">Загрузка авиапарка…</p>
      ) : items.length === 0 ? (
        <div className="operator-empty">
          <p className="muted">
            В авиапарке пока нет БЛА. Добавьте первое воздушное судно.
          </p>
          <button
            type="button"
            className="btn btn-primary btn-small"
            onClick={openCreate}
          >
            Добавить БЛА
          </button>
        </div>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Тип ВС / БПЛА</th>
                <th>Регистрационный номер</th>
                <th>Серийный номер</th>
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
                  <td>{item.aircraft_type}</td>
                  <td className="mono">{item.registration_number}</td>
                  <td>{item.serial_number || '—'}</td>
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
                        className="btn btn-ghost btn-small btn-danger-text"
                        onClick={(event) => {
                          event.stopPropagation()
                          remove(item)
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
            aria-labelledby="aircraft-modal-title"
          >
            <h2 id="aircraft-modal-title">
              {editing ? 'Редактирование БЛА' : 'Новый БЛА'}
            </h2>
            <form className="stack" onSubmit={save}>
              <label className="field">
                <span>Тип ВС / БПЛА</span>
                <input
                  value={aircraftType}
                  onChange={(event) => setAircraftType(event.target.value)}
                  maxLength={255}
                  placeholder="Например: DJI Matrice 300 RTK"
                  autoFocus
                  required
                />
              </label>
              <label className="field">
                <span>Регистрационный номер</span>
                <input
                  value={registrationNumber}
                  onChange={(event) => setRegistrationNumber(event.target.value)}
                  maxLength={100}
                  placeholder="EW-…"
                  required
                />
              </label>
              <label className="field">
                <span>Серийный номер</span>
                <input
                  value={serialNumber}
                  onChange={(event) => setSerialNumber(event.target.value)}
                  maxLength={100}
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
