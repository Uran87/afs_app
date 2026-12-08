import { useEffect, useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import type { ReportFilters, ReportSummary } from '../types'

function formatBytes(value: number) {
  if (value < 1024) return `${value} Б`
  if (value < 1024 ** 2) return `${(value / 1024).toFixed(1)} КБ`
  if (value < 1024 ** 3) return `${(value / 1024 ** 2).toFixed(1)} МБ`
  return `${(value / 1024 ** 3).toFixed(2)} ГБ`
}

function formatMonth(value: string) {
  const [year, month] = value.split('-')
  return `${month}.${year}`
}

interface FilterForm {
  date_from: string
  date_to: string
  overdue: boolean
}

export function ReportsPage() {
  const { user } = useAuth()
  const [form, setForm] = useState<FilterForm>({
    date_from: '',
    date_to: '',
    overdue: false,
  })
  const [filters, setFilters] = useState<ReportFilters>({})
  const [data, setData] = useState<ReportSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    if (user?.role === 'applicant') return
    let mounted = true
    setLoading(true)
    setError('')
    api.reports
      .summary(filters)
      .then((summary) => mounted && setData(summary))
      .catch((err) => {
        if (mounted) {
          setError(err instanceof ApiError ? err.detail : 'Не удалось загрузить отчёт.')
        }
      })
      .finally(() => mounted && setLoading(false))
    return () => {
      mounted = false
    }
  }, [filters, user?.role])

  if (user?.role === 'applicant') return <Navigate to="/" replace />

  const apply = (event: FormEvent) => {
    event.preventDefault()
    setFilters({
      date_from: form.date_from || undefined,
      date_to: form.date_to || undefined,
      overdue: form.overdue || undefined,
    })
  }

  const maxMonth = Math.max(1, ...(data?.by_month.map((item) => item.count) || [1]))
  const maxStatus = Math.max(1, ...(data?.by_status.map((item) => item.count) || [1]))

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Отчёты</h1>
          <p className="muted">
            Сводка по заявкам, срокам рассмотрения, организациям и объёму материалов.
          </p>
        </div>
        <a
          className="btn btn-primary"
          href={api.reports.exportUrl(filters)}
        >
          Экспорт CSV
        </a>
      </div>

      <form className="report-filters" onSubmit={apply}>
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
        <label className="checkbox report-overdue">
          <input
            type="checkbox"
            checked={form.overdue}
            onChange={(event) => setForm({ ...form, overdue: event.target.checked })}
          />
          <span>Только просроченные</span>
        </label>
        <button type="submit" className="btn btn-primary">
          Применить
        </button>
        <button
          type="button"
          className="btn btn-ghost"
          onClick={() => {
            setForm({ date_from: '', date_to: '', overdue: false })
            setFilters({})
          }}
        >
          Сбросить
        </button>
      </form>

      {error && <div className="alert alert-error">{error}</div>}

      {loading || !data ? (
        <div className="panel muted">Загрузка отчёта…</div>
      ) : (
        <>
          <div className="report-cards">
            <div className="report-card">
              <span>Всего заявок</span>
              <strong>{data.total}</strong>
            </div>
            <div className="report-card">
              <span>В работе</span>
              <strong>{data.active}</strong>
            </div>
            <div className="report-card report-card-warn">
              <span>Просрочено</span>
              <strong>{data.overdue}</strong>
            </div>
            <div className="report-card">
              <span>Срок ≤ 2 дней</span>
              <strong>{data.due_soon}</strong>
            </div>
            <div className="report-card">
              <span>Завершено</span>
              <strong>{data.completed}</strong>
            </div>
            <div className="report-card">
              <span>Материалы</span>
              <strong>{formatBytes(data.materials_total_bytes)}</strong>
              <small className="muted">{data.materials_file_count} файлов</small>
            </div>
          </div>

          <div className="report-grid">
            <section className="panel">
              <h2>По статусам</h2>
              {data.by_status.length === 0 ? (
                <p className="muted">Нет данных за выбранный период.</p>
              ) : (
                <div className="report-bars">
                  {data.by_status.map((item) => (
                    <div className="report-bar-row" key={item.status}>
                      <span>{item.status_display}</span>
                      <div className="report-bar">
                        <div
                          className="report-bar-fill"
                          style={{ width: `${(item.count / maxStatus) * 100}%` }}
                        />
                      </div>
                      <strong>{item.count}</strong>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="panel">
              <h2>По организациям</h2>
              {data.by_organization.length === 0 ? (
                <p className="muted">Нет данных за выбранный период.</p>
              ) : (
                <div className="report-bars">
                  {data.by_organization.map((item) => (
                    <div className="report-bar-row" key={item.organization}>
                      <span>{item.organization}</span>
                      <div className="report-bar">
                        <div
                          className="report-bar-fill"
                          style={{
                            width: `${(item.count / Math.max(1, data.total)) * 100}%`,
                          }}
                        />
                      </div>
                      <strong>{item.count}</strong>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          <section className="panel">
            <h2>Заявки по месяцам</h2>
            {data.by_month.length === 0 ? (
              <p className="muted">Нет данных за последние 12 месяцев.</p>
            ) : (
              <div className="report-months">
                {data.by_month.map((item) => (
                  <div className="report-month" key={item.month}>
                    <div
                      className="report-month-bar"
                      style={{ height: `${Math.max(6, (item.count / maxMonth) * 100)}%` }}
                    />
                    <strong>{item.count}</strong>
                    <span className="muted small">{formatMonth(item.month)}</span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  )
}
