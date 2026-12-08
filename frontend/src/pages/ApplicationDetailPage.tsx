import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import { ApplicationMap } from '../components/ApplicationMap'
import { MaterialUpload } from '../components/MaterialUpload'
import { formatRegistryNumber } from '../utils/formatRegistryNumber'
import type {
  ApplicationDetail,
  ApplicationReviewAction,
  MaterialBatch,
} from '../types'

function fmtDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString('ru-RU') : '—'
}

function fmtDateTime(value: string | null) {
  return value ? new Date(value).toLocaleString('ru-RU') : '—'
}

export function ApplicationDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const [item, setItem] = useState<ApplicationDetail | null>(null)
  const [materials, setMaterials] = useState<MaterialBatch | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [reviewAction, setReviewAction] = useState<ApplicationReviewAction | null>(
    null,
  )
  const [reviewComment, setReviewComment] = useState('')
  const [reviewError, setReviewError] = useState('')
  const [reviewBusy, setReviewBusy] = useState(false)
  const [materialComment, setMaterialComment] = useState('')
  const [materialReviewError, setMaterialReviewError] = useState('')
  const [materialReviewBusy, setMaterialReviewBusy] = useState(false)

  const load = useCallback(async () => {
    if (!id) return
    try {
      setItem(await api.applications.get(Number(id)))
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Не удалось загрузить заявку.')
    }
  }, [id])

  const loadMaterials = useCallback(async () => {
    if (!id) return
    try {
      setMaterials(await api.materials.get(Number(id)))
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Не удалось загрузить материалы.')
    }
  }, [id])

  useEffect(() => {
    load()
    loadMaterials()
  }, [load, loadMaterials])

  if (error) return <div className="alert alert-error">{error}</div>
  if (!item) return <div className="panel muted">Загрузка…</div>

  const canSubmit =
    user?.role === 'applicant' &&
    item.applicant === user.id &&
    ['draft', 'revision_requested'].includes(item.status)
  const canApprove =
    ['chief', 'admin'].includes(user?.role || '') &&
    item.status === 'permission_approval'
  const canChiefReturn =
    ['chief', 'admin'].includes(user?.role || '') &&
    item.status === 'permission_approval'
  const canUpload =
    user?.role === 'applicant' &&
    item.applicant === user.id &&
    [
      'approved',
      'materials_pending',
      'materials_review',
      'act_refused',
    ].includes(item.status)
  const canEdit =
    user?.role === 'applicant' &&
    item.applicant === user.id &&
    ['draft', 'revision_requested'].includes(item.status)
  const canReview = ['officer', 'chief', 'admin'].includes(user?.role || '')
  const canReviewMaterials =
    canReview && item.status === 'materials_review'
  const materialsVisible = [
    'materials_review',
    'act_refused',
    'completed',
    'archived',
    'cancelled',
    'withdrawn',
    'expired',
  ].includes(item.status)
  const uploadOnly =
    canUpload && ['approved', 'materials_pending'].includes(item.status)
  const showMaterials = materialsVisible || uploadOnly

  const lastRevision = [...item.history]
    .reverse()
    .find((entry) => entry.status === 'revision_requested')
  const lastReject = [...item.history]
    .reverse()
    .find((entry) => entry.status === 'rejected')

  const openReview = (action: ApplicationReviewAction) => {
    setReviewAction(action)
    setReviewComment('')
    setReviewError('')
  }

  const closeReview = () => {
    if (reviewBusy) return
    setReviewAction(null)
    setReviewComment('')
    setReviewError('')
  }

  const submitReview = async () => {
    if (!reviewAction) return
    if (reviewAction === 'return' && !reviewComment.trim()) {
      setReviewError('Укажите причину отправки на доработку.')
      return
    }
    setReviewBusy(true)
    setReviewError('')
    try {
      await api.applications.review(
        item.id,
        reviewAction,
        reviewComment.trim(),
      )
      setReviewAction(null)
      setReviewComment('')
      await load()
    } catch (err) {
      setReviewError(
        err instanceof ApiError
          ? err.detail
          : 'Не удалось изменить статус заявки.',
      )
    } finally {
      setReviewBusy(false)
    }
  }

  const submit = async () => {
    setBusy(true)
    setError('')
    try {
      await api.applications.submit(item.id)
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Не удалось отправить заявку.')
    } finally {
      setBusy(false)
    }
  }

  const approve = async () => {
    setBusy(true)
    setError('')
    try {
      await api.applications.approve(item.id, 'Утверждено в демо-режиме')
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Не удалось утвердить разрешение.')
    } finally {
      setBusy(false)
    }
  }

  const reviewMaterials = async (decision: 'accepted' | 'refused') => {
    if (decision === 'refused' && !materialComment.trim()) {
      setMaterialReviewError('Укажите причину отказа в выдаче акта.')
      return
    }
    setMaterialReviewBusy(true)
    setMaterialReviewError('')
    try {
      await api.materials.review(item.id, decision, materialComment.trim())
      setMaterialComment('')
      await Promise.all([load(), loadMaterials()])
    } catch (err) {
      setMaterialReviewError(
        err instanceof ApiError
          ? err.detail
          : 'Не удалось сохранить решение по материалам.',
      )
    } finally {
      setMaterialReviewBusy(false)
    }
  }

  const document = item.documents.find((doc) => doc.doc_type === 'permission')
  const controlAct = item.documents.find((doc) => doc.doc_type === 'control_act')
  const reviewTitle =
    reviewAction === 'return'
      ? 'Отправить на доработку'
      : 'Подтвердить заявку'
  const reviewDescription =
    reviewAction === 'return'
      ? 'Заявитель сможет изменить заявку и отправить её повторно.'
      : 'Заявка перейдёт в статус «Заявка на утверждении».'
  const reviewCommentRequired = reviewAction === 'return'

  return (
    <div className="page">
      {item.status === 'revision_requested' && lastRevision && (
        <div className="alert alert-warn">
          Заявка отправлена на доработку
          {lastRevision.comment ? `: ${lastRevision.comment}` : '.'}
          <br />
          Если изменения не будут внесены и заявка не будет отправлена повторно
          в течение 5 дней, она будет отклонена автоматически.
        </div>
      )}

      {item.status === 'rejected' && lastReject && (
        <div className="alert alert-error">
          Заявка отклонена
          {lastReject.comment ? `: ${lastReject.comment}` : '.'}
        </div>
      )}

      {item.status === 'act_refused' && (
        <div className="alert alert-error">
          Отказано в выдаче акта
          {materials?.review_comment ? `: ${materials.review_comment}` : '.'}
        </div>
      )}

      {error && <div className="alert alert-error">{error}</div>}

      <section className="panel application-overview">
          <div className="panel-head application-detail-head">
            <div>
              <div className="crumbs">
                <Link to="/">Заявки</Link>
              </div>
              <h1>
                {item.registry_number
                  ? formatRegistryNumber(item.registry_number, item.id)
                  : 'Черновик заявки'}
              </h1>
              <p className="muted">
                {item.organization_name} · {item.applicant_name}
              </p>
            </div>
            <div className="application-detail-head-side">
              <span className={`badge status-${item.status}`}>
                {item.status_display}
              </span>
              <span className="area-pill">
                {Number(item.area_ha).toLocaleString('ru-RU')} га
              </span>
            </div>
          </div>
          <div className="application-overview-body">
            <div className="application-overview-info">
              <dl className="kv">
                <dt>Цель</dt>
                <dd>{item.purpose}</dd>
                <dt>Период</dt>
                <dd>
                  {fmtDate(item.valid_from)} — {fmtDate(item.valid_to)}
                </dd>
                <dt>Площадь</dt>
                <dd>{Number(item.area_ha).toLocaleString('ru-RU')} га</dd>
                <dt>Тип ВС / БПЛА</dt>
                <dd>{item.aircraft_type}</dd>
                <dt>Регистрационный номер</dt>
                <dd>{item.aircraft_reg_number || '—'}</dd>
                <dt>Оператор БЛА</dt>
                <dd>{item.operator_name || '—'}</dd>
                <dt>Телефон оператора</dt>
                <dd>{item.operator_phone || '—'}</dd>
                <dt>Кто выполняет съёмку</dt>
                <dd>{item.operator_mode_display}</dd>
                <dt>Email</dt>
                <dd>{item.contact_email}</dd>
                <dt>Телефон</dt>
                <dd>{item.contact_phone || '—'}</dd>
                <dt>Создано</dt>
                <dd>{fmtDateTime(item.created_at)}</dd>
                <dt>Срок рассмотрения</dt>
                <dd>
                  {fmtDateTime(item.sla_deadline)}
                  {item.sla_deadline && item.sla_days_left !== null && (
                    <span
                      className={
                        item.is_overdue
                          ? 'sla-overdue'
                          : item.sla_days_left <= 2
                            ? 'sla-soon'
                            : 'muted small'
                      }
                    >
                      {' · '}
                      {item.is_overdue
                        ? `просрочено на ${Math.abs(item.sla_days_left)} дн.`
                        : item.sla_days_left === 0
                          ? 'срок сегодня'
                          : `осталось ${item.sla_days_left} дн.`}
                    </span>
                  )}
                </dd>
              </dl>
              <div className="form-actions">
                {canEdit && (
                  <Link
                    to={`/applications/${item.id}/edit`}
                    className="btn btn-ghost"
                  >
                    Редактировать заявку
                  </Link>
                )}
                {canSubmit && (
                  <button type="button" className="btn btn-primary" disabled={busy} onClick={submit}>
                    {busy ? 'Отправка…' : 'Отправить заявку'}
                  </button>
                )}
                {canReview && item.status === 'in_review' && (
                  <>
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={() => openReview('confirm')}
                    >
                      Подтвердить
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost"
                      onClick={() => openReview('return')}
                    >
                      Отправить на доработку
                    </button>
                  </>
                )}
                {canApprove && (
                  <button type="button" className="btn btn-primary" disabled={busy} onClick={approve}>
                    {busy ? 'Формирование PDF…' : 'Одобрить заявку'}
                  </button>
                )}
                {canChiefReturn && (
                  <button
                    type="button"
                    className="btn btn-ghost"
                    onClick={() => openReview('return')}
                  >
                    Отправить на доработку
                  </button>
                )}
              </div>
            </div>

            <div className="application-overview-map">
              <div className="overview-map-head">
                <h3>Область полёта</h3>
              </div>
              <ApplicationMap geometry={item.area_geojson} />
            </div>
          </div>

        {(document || controlAct) && (
        <div className="detail-section">
          <h3>Документы</h3>
          {document && (
            <div className="doc-card">
              <div>
                <div className="doc-title">{document.doc_type_display}</div>
                <div className="mono">{document.number}</div>
                <div className="muted small">
                  {document.status_display}
                  {document.approved_by_name ? ` · ${document.approved_by_name}` : ''}
                </div>
                <div className="muted small">
                  Утверждено: {fmtDateTime(document.approved_at)}
                </div>
              </div>
              <div className="doc-actions">
                <a className="btn btn-primary btn-small" href={`/api/documents/${document.id}/download/`}>
                  Скачать PDF
                </a>
                <Link className="btn btn-ghost btn-small" to={`/verify/${document.qr_token}`}>
                  Проверка QR
                </Link>
              </div>
            </div>
          )}

          {controlAct && (
            <div className="doc-card doc-card-secondary">
              <div>
                <div className="doc-title">{controlAct.doc_type_display}</div>
                <div className="mono">{controlAct.number}</div>
                <div className="muted small">
                  {controlAct.status_display}
                  {controlAct.approved_by_name
                    ? ` · ${controlAct.approved_by_name}`
                    : ''}
                </div>
                <div className="muted small">
                  Утверждён: {fmtDateTime(controlAct.approved_at)}
                </div>
              </div>
              <div className="doc-actions">
                {controlAct.download_url && (
                  <a
                    className="btn btn-primary btn-small"
                    href={`/api/documents/${controlAct.id}/download/`}
                  >
                    Скачать акт
                  </a>
                )}
                <Link
                  className="btn btn-ghost btn-small"
                  to={`/verify/${controlAct.qr_token}`}
                >
                  Проверка QR
                </Link>
              </div>
            </div>
          )}

          {document?.approvals.length ? (
            <div className="approvals">
              <h3>Решения</h3>
              {document.approvals.map((approval) => (
                <div key={approval.id} className="approval-row">
                  <span className="badge badge-ok">{approval.decision === 'approved' ? 'Утверждено' : 'Отклонено'}</span>
                  <span>{approval.user_name}</span>
                  <span className="muted">{approval.comment || '—'}</span>
                  <span className="muted small">{fmtDateTime(approval.created_at)}</span>
                </div>
              ))}
            </div>
          ) : null}
        </div>
        )}

        {showMaterials && (
        <div className="detail-section materials-panel">
          <h3>{materialsVisible ? 'Материалы АФС' : 'Загрузка материалов'}</h3>
          {materials ? (
            <>
              <MaterialUpload
                applicationId={item.id}
                batch={materials}
                canUpload={canUpload}
                canAnnotate={['officer', 'chief', 'admin'].includes(
                  user?.role || '',
                )}
                onChanged={async (nextBatch) => {
                  if (nextBatch) setMaterials(nextBatch)
                  await load()
                  if (!nextBatch) await loadMaterials()
                }}
              />

              {materialsVisible && materials.review_decision === 'accepted' && (
                <div className="alert alert-success">
                  Заявка закрыта, акт контрольного просмотра сформирован
                  {materials.reviewed_by_name
                    ? ` · ${materials.reviewed_by_name}`
                    : ''}
                  {materials.review_comment ? `: ${materials.review_comment}` : '.'}
                </div>
              )}

              {materialsVisible && materials.review_decision === 'refused' && (
                <div className="alert alert-error">
                  Отказано в выдаче акта
                  {materials.review_comment ? `: ${materials.review_comment}` : '.'}
                </div>
              )}

              {materialsVisible && materials.review_decision === 'returned' && (
                <div className="alert alert-warn">
                  Материалы возвращены на доработку
                  {materials.review_comment ? `: ${materials.review_comment}` : '.'}
                </div>
              )}

              {materialsVisible && canReviewMaterials && (
                <div className="material-review">
                  <h3>Контрольный просмотр АФС</h3>
                  <p className="muted small">
                    Проверьте файлы и закройте заявку с формированием акта
                    контрольного просмотра АФС либо откажите в выдаче акта.
                    Причина обязательна при отказе.
                  </p>
                  <label className="field">
                    <span>Комментарий контрольного просмотра</span>
                    <textarea
                      rows={3}
                      value={materialComment}
                      onChange={(event) => setMaterialComment(event.target.value)}
                      placeholder="Замечания по составу, качеству или полноте материалов"
                    />
                  </label>
                  {materialReviewError && (
                    <div className="alert alert-error">{materialReviewError}</div>
                  )}
                  <div className="form-actions">
                    <button
                      type="button"
                      className="btn btn-primary"
                      disabled={materialReviewBusy}
                      onClick={() => reviewMaterials('accepted')}
                    >
                      {materialReviewBusy
                        ? 'Сохранение…'
                        : 'Закрыть и сформировать акт'}
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-danger-text"
                      disabled={materialReviewBusy}
                      onClick={() => reviewMaterials('refused')}
                    >
                      Отказать в выдаче акта
                    </button>
                  </div>
                </div>
              )}
            </>
          ) : (
            <p className="muted">Загрузка материалов…</p>
          )}
        </div>
        )}

        <div className="history-toggle">
          <button
            type="button"
            className="history-link"
            aria-expanded={historyOpen}
            onClick={() => setHistoryOpen((value) => !value)}
          >
            {historyOpen ? 'Скрыть историю' : 'Показать историю'}
          </button>
        </div>

        {historyOpen && (
          <div className="detail-section history-panel">
            <h3>История</h3>
            <ol className="timeline">
              {item.history.map((entry) => (
                <li key={entry.id}>
                  <span className={`dot status-${entry.status}`} />
                  <div>
                    <div className="timeline-title">{entry.status_display}</div>
                    <div className="muted small">
                      {fmtDateTime(entry.created_at)}
                      {entry.changed_by_name ? ` · ${entry.changed_by_name}` : ''}
                    </div>
                    {entry.comment && <div className="small">{entry.comment}</div>}
                  </div>
                </li>
              ))}
            </ol>
          </div>
        )}
      </section>

      {reviewAction && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) closeReview()
          }}
        >
          <div
            className="modal-card"
            role="dialog"
            aria-modal="true"
            aria-labelledby="review-modal-title"
          >
            <h2 id="review-modal-title">{reviewTitle}</h2>
            <p className="muted small">{reviewDescription}</p>
            <label className="field">
              <span>
                Комментарий{reviewCommentRequired ? ' (обязательно)' : ''}
              </span>
              <textarea
                rows={4}
                value={reviewComment}
                onChange={(event) => setReviewComment(event.target.value)}
                placeholder={
                  reviewCommentRequired
                    ? 'Укажите причину'
                    : 'Необязательный комментарий'
                }
                autoFocus
              />
            </label>

            {reviewError && <div className="alert alert-error">{reviewError}</div>}

            <div className="modal-actions">
              <button
                type="button"
                className="btn btn-ghost"
                onClick={closeReview}
                disabled={reviewBusy}
              >
                Отмена
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={submitReview}
                disabled={reviewBusy}
              >
                {reviewBusy ? 'Сохранение…' : reviewTitle}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
