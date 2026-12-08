import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import { MapDraw } from '../components/MapDraw'
import { formatRegistryNumber } from '../utils/formatRegistryNumber'
import type { ApplicationSummary, GeoJSONGeometry } from '../types'

function fmtDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString('ru-RU') : '—'
}

export function ApplicationMapSearchPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [results, setResults] = useState<ApplicationSummary[]>([])
  const [selectedArea, setSelectedArea] = useState<number | null>(null)
  const [searched, setSearched] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  if (!user || !['reviewer', 'admin'].includes(user.role)) {
    return <Navigate to="/" replace />
  }

  const search = async (geometry: GeoJSONGeometry | null, areaHa: number) => {
    setSelectedArea(geometry ? areaHa : null)
    setError('')
    if (!geometry) {
      setResults([])
      setSearched(false)
      return
    }
    setLoading(true)
    try {
      setResults(await api.applications.searchArea(geometry))
      setSearched(true)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Не удалось найти заявки по выбранной территории.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Карта заявок</h1>
          <p className="muted">
            Выделите территорию на карте, чтобы найти заявки на аэрофотосъёмку
            в этих границах. Из результатов можно сразу открыть заявку, включая
            закрытые.
          </p>
        </div>
        {selectedArea !== null && (
          <span className="area-pill">
            {selectedArea.toLocaleString('ru-RU')} га
          </span>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="map-search-layout">
        <section className="panel">
          <div className="panel-head">
            <h2>Территория поиска</h2>
          </div>
          <MapDraw onChange={search} />
        </section>

        <section className="panel search-panel">
          <div className="panel-head">
            <h2>Заявки на территории</h2>
            {searched && <span className="muted small">Найдено: {results.length}</span>}
          </div>

          {loading ? (
            <p className="muted">Поиск заявок…</p>
          ) : !searched ? (
            <div className="search-placeholder muted">
              <p>Нарисуйте полигон на карте.</p>
              <p className="small">
                Поиск учитывает пересечение выбранной территории с участками
                заявок.
              </p>
            </div>
          ) : results.length === 0 ? (
            <div className="search-placeholder">
              <p>На выбранной территории заявок нет.</p>
              <p className="muted small">
                Измените границы участка или нарисуйте другой полигон.
              </p>
            </div>
          ) : (
            <div className="search-results">
              {results.map((item) => (
                <article
                  key={item.id}
                  className="search-result clickable-row"
                  tabIndex={0}
                  role="link"
                  onClick={() => navigate(`/applications/${item.id}`)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault()
                      navigate(`/applications/${item.id}`)
                    }
                  }}
                >
                  <div className="search-result-main">
                    <div className="search-result-head">
                      <span className="mono">
                        {formatRegistryNumber(item.registry_number, item.id)}
                      </span>
                      <span className={`badge status-${item.status}`}>
                        {item.status_display}
                      </span>
                    </div>
                    <div>{item.purpose}</div>
                    <div className="muted small">
                      {item.organization_name} · Оператор: {item.operator_name || '—'}
                    </div>
                    <div className="muted small">
                      Период: {fmtDate(item.valid_from)} — {fmtDate(item.valid_to)} ·{' '}
                      {Number(item.area_ha).toLocaleString('ru-RU')} га
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
