import { useEffect, useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import type { AuditEventItem } from '../types'

function fmtDateTime(value: string) {
  return new Date(value).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

interface AuditFilters {
  action: string
  entity_type: string
  entity_id: string
  date_from: string
  date_to: string
}

const EMPTY_FILTERS: AuditFilters = {
  action: '',
  entity_type: '',
  entity_id: '',
  date_from: '',
  date_to: '',
}

export function AuditPage() {
  const { user } = useAuth()
  const [items, setItems] = useState<AuditEventItem[]>([])
  const [form, setForm] = useState<AuditFilters>(EMPTY_FILTERS)
  const [filters, setFilters] = useState<AuditFilters>(EMPTY_FILTERS)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    if (user?.role !== 'admin') return
    let mounted = true
    setLoading(true)
    setError('')
    api.adminAudit
      .list(filters)
      .then((data) => mounted && setItems(data))
      .catch((err) => {
        if (mounted) {
          setError(err instanceof ApiError ? err.detail : 'Не удалось загрузить аудит.')
        }
      })
      .finally(() => mounted && setLoading(false))
    return () => {
      mounted = false
    }
  }, [filters, user?.role])

  if (user?.role !== 'admin') return <Navigate to="/" replace />

  const applyFilters = (event: FormEvent) => {
    event.preventDefault()
    setFilters({ ...form })
  }

  const resetFilters = () => {
    setForm(EMPTY_FILTERS)
    setFilters(EMPTY_FILTERS)
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Аудит действий</h1>
          <p className="muted">
            Журнал событий платформы: входы, заявки, документы, материалы и действия
            администраторов.
          </p>
        </div>
      </div>

      <form className="audit-filters" onSubmit={applyFilters}>
        <label className="field">
          <span>Действие</span>
          <input
            value={form.action}
            onChange={(event) => setForm({ ...form, action: event.target.value })}
            placeholder="Например: application.review"
          />
        </label>
        <label className="field">
          <span>Тип объекта</span>
          <input
            value={form.entity_type}
            onChange={(event) =>
              setForm({ ...form, entity_type: event.target.value })
            }
            placeholder="application, document, user…"
          />
        </label>
        <label className="field">
          <span>ID объекта</span>
          <input
            value={form.entity_id}
            onChange={(event) => setForm({ ...form, entity_id: event.target.value })}
          />
        </label>
        <label className="field">
          <span>С даты</span>
          <input
            type="date"
            value={form.date_from}
            onChange={(event) => setForm({ ...form, date_from: event.target.value })}
          />
        </label>
        <label className="field">
          <span>По дату</span>
          <input
            type="date"
            value={form.date_to}
            onChange={(event) => setForm({ ...form, date_to: event.target.value })}
          />
        </label>
        <div className="audit-filter-actions">
          <button type="submit" className="btn btn-primary">
            Применить
          </button>
          <button type="button" className="btn btn-ghost" onClick={resetFilters}>
            Сбросить
          </button>
        </div>
      </form>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="panel muted">Загрузка аудита…</div>
      ) : items.length === 0 ? (
        <div className="panel empty">
          <h3>Событий не найдено</h3>
          <p className="muted">Измените фильтры или выполните действие в системе.</p>
        </div>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Дата</th>
                <th>Пользователь</th>
                <th>Действие</th>
                <th>Объект</th>
                <th>Детали</th>
                <th>IP</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id}>
                  <td>{fmtDateTime(item.created_at)}</td>
                  <td>
                    {item.user_name || 'система'}
                    {item.user_username && (
                      <div className="muted small mono">{item.user_username}</div>
                    )}
                  </td>
                  <td className="mono">{item.action}</td>
                  <td>
                    {item.entity_type || '—'}
                    {item.entity_id ? ` #${item.entity_id}` : ''}
                  </td>
                  <td>
                    <code className="audit-details">
                      {Object.keys(item.details || {}).length
                        ? JSON.stringify(item.details)
                        : '—'}
                    </code>
                  </td>
                  <td className="mono">{item.ip_address || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
