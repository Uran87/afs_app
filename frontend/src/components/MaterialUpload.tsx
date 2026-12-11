import { useRef, useState } from 'react'
import { api, ApiError } from '../api'
import type {
  MaterialAnnotation,
  MaterialBatch,
  MaterialFile,
  MaterialUploadInit,
} from '../types'
import { randomId } from '../utils/randomId'

interface UploadItem {
  key: string
  name: string
  size: number
  progress: number
  status: 'uploading' | 'done' | 'error'
  error?: string
}

interface Props {
  applicationId: number
  batch: MaterialBatch
  canUpload: boolean
  canAnnotate?: boolean
  onChanged: (batch?: MaterialBatch) => void
}

function formatDateTime(value: string): string {
  return new Date(value).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatBytes(value: number): string {
  if (value < 1024) return `${value} Б`
  if (value < 1024 ** 2) return `${(value / 1024).toFixed(1)} КБ`
  if (value < 1024 ** 3) return `${(value / 1024 ** 2).toFixed(1)} МБ`
  return `${(value / 1024 ** 3).toFixed(2)} ГБ`
}

function putPart(
  url: string,
  blob: Blob,
  onLoaded: (loaded: number) => void,
): Promise<string> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('PUT', url)
    xhr.setRequestHeader('Content-Type', 'application/octet-stream')
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onLoaded(event.loaded)
    }
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        const etag = xhr.getResponseHeader('ETag') || xhr.getResponseHeader('etag')
        if (!etag) {
          reject(new Error('S3 не вернул ETag. Проверьте CORS и ExposeHeaders.'))
          return
        }
        resolve(etag.replace(/"/g, ''))
      } else {
        reject(new Error(`S3 вернул ${xhr.status}`))
      }
    }
    xhr.onerror = () => reject(new Error('Сетевая ошибка при загрузке части'))
    xhr.send(blob)
  })
}

export function MaterialUpload({
  applicationId,
  batch,
  canUpload,
  canAnnotate = false,
  onChanged,
}: Props) {
  const inputRef = useRef<HTMLInputElement | null>(null)
  const [uploads, setUploads] = useState<UploadItem[]>([])
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [annotationFile, setAnnotationFile] = useState<MaterialFile | null>(null)
  const [annotations, setAnnotations] = useState<MaterialAnnotation[]>([])
  const [annotationText, setAnnotationText] = useState('')
  const [annotationError, setAnnotationError] = useState('')
  const [annotationBusy, setAnnotationBusy] = useState(false)

  const updateItem = (key: string, patch: Partial<UploadItem>) => {
    setUploads((prev) =>
      prev.map((item) => (item.key === key ? { ...item, ...patch } : item)),
    )
  }

  const uploadFile = async (file: File) => {
    const key = randomId()
    const item: UploadItem = {
      key,
      name: file.name,
      size: file.size,
      progress: 0,
      status: 'uploading',
    }
    setUploads((prev) => [...prev, item])
    let init: MaterialUploadInit | null = null
    try {
      if (!file.size) throw new Error('Файл пустой.')
      init = await api.materials.initUpload(applicationId, {
        filename: file.name,
        content_type: file.type || 'application/octet-stream',
        size_bytes: file.size,
      })
      const parts: Array<{ part_number: number; etag: string }> = []
      for (let start = 1; start <= init.part_count; start += 50) {
        const end = Math.min(start + 49, init.part_count)
        const numbers = Array.from({ length: end - start + 1 }, (_, index) => start + index)
        const presigned = await api.materials.presignParts(init.id, numbers)
        for (const part of presigned.parts) {
          const from = (part.part_number - 1) * init.part_size
          const to = Math.min(from + init.part_size, file.size)
          const blob = file.slice(from, to)
          const etag = await putPart(part.url, blob, (loaded) => {
            const totalLoaded = from + loaded
            updateItem(key, {
              progress: Math.min(99, Math.round((totalLoaded / file.size) * 100)),
            })
          })
          parts.push({ part_number: part.part_number, etag })
          updateItem(key, {
            progress: Math.min(99, Math.round((to / file.size) * 100)),
          })
        }
      }
      const updatedBatch = await api.materials.completeUpload(init.id, parts)
      updateItem(key, { progress: 100, status: 'done' })
      onChanged(updatedBatch)
    } catch (err) {
      if (init) {
        api.materials.abortUpload(init.id).catch(() => undefined)
      }
      const detail = err instanceof ApiError ? err.detail : (err as Error).message
      updateItem(key, { status: 'error', error: detail })
    }
  }

  const handleFiles = async (files: FileList | null) => {
    if (!files?.length) return
    setError('')
    try {
      for (const file of Array.from(files)) {
        await uploadFile(file)
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Не удалось загрузить файл.',
      )
    } finally {
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  const alreadySubmitted = batch.status === 'submitted'
  const previewFiles = batch.files.filter(
    (file) => file.content_type.startsWith('image/') && file.download_url,
  )
  const allReady =
    batch.file_count > 0 &&
    batch.files.length > 0 &&
    batch.files.every((file) => file.status === 'ready')

  const submitForReview = async () => {
    setSubmitting(true)
    setError('')
    try {
      const updated = await api.materials.submit(applicationId)
      onChanged(updated)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Не удалось отправить материалы.')
    } finally {
      setSubmitting(false)
    }
  }

  const openAnnotations = (file: MaterialFile) => {
    setAnnotationFile(file)
    setAnnotations(file.annotations || [])
    setAnnotationText('')
    setAnnotationError('')
  }

  const closeAnnotations = () => {
    if (annotationBusy) return
    setAnnotationFile(null)
    setAnnotations([])
    setAnnotationText('')
    setAnnotationError('')
  }

  const addAnnotation = async () => {
    if (!annotationFile) return
    if (!annotationText.trim()) {
      setAnnotationError('Введите текст замечания.')
      return
    }
    setAnnotationBusy(true)
    setAnnotationError('')
    try {
      const created = await api.materials.addAnnotation(
        annotationFile.id,
        annotationText.trim(),
      )
      setAnnotations((prev) => [...prev, created])
      setAnnotationText('')
      onChanged()
    } catch (err) {
      setAnnotationError(
        err instanceof ApiError ? err.detail : 'Не удалось добавить замечание.',
      )
    } finally {
      setAnnotationBusy(false)
    }
  }

  const toggleAnnotation = async (annotation: MaterialAnnotation) => {
    setAnnotationBusy(true)
    setAnnotationError('')
    try {
      const updated = await api.materials.resolveAnnotation(
        annotation.id,
        !annotation.resolved,
      )
      setAnnotations((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item)),
      )
      onChanged()
    } catch (err) {
      setAnnotationError(
        err instanceof ApiError ? err.detail : 'Не удалось изменить замечание.',
      )
    } finally {
      setAnnotationBusy(false)
    }
  }

  return (
    <div className="materials">
      {canUpload && (
        <div className="upload-box">
          <div>
            <strong>Загрузка материалов АФС</strong>
            <div className="muted small">
              Файлы уходят напрямую в S3, поддерживается докачка частями.
            </div>
          </div>
          <input
            ref={inputRef}
            type="file"
            multiple
            className="hidden-input"
            onChange={(event) => handleFiles(event.target.files)}
          />
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => inputRef.current?.click()}
          >
            Выбрать файлы
          </button>
        </div>
      )}

      {error && <div className="alert alert-error">{error}</div>}

      {uploads.length > 0 && (
        <div className="upload-list">
          {uploads.map((item) => (
            <div key={item.key} className="upload-row">
              <div className="upload-meta">
                <span className="clamp">{item.name}</span>
                <span className="muted small">{formatBytes(item.size)}</span>
              </div>
              <div className="progress">
                <div className="progress-bar" style={{ width: `${item.progress}%` }} />
              </div>
              <div className="upload-state">
                {item.status === 'error' ? (
                  <span className="text-danger">{item.error}</span>
                ) : item.status === 'done' ? (
                  <span className="badge badge-ok">Загружен</span>
                ) : (
                  <span className="muted small">{item.progress}%</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {alreadySubmitted ? (
        <div className="submit-box submit-box-done">
          <div>
            <strong>АФС на контрольном просмотре</strong>
            <div className="muted small">
              {batch.submitted_by_name
                ? `Отправил: ${batch.submitted_by_name}. `
                : ''}
              {batch.submitted_at
                ? `Дата: ${new Date(batch.submitted_at).toLocaleString('ru-RU')}.`
                : ''}
            </div>
          </div>
          <span className="badge status-materials_review">
            АФС на контрольном просмотре
          </span>
        </div>
      ) : canUpload ? (
        <button
          type="button"
          className="btn btn-primary"
          disabled={!allReady || submitting}
          onClick={submitForReview}
        >
          {submitting ? 'Отправка…' : 'Отправить материалы на рассмотрение'}
        </button>
      ) : null}

      <div className="file-list">
        <div className="file-list-head">
          <strong>Файлы в заявке</strong>
          <span className="muted small">
            {batch.file_count} · {formatBytes(batch.total_bytes)}
          </span>
        </div>
        {previewFiles.length > 0 && (
          <div className="material-previews">
            {previewFiles.map((file) => (
              <a
                key={file.id}
                className="material-preview"
                href={file.download_url || '#'}
                target="_blank"
                rel="noreferrer"
                title={file.original_name}
              >
                <img
                  src={file.download_url || ''}
                  alt={file.original_name}
                  loading="lazy"
                />
                <span>{file.original_name}</span>
              </a>
            ))}
          </div>
        )}
        {batch.files.length === 0 ? (
          <p className="muted">Материалы ещё не загружены.</p>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Файл</th>
                  <th>Размер</th>
                  <th>Статус</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {batch.files.map((file) => (
                  <tr key={file.id}>
                    <td className="clamp">{file.original_name}</td>
                    <td>{formatBytes(file.size_bytes)}</td>
                    <td>
                      <span className={`badge status-${file.status}`}>
                        {file.status_display}
                      </span>
                    </td>
                    <td className="actions">
                      <div className="row-actions">
                        {file.download_url && (
                          <a
                            className="btn btn-ghost btn-small"
                            href={file.download_url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            Скачать
                          </a>
                        )}
                        {(canAnnotate || file.annotations.length > 0) && (
                          <button
                            type="button"
                            className="btn btn-ghost btn-small"
                            onClick={() => openAnnotations(file)}
                          >
                            Замечания
                            {file.annotations.length > 0
                              ? ` (${file.annotations.length})`
                              : ''}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {annotationFile && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) closeAnnotations()
          }}
        >
          <div
            className="modal-card annotation-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="annotation-modal-title"
          >
            <h2 id="annotation-modal-title">Замечания по файлу</h2>
            <p className="muted small">{annotationFile.original_name}</p>

            <div className="annotation-list">
              {annotations.length === 0 ? (
                <p className="muted">Замечаний нет.</p>
              ) : (
                annotations.map((annotation) => (
                  <div
                    key={annotation.id}
                    className={`annotation-item${
                      annotation.resolved ? ' annotation-resolved' : ''
                    }`}
                  >
                    <div className="annotation-head">
                      <strong>{annotation.author_name || 'Пользователь'}</strong>
                      <span
                        className={`badge ${
                          annotation.resolved
                            ? 'badge-ok'
                            : 'status-revision_requested'
                        }`}
                      >
                        {annotation.resolved ? 'Исправлено' : 'Открыто'}
                      </span>
                    </div>
                    <p>{annotation.comment}</p>
                    <div className="muted small">
                      {formatDateTime(annotation.created_at)}
                      {annotation.resolved_at && annotation.resolved_by_name
                        ? ` · исправил ${annotation.resolved_by_name} ${formatDateTime(
                            annotation.resolved_at,
                          )}`
                        : ''}
                    </div>
                    {canAnnotate && (
                      <div className="form-actions">
                        <button
                          type="button"
                          className="btn btn-ghost btn-small"
                          disabled={annotationBusy}
                          onClick={() => toggleAnnotation(annotation)}
                        >
                          {annotation.resolved
                            ? 'Вернуть в работу'
                            : 'Отметить исправленным'}
                        </button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>

            {canAnnotate && (
              <div className="annotation-form">
                <label className="field">
                  <span>Новое замечание</span>
                  <textarea
                    rows={3}
                    value={annotationText}
                    onChange={(event) => setAnnotationText(event.target.value)}
                    placeholder="Например: не хватает перекрытия кадров"
                  />
                </label>
                {annotationError && (
                  <div className="alert alert-error">{annotationError}</div>
                )}
                <div className="form-actions">
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={annotationBusy}
                    onClick={addAnnotation}
                  >
                    {annotationBusy ? 'Сохранение…' : 'Добавить замечание'}
                  </button>
                </div>
              </div>
            )}

            {!canAnnotate && annotationError && (
              <div className="alert alert-error">{annotationError}</div>
            )}

            <div className="modal-actions">
              <button
                type="button"
                className="btn btn-ghost"
                onClick={closeAnnotations}
                disabled={annotationBusy}
              >
                Закрыть
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
