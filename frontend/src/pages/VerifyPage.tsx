import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError } from '../api'
import type { PublicDocument } from '../types'

export function VerifyPage() {
  const { token } = useParams()
  const [doc, setDoc] = useState<PublicDocument | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!token) return
    api
      .verify(token)
      .then(setDoc)
      .catch((err) =>
        setError(err instanceof ApiError ? err.detail : 'Документ не найден.'),
      )
  }, [token])

  return (
    <div className="verify-page">
      <div className="verify-card">
        <img src="/logo-vvs.png" alt="Аэрофотосъёмка ГШ ВС" className="brand-logo" />
        <h1>Проверка документа</h1>
        {error && <div className="alert alert-error">{error}</div>}
        {doc ? (
          <>
            <div className="badge badge-ok">{doc.status_display}</div>
            <dl className="kv">
              <dt>Тип</dt>
              <dd>{doc.doc_type_display}</dd>
              <dt>Номер</dt>
              <dd className="mono">{doc.number}</dd>
              <dt>Утверждён</dt>
              <dd>
                {doc.approved_at
                  ? new Date(doc.approved_at).toLocaleString('ru-RU')
                  : '—'}
              </dd>
              <dt>Создан</dt>
              <dd>{new Date(doc.created_at).toLocaleString('ru-RU')}</dd>
            </dl>
            <p className="muted small">
              Страница показывает только факт и статус документа. Персональные данные не раскрываются.
            </p>
          </>
        ) : (
          !error && <p className="muted">Проверка…</p>
        )}
        <Link to="/" className="btn btn-ghost">
          На главную
        </Link>
      </div>
    </div>
  )
}
