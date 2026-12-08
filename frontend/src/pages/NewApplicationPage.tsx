import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import { MapDraw } from '../components/MapDraw'
import { parseAreaFiles } from '../utils/parseAreaFile'
import type {
  Aircraft,
  CreateApplicationPayload,
  GeoJSONGeometry,
  Operator,
} from '../types'

export function NewApplicationPage() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const [purpose, setPurpose] = useState('')
  const [aircraft, setAircraft] = useState<Aircraft[]>([])
  const [aircraftLoading, setAircraftLoading] = useState(true)
  const [aircraftId, setAircraftId] = useState<number | ''>('')
  const [aircraftType, setAircraftType] = useState('')
  const [aircraftReg, setAircraftReg] = useState('')
  const [validFrom, setValidFrom] = useState('')
  const [validTo, setValidTo] = useState('')
  const [geometry, setGeometry] = useState<GeoJSONGeometry | null>(null)
  const [areaHa, setAreaHa] = useState(0)
  const [operators, setOperators] = useState<Operator[]>([])
  const [operatorsLoading, setOperatorsLoading] = useState(true)
  const [operatorMode, setOperatorMode] = useState<'self' | 'employee'>('self')
  const [operatorId, setOperatorId] = useState<number | ''>('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [areaUploadOpen, setAreaUploadOpen] = useState(false)
  const [areaUploadError, setAreaUploadError] = useState('')
  const [areaUploadBusy, setAreaUploadBusy] = useState(false)
  const [importedGeometry, setImportedGeometry] =
    useState<GeoJSONGeometry | null>(null)
  const [mapVersion, setMapVersion] = useState(0)

  useEffect(() => {
    let mounted = true
    Promise.all([
      api.operators.list().catch(() => [] as Operator[]),
      api.aircraft.list().catch(() => [] as Aircraft[]),
    ]).then(([operatorList, aircraftList]) => {
      if (!mounted) return
      setOperators(operatorList)
      setAircraft(aircraftList)
      setOperatorsLoading(false)
      setAircraftLoading(false)
    })
    return () => {
      mounted = false
    }
  }, [])

  useEffect(() => {
    if (user && !user.is_operator) setOperatorMode('employee')
  }, [user])

  const handleGeometry = (next: GeoJSONGeometry | null, nextArea: number) => {
    setGeometry(next)
    setAreaHa(nextArea)
  }

  const handleAircraftChange = (value: string) => {
    const nextId = value ? Number(value) : ''
    setAircraftId(nextId)
    const selected = aircraft.find((item) => item.id === nextId)
    setAircraftType(selected?.aircraft_type || '')
    setAircraftReg(selected?.registration_number || '')
  }

  const openAreaUpload = () => {
    setAreaUploadError('')
    setAreaUploadOpen(true)
  }

  const handleAreaFile = async (files: FileList | null) => {
    if (!files?.length) return
    setAreaUploadBusy(true)
    setAreaUploadError('')
    try {
      const parsed = await parseAreaFiles(Array.from(files))
      setImportedGeometry(parsed.geometry)
      setMapVersion((value) => value + 1)
      handleGeometry(parsed.geometry, parsed.areaHa)
      setAreaUploadOpen(false)
    } catch (err) {
      setAreaUploadError(
        err instanceof Error ? err.message : 'Не удалось прочитать файл.',
      )
    } finally {
      setAreaUploadBusy(false)
    }
  }

  const save = async (submit: boolean) => {
    setError('')
    if (!geometry) {
      setError('Укажите область полёта на карте.')
      return
    }
    if (!user?.email || !user?.phone) {
      setError('Укажите актуальные e-mail и номер телефона в личном кабинете.')
      return
    }
    if (!aircraftId) {
      setError('Выберите БЛА из авиапарка.')
      return
    }
    if (operatorMode === 'employee' && !operatorId) {
      setError('Выберите оператора БЛА из списка сотрудников организации.')
      return
    }
    const payload: CreateApplicationPayload = {
      purpose,
      aircraft_type: aircraftType,
      aircraft_reg_number: aircraftReg,
      valid_from: validFrom,
      valid_to: validTo,
      area_geojson: geometry,
      area_ha: areaHa,
      operator_mode: operatorMode,
      operator: operatorMode === 'employee' ? Number(operatorId) : null,
    }
    setBusy(true)
    try {
      const created = await api.applications.create(payload)
      if (submit) {
        await api.applications.submit(created.id)
      }
      navigate(`/applications/${created.id}`)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Не удалось сохранить заявку.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Новая заявка на АФС</h1>
          <p className="muted">
            Заполните данные, укажите область полёта на карте и отправьте заявку в реестр.
          </p>
        </div>
      </div>

      {(!user?.email || !user?.phone) && (
        <div className="alert alert-warn">
          Укажите актуальные e-mail и номер телефона в личном кабинете.{' '}
          <Link to="/profile">Перейти в личный кабинет</Link>.
        </div>
      )}

      {!aircraftLoading && aircraft.length === 0 && (
        <div className="alert alert-warn">
          В авиапарке нет БЛА. Добавьте воздушное судно в личном кабинете.{' '}
          <Link to="/profile#aircraft">Перейти в авиапарк</Link>.
        </div>
      )}

      {error && <div className="alert alert-error">{error}</div>}

      <section className="panel application-overview">
        <div className="panel-head">
          <h2>Заявка</h2>
          <span className="area-pill">
            {areaHa ? `${areaHa.toLocaleString('ru-RU')} га` : 'площадь не задана'}
          </span>
        </div>
        <div className="application-overview-body">
          <div className="application-overview-info stack">
            <h3>Данные заявки</h3>
            <label className="field">
              <span>Цель аэрофотосъёмки</span>
              <textarea
                rows={3}
                value={purpose}
                onChange={(event) => setPurpose(event.target.value)}
                placeholder="Например: обновление ортофотоплана района"
                required
              />
            </label>
            <label className="field">
              <span>БЛА / воздушное судно</span>
              <select
                value={aircraftId}
                onChange={(event) => handleAircraftChange(event.target.value)}
                disabled={aircraftLoading || aircraft.length === 0}
                required
              >
                <option value="">— выберите БЛА из авиапарка —</option>
                {aircraft.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.aircraft_type} · {item.registration_number}
                  </option>
                ))}
              </select>
            </label>
            {aircraftId !== '' && (
              <div className="grid-2">
                <label className="field">
                  <span>Тип ВС / БПЛА</span>
                  <input
                    value={aircraftType}
                    readOnly
                    className="input-readonly"
                  />
                </label>
                <label className="field">
                  <span>Регистрационный номер</span>
                  <input
                    value={aircraftReg}
                    readOnly
                    className="input-readonly"
                  />
                </label>
              </div>
            )}
            <div className="grid-2">
              <label className="field">
                <span>Дата начала</span>
                <input
                  type="date"
                  value={validFrom}
                  onChange={(event) => setValidFrom(event.target.value)}
                  required
                />
              </label>
              <label className="field">
                <span>Дата окончания</span>
                <input
                  type="date"
                  value={validTo}
                  onChange={(event) => setValidTo(event.target.value)}
                  required
                />
              </label>
            </div>
            <div className="contact-note">
              <span className="small">
                {user?.email || 'e-mail не указан'} ·{' '}
                {user?.phone || 'телефон не указан'}
              </span>
            </div>

            <div className="operator-block">
              <h3>Оператор БЛА</h3>
              {user?.is_operator ? (
                <div className="operator-modes">
                  <label className="radio">
                    <input
                      type="radio"
                      name="operator-mode"
                      checked={operatorMode === 'self'}
                      onChange={() => setOperatorMode('self')}
                    />
                    <span>
                      <strong>Оператор — заявитель</strong>
                      <small className="muted">
                        {user.display_name}
                        {user.phone ? ` · ${user.phone}` : ''}
                      </small>
                    </span>
                  </label>
                  <label className="radio">
                    <input
                      type="radio"
                      name="operator-mode"
                      checked={operatorMode === 'employee'}
                      onChange={() => setOperatorMode('employee')}
                    />
                    <span>
                      <strong>Другой сотрудник организации</strong>
                      <small className="muted">
                        Выбрать оператора из списка организации
                      </small>
                    </span>
                  </label>
                </div>
              ) : (
                <p className="muted small">
                  Вы оформляете заявку как ответственное лицо организации и не
                  отмечены как оператор БЛА. Выберите оператора из списка сотрудников.
                </p>
              )}

              {(operatorMode === 'employee' || !user?.is_operator) && (
                <label className="field">
                  <span>Сотрудник организации</span>
                  <select
                    value={operatorId}
                    onChange={(event) =>
                      setOperatorId(event.target.value ? Number(event.target.value) : '')
                    }
                    disabled={operatorsLoading}
                    required
                  >
                    <option value="">— выберите оператора —</option>
                    {operators.map((operator) => (
                      <option key={operator.id} value={operator.id}>
                        {operator.full_name}
                        {operator.phone ? ` · ${operator.phone}` : ''}
                      </option>
                    ))}
                  </select>
                </label>
              )}

              {!operatorsLoading && operators.length === 0 && (
                <p className="muted small">
                  В организации пока нет операторов БЛА.{' '}
                  <Link to="/profile#operators">Добавить оператора</Link>.
                </p>
              )}
            </div>

            <div className="form-actions">
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy}
                onClick={() => save(true)}
              >
                {busy ? 'Сохранение…' : 'Создать и отправить'}
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                disabled={busy}
                onClick={() => save(false)}
              >
                Сохранить черновик
              </button>
            </div>
          </div>

          <div className="application-overview-map">
            <div className="overview-map-head">
              <h3>Область полёта</h3>
            </div>
            <MapDraw
              key={mapVersion}
              onChange={handleGeometry}
              showOverlays={false}
              initialGeometry={importedGeometry}
              onUploadArea={openAreaUpload}
            />
          </div>
        </div>
      </section>

      {areaUploadOpen && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !areaUploadBusy) {
              setAreaUploadOpen(false)
            }
          }}
        >
          <div
            className="modal-card"
            role="dialog"
            aria-modal="true"
            aria-labelledby="area-upload-title"
          >
            <h2 id="area-upload-title">Импорт области полёта</h2>
            <p className="muted small">
              Поддерживаются KML, Shapefile (.zip или .shp с файлами .dbf/.prj)
              и GeoJSON. Из файлов используется только пространственная
              составляющая — атрибуты не анализируются.
            </p>
            <label className="field">
              <span>Файл</span>
              <input
                type="file"
                accept=".kml,.zip,.shp,.dbf,.prj,.cpg,.geojson,.json"
                multiple
                disabled={areaUploadBusy}
                onChange={(event) => handleAreaFile(event.target.files)}
              />
            </label>
            {areaUploadBusy && (
              <p className="muted small">Чтение файла…</p>
            )}
            {areaUploadError && (
              <div className="alert alert-error">{areaUploadError}</div>
            )}
            <div className="modal-actions">
              <button
                type="button"
                className="btn btn-ghost"
                disabled={areaUploadBusy}
                onClick={() => setAreaUploadOpen(false)}
              >
                Отмена
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
