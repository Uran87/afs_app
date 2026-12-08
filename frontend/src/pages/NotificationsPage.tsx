import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import type { NotificationItem } from '../types'
import { formatRegistryNumber } from '../utils/formatRegistryNumber'

function fmtDateTime(value: string) {
  return new Date(value).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function NotificationsPage() {
  const navigate = useNavigate()
  const [items, setItems] = useState<NotificationItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await api.notifications.list()
      setItems(data.items)
      window.dispatchEvent(new CustomEvent('notifications:updated'))
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Не удалось загрузить уведомления.',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const markRead = async (notification: NotificationItem) => {
    if (notification.is_read) return
    try {
      await api.notifications.read(notification.id)
      setItems((prev) =>
        prev.map((item) =>
          item.id === notification.id ? { ...item, is_read: true } : item,
        ),
      )
      window.dispatchEvent(new CustomEvent('notifications:updated'))
    } catch {
      // не мешаем перейти к заявке
    }
  }

  const markAll = async () => {
    setBusy(true)
    setError('')
    try {
      await api.notifications.readAll()
      setItems((prev) => prev.map((item) => ({ ...item, is_read: true })))
      window.dispatchEvent(new CustomEvent('notifications:updated'))
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Не удалось отметить уведомления.',
      )
    } finally {
      setBusy(false)
    }
  }

  const unreadCount = items.filter((item) => !item.is_read).length

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Уведомления</h1>
          <p className="muted">
            События по заявкам, материалы и контроль сроков рассмотрения.
          </p>
        </div>
        {unreadCount > 0 && (
          <button
            type="button"
            className="btn btn-ghost"
            disabled={busy}
            onClick={markAll}
          >
            {busy ? 'Отметка…' : 'Прочитать все'}
          </button>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="panel muted">Загрузка уведомлений…</div>
      ) : items.length === 0 ? (
        <div className="panel empty">
          <h3>Уведомлений пока нет</h3>
          <p className="muted">Здесь появятся события по вашим заявкам.</p>
        </div>
      ) : (
        <div className="notification-list">
          {items.map((item) => (
            <article
              key={item.id}
              className={`notification-item clickable-row${
                item.is_read ? '' : ' unread'
              }`}
              tabIndex={0}
              role={item.application ? 'link' : 'button'}
              onClick={async () => {
                await markRead(item)
                if (item.application) navigate(`/applications/${item.application}`)
              }}
              onKeyDown={async (event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  await markRead(item)
                  if (item.application) {
                    navigate(`/applications/${item.application}`)
                  }
                }
              }}
            >
              <div className="notification-body">
                <div className="notification-title">
                  {item.title}
                  {item.application_registry_number && (
                    <span className="notification-registry">
                      {formatRegistryNumber(
                        item.application_registry_number,
                        item.application ?? 0,
                      )}
                    </span>
                  )}
                </div>
                {item.message && (
                  <div className="notification-message">{item.message}</div>
                )}
                <div className="muted small">
                  {item.event_display} · {fmtDateTime(item.created_at)}
                  {item.actor_name ? ` · ${item.actor_name}` : ''}
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
