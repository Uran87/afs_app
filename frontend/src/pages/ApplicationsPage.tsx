import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import { MapDraw } from '../components/MapDraw'
import { formatRegistryNumber } from '../utils/formatRegistryNumber'
import type {
  ApplicationOrdering,
  ApplicationSummary,
  GeoJSONGeometry,
} from '../types'

function fmtDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString('ru-RU') : '—'
}

function actionStatusesForRole(role: string | undefined): Set<string> {
  switch (role) {
    case 'applicant':
      return new Set(['approved', 'revision_requested', 'act_refused'])
    case 'officer':
      return new Set(['in_review', 'materials_review'])
    case 'chief':
    case 'admin':
      return new Set([
        'in_review',
        'permission_approval',
        'materials_review',
      ])
    default:
      return new Set()
  }
}

export function ApplicationsPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [items, setItems] = useState<ApplicationSummary[]>([])
  const [ordering, setOrdering] = useState<ApplicationOrdering>('-date')
  const [overdueOnly, setOverdueOnly] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [mapMode, setMapMode] = useState(false)
  const [mapKey, setMapKey] = useState(0)
  const [areaResults, setAreaResults] = useState<ApplicationSummary[] | null>(
    null,
  )
  const [areaSearching, setAreaSearching] = useState(false)
  const [areaError, setAreaError] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [areaMin, setAreaMin] = useState('')
  const [areaMax, setAreaMax] = useState('')
  const [actionOnly, setActionOnly] = useState(false)
  const [hoveredId, setHoveredId] = useState<number | null>(null)
  const areaRequest = useRef(0)

  useEffect(() => {
    let mounted = true
    setLoading(true)
    setError('')
    api.applications
      .list(ordering, overdueOnly)
      .then((data) => mounted && setItems(data))
      .catch((err) => mounted && setError(err.message))
      .finally(() => mounted && setLoading(false))
    return () => {
      mounted = false
    }
  }, [ordering, overdueOnly])

  const isApplicant = user?.role === 'applicant'
  const actionStatuses = actionStatusesForRole(user?.role)
  const pageSubtitle = isApplicant
    ? 'Заявки на проведение аэрофотосъёмки и статусы их рассмотрения.'
    : user?.role === 'reviewer'
      ? 'Все заявки, включая закрытые: карта участка, документы и материалы для рецензирования.'
      : ''
  const areaIds = areaResults
    ? new Set(areaResults.map((item) => item.id))
    : null
  const visibleItems = areaIds
    ? items.filter((item) => areaIds.has(item.id))
    : items

  const filteredItems = visibleItems.filter((item) => {
    if (actionOnly && !actionStatuses.has(item.status)) return false
    if (statusFilter && item.status !== statusFilter) return false
    const created = item.created_at.slice(0, 10)
    if (dateFrom && created < dateFrom) return false
    if (dateTo && created > dateTo) return false
    const area = Number(item.area_ha)
    if (areaMin !== '' && area < Number(areaMin)) return false
    if (areaMax !== '' && area > Number(areaMax)) return false
    return true
  })
  const tableItems = actionOnly
    ? visibleItems.filter((item) => actionStatuses.has(item.status))
    : visibleItems

  const statusOptions = Array.from(
    new Map(items.map((item) => [item.status, item.status_display])).entries(),
  ).sort((left, right) => left[1].localeCompare(right[1], 'ru'))

  const hasFilters =
    actionOnly ||
    Boolean(statusFilter) ||
    Boolean(dateFrom) ||
    Boolean(dateTo) ||
    areaMin !== '' ||
    areaMax !== ''

  const resetFilters = () => {
    setActionOnly(false)
    setStatusFilter('')
    setDateFrom('')
    setDateTo('')
    setAreaMin('')
    setAreaMax('')
  }

  const searchByArea = async (
    geometry: GeoJSONGeometry | null,
    _areaHa: number,
  ) => {
    if (!geometry) {
      areaRequest.current += 1
      setAreaResults(null)
      setAreaSearching(false)
      setAreaError('')
      return
    }
    const request = ++areaRequest.current
    setAreaSearching(true)
    setAreaError('')
    try {
      const results = await api.applications.searchArea(geometry)
      if (request === areaRequest.current) setAreaResults(results)
    } catch (err) {
      if (request === areaRequest.current) {
        setAreaError(
          err instanceof ApiError
            ? err.detail
            : 'Не удалось найти заявки по выбранной области.',
        )
      }
    } finally {
      if (request === areaRequest.current) setAreaSearching(false)
    }
  }

  const clearAreaFilter = () => {
    areaRequest.current += 1
    setAreaResults(null)
    setAreaError('')
    setAreaSearching(false)
    setMapKey((value) => value + 1)
  }

  const toggleOrdering = (field: 'date' | 'name' | 'status') => {
    setOrdering((current) => {
      if (field === 'date') return current === '-date' ? 'date' : '-date'
      if (field === 'name') return current === 'name' ? '-name' : 'name'
      return current === 'status' ? '-status' : 'status'
    })
  }

  const sortMark = (field: 'date' | 'name' | 'status') => {
    if (field === 'date') {
      if (ordering === 'date') return '▲'
      if (ordering === '-date') return '▼'
    }
    if (field === 'name') {
      if (ordering === 'name') return '▲'
      if (ordering === '-name') return '▼'
    }
    if (field === 'status') {
      if (ordering === 'status') return '▲'
      if (ordering === '-status') return '▼'
    }
    return '↕'
  }

  const ariaSort = (
    field: 'date' | 'name' | 'status',
  ): 'ascending' | 'descending' | 'none' => {
    if (field === 'date') {
      if (ordering === 'date') return 'ascending'
      if (ordering === '-date') return 'descending'
    }
    if (field === 'name') {
      if (ordering === 'name') return 'ascending'
      if (ordering === '-name') return 'descending'
    }
    if (field === 'status') {
      if (ordering === 'status') return 'ascending'
      if (ordering === '-status') return 'descending'
    }
    return 'none'
  }

  const renderTable = (rows: ApplicationSummary[], compact = false) => (
    <div className={`table-wrap${compact ? ' journal-table' : ''}`}>
      <table className="table">
        <thead>
          <tr>
            <th>Номер</th>
            <th aria-sort={ariaSort('name')}>
              <button
                type="button"
                className="th-sort"
                onClick={() => toggleOrdering('name')}
              >
                Заявитель <span className="sort-mark">{sortMark('name')}</span>
              </button>
            </th>
            <th>Период</th>
            <th aria-sort={ariaSort('date')}>
              <button
                type="button"
                className="th-sort"
                onClick={() => toggleOrdering('date')}
              >
                {compact ? 'Дата' : 'Дата заявки'}{' '}
                <span className="sort-mark">{sortMark('date')}</span>
              </button>
            </th>
            {!compact && <th>Срок</th>}
            <th>Площадь</th>
            <th aria-sort={ariaSort('status')}>
              <button
                type="button"
                className="th-sort"
                onClick={() => toggleOrdering('status')}
              >
                Статус <span className="sort-mark">{sortMark('status')}</span>
              </button>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((item) => (
            <tr
              key={item.id}
              className="clickable-row"
              tabIndex={0}
              role="link"
              onMouseEnter={() => setHoveredId(item.id)}
              onMouseLeave={() => setHoveredId(null)}
              onClick={() => navigate(`/applications/${item.id}`)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  navigate(`/applications/${item.id}`)
                }
              }}
            >
              <td className="mono nowrap">
                {formatRegistryNumber(item.registry_number, item.id)}
              </td>
              <td>
                <div className="one-line" title={item.organization_name || ''}>
                  {item.organization_name}
                </div>
                <div
                  className="muted small one-line"
                  title={item.operator_name || ''}
                >
                  Оператор: {item.operator_name || '—'}
                </div>
              </td>
              <td className="nowrap">
                {fmtDate(item.valid_from)} — {fmtDate(item.valid_to)}
              </td>
              <td className="nowrap">{fmtDate(item.created_at)}</td>
              {!compact && (
              <td>
                  <div className="sla-cell">
                    <span>{fmtDate(item.sla_deadline)}</span>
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
                        {item.is_overdue
                          ? `Просрочено на ${Math.abs(item.sla_days_left)} дн.`
                          : item.sla_days_left === 0
                            ? 'Срок сегодня'
                            : `Осталось ${item.sla_days_left} дн.`}
                      </span>
                    )}
                  </div>
                </td>
              )}
              <td>{Number(item.area_ha).toLocaleString('ru-RU')} га</td>
              <td>
                <span className={`badge status-${item.status}`}>
                  {item.status_display}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )

  return (
    <div
      className={`page${
        mapMode ? ' journal-map-screen' : ' applications-table-mode'
      }`}
    >
      {!mapMode && (
      <div className="page-head applications-page-head">
        <div className="applications-head-main">
          <div className="applications-title-row">
            <h1>{isApplicant ? 'Мои заявки' : 'Заявки'}</h1>
            {!mapMode && (
              <div className="list-filters">
                {actionStatuses.size > 0 && (
                  <button
                    type="button"
                    className={`filter-chip${actionOnly ? ' active' : ''}`}
                    onClick={() => setActionOnly((value) => !value)}
                  >
                    Требуют действия
                  </button>
                )}
                <button
                  type="button"
                  className={`filter-chip${overdueOnly ? ' active' : ''}`}
                  onClick={() => setOverdueOnly((value) => !value)}
                >
                  {overdueOnly ? 'Показать все' : 'Просроченные'}
                </button>
                {areaResults && (
                  <>
                    <span className="filter-chip active">
                      По области: {areaResults.length}
                    </span>
                    <button
                      type="button"
                      className="filter-chip"
                      onClick={clearAreaFilter}
                    >
                      Сбросить область
                    </button>
                  </>
                )}
              </div>
            )}
          </div>
          {pageSubtitle && <p className="muted">{pageSubtitle}</p>}
        </div>
        <div className="page-head-actions">
          <button
            type="button"
            className="btn btn-ghost map-toggle-button"
            onClick={() => setMapMode((value) => !value)}
            aria-expanded={mapMode}
          >
            <svg
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              aria-hidden="true"
            >
              <path d="M9 3 3 5v16l6-2 6 2 6-2V3l-6 2-6-2Z" />
              <path d="M9 3v16M15 5v16" />
            </svg>
            <span>
              {mapMode ? 'Вернуться в режим таблицы' : 'Режим карты'}
            </span>
          </button>
          {isApplicant && (
            <Link to="/applications/new" className="btn btn-primary">
              Новая заявка
            </Link>
          )}
        </div>
      </div>
      )}

      {error && <div className="alert alert-error">{error}</div>}

      {mapMode ? (
        <div className="journal-map-layout">
          <aside className="journal-filters">
            <div className="panel-head">
              <h2>Фильтры</h2>
              <span className="muted small">
                Найдено: {filteredItems.length}
              </span>
            </div>

            <label className="field">
              <span>Статус</span>
              <select
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value)}
              >
                <option value="">Все статусы</option>
                {statusOptions.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>

            <div className="grid-2">
              <label className="field">
                <span>Дата с</span>
                <input
                  type="date"
                  value={dateFrom}
                  onChange={(event) => setDateFrom(event.target.value)}
                />
              </label>
              <label className="field">
                <span>Дата по</span>
                <input
                  type="date"
                  value={dateTo}
                  onChange={(event) => setDateTo(event.target.value)}
                />
              </label>
            </div>

            <div className="grid-2">
              <label className="field">
                <span>Площадь от, га</span>
                <input
                  type="number"
                  min="0"
                  value={areaMin}
                  onChange={(event) => setAreaMin(event.target.value)}
                />
              </label>
              <label className="field">
                <span>Площадь до, га</span>
                <input
                  type="number"
                  min="0"
                  value={areaMax}
                  onChange={(event) => setAreaMax(event.target.value)}
                />
              </label>
            </div>

            <label className="checkbox">
              <input
                type="checkbox"
                checked={overdueOnly}
                onChange={(event) => setOverdueOnly(event.target.checked)}
              />
              <span>Только просроченные</span>
            </label>

            {actionStatuses.size > 0 && (
              <label className="checkbox">
                <input
                  type="checkbox"
                  checked={actionOnly}
                  onChange={(event) => setActionOnly(event.target.checked)}
                />
                <span>Только требующие действия</span>
              </label>
            )}

            <div className="journal-area-filter">
              {areaSearching ? (
                <span className="muted small">Поиск по области…</span>
              ) : areaResults ? (
                <span className="small">
                  По области: <strong>{areaResults.length}</strong>
                </span>
              ) : (
                <span className="muted small">
                  Нарисуйте область на карте, чтобы отфильтровать заявки по
                  территории.
                </span>
              )}
              {areaResults && (
                <button
                  type="button"
                  className="btn btn-ghost btn-small"
                  onClick={clearAreaFilter}
                >
                  Сбросить область
                </button>
              )}
            </div>

            {areaError && <div className="alert alert-error">{areaError}</div>}

            {hasFilters && (
              <button
                type="button"
                className="btn btn-ghost btn-small"
                onClick={resetFilters}
              >
                Сбросить фильтры
              </button>
            )}
          </aside>

          <div className="journal-map-area">
            <MapDraw
              key={mapKey}
              onChange={searchByArea}
              applications={filteredItems}
              showApplicationsTile={false}
              drawOnDemand
              highlightedApplicationId={hoveredId}
            />
            <div className="journal-map-actions">
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => setMapMode(false)}
              >
                Вернуться в режим таблицы
              </button>
              {isApplicant && (
                <Link to="/applications/new" className="btn btn-primary">
                  Новая заявка
                </Link>
              )}
            </div>
          </div>

          <div className="journal-table-area">
            {loading ? (
              <div className="muted">Загрузка…</div>
            ) : filteredItems.length === 0 ? (
              <div className="journal-table-empty empty">
                <h3>Заявок не найдено</h3>
                <p className="muted small">
                  Измените фильтры или область на карте.
                </p>
              </div>
            ) : (
              renderTable(filteredItems, true)
            )}
          </div>
        </div>
      ) : (
        <>
          {loading ? (
            <div className="panel muted">Загрузка…</div>
          ) : tableItems.length === 0 ? (
            <div className="panel empty">
              <h3>
                {actionOnly
                  ? 'Нет заявок, требующих действия'
                  : areaResults
                    ? 'По выбранной области заявок нет'
                    : overdueOnly
                      ? 'Просроченных заявок нет'
                      : 'Заявок пока нет'}
              </h3>
              <p className="muted">
                {actionOnly
                  ? 'Измените фильтр или откройте заявки, требующие действия.'
                  : areaResults
                    ? 'Измените границы области на карте или сбросьте фильтр.'
                    : overdueOnly
                      ? 'Все заявки рассмотрены в срок.'
                      : isApplicant
                        ? 'Создайте первую заявку и укажите область полёта на карте.'
                        : 'После подачи заявка появится в этом реестре.'}
              </p>
              {areaResults ? (
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={clearAreaFilter}
                >
                  Сбросить область
                </button>
              ) : (
                isApplicant &&
                !overdueOnly &&
                !actionOnly && (
                  <Link to="/applications/new" className="btn btn-primary">
                    Создать заявку
                  </Link>
                )
              )}
            </div>
          ) : (
            renderTable(tableItems)
          )}
        </>
      )}
    </div>
  )
}
