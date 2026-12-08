import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import { MapDraw } from '../components/MapDraw'
import { formatRegistryNumber } from '../utils/formatRegistryNumber'
import type {
  Aircraft,
  ApplicationDetail,
  CreateApplicationPayload,
  GeoJSONGeometry,
  Operator,
} from '../types'

export function EditApplicationPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const [item, setItem] = useState<ApplicationDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [purpose, setPurpose] = useState('')
  const [aircraft, setAircraft] = useState<Aircraft[]>([])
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
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let mounted = true
    if (!id) return
    setLoading(true)
    setError('')
    Promise.all([
      api.applications.get(Number(id)),
      api.operators.list().catch(() => [] as Operator[]),
      api.aircraft.list().catch(() => [] as Aircraft[]),
    ])
      .then(([application, operatorList, aircraftList]) => {
        if (!mounted) return
        if (
          application.applicant !== user?.id ||
          !['draft', 'revision_requested'].includes(application.status)
        ) {
          setError('Эту заявку нельзя редактировать.')
          return
        }
        setItem(application)
        setPurpose(application.purpose)
        setAircraftType(application.aircraft_type)
        setAircraftReg(application.aircraft_reg_number)
        const currentAircraft = aircraftList.find(
          (item) =>
            item.aircraft_type === application.aircraft_type &&
            item.registration_number === application.aircraft_reg_number,
        )
        setAircraftId(currentAircraft?.id ?? '')
        setAircraft(aircraftList)
        setValidFrom(application.valid_from)
        setValidTo(application.valid_to)
        setGeometry(application.area_geojson)
        setAreaHa(Number(application.area_ha))
        setOperatorMode(application.operator_mode)
        setOperatorId(application.operator ?? '')
        setOperators(operatorList)
      })
      .catch((err) => {
        if (mounted) {
          setError(
            err instanceof ApiError
              ? err.detail
              : 'Не удалось загрузить заявку.',
          )
        }
      })
      .finally(() => {
        if (mounted) {
          setLoading(false)
          setOperatorsLoading(false)
        }
      })
    return () => {
      mounted = false
    }
  }, [id, user?.id])

  const handleGeometry = (next: GeoJSONGeometry | null, nextArea: number) => {
    setGeometry(next)
    setAreaHa(nextArea)
  }

  const handleAircraftChange = (value: string) => {
    const nextId = value ? Number(value) : ''
    setAircraftId(nextId)
    const selected = aircraft.find((item) => item.id === nextId)
    if (selected) {
      setAircraftType(selected.aircraft_type)
      setAircraftReg(selected.registration_number)
    }
  }

  const save = async (submit: boolean) => {
    if (!item) return
    setError('')
    if (!geometry) {
      setError('Укажите область полёта на карте.')
      return
    }
    if (!user?.email || !user?.phone) {
      setError('Укажите актуальные e-mail и номер телефона в личном кабинете.')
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
      const updated = await api.applications.update(item.id, payload)
      if (submit) {
        await api.applications.submit(updated.id)
      }
      navigate(`/applications/${updated.id}`)
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : 'Не удалось сохранить заявку.',
      )
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <div className="panel muted">Загрузка…</div>
  if (!item) {
    return (
      <div className="page">
        <div className="alert alert-error">
          {error || 'Заявка недоступна для редактирования.'}
        </div>
        <Link to="/" className="btn btn-ghost">
          Вернуться к заявкам
        </Link>
      </div>
    )
  }

  const revision = [...item.history]
    .reverse()
    .find((entry) => entry.status === 'revision_requested')

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="crumbs">
            <Link to={`/applications/${item.id}`}>
              {formatRegistryNumber(item.registry_number, item.id)}
            </Link>{' '}
            / Редактирование
          </div>
          <h1>Редактирование заявки</h1>
          <p className="muted">
            Измените данные и область полёта, затем сохраните или отправьте
            заявку повторно.
          </p>
        </div>
      </div>

      {revision?.comment && (
        <div className="alert alert-warn">
          Возврат на доработку: {revision.comment}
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
                required
              />
            </label>
            <label className="field">
              <span>БЛА / воздушное судно</span>
              <select
                value={aircraftId}
                onChange={(event) => handleAircraftChange(event.target.value)}
              >
                <option value="">— выберите БЛА из авиапарка —</option>
                {aircraft.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.aircraft_type} · {item.registration_number}
                  </option>
                ))}
              </select>
            </label>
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
                {busy ? 'Сохранение…' : 'Сохранить и отправить'}
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                disabled={busy}
                onClick={() => save(false)}
              >
                Сохранить изменения
              </button>
            </div>
          </div>

          <div className="application-overview-map">
            <div className="overview-map-head">
              <h3>Область полёта</h3>
            </div>
            <MapDraw
              onChange={handleGeometry}
              showOverlays={false}
              initialGeometry={item.area_geojson}
            />
          </div>
        </div>
      </section>
    </div>
  )
}
