import type {
  AdminOrganization,
  Aircraft,
  ApplicationDetail,
  AuditEventItem,
  ApplicationOrdering,
  ApplicationReviewAction,
  ApplicationSummary,
  CreateApplicationPayload,
  DocumentInfo,
  GeoJSONGeometry,
  MaterialAnnotation,
  MaterialBatch,
  MaterialUploadInit,
  NotificationItem,
  NotificationsResponse,
  Operator,
  ReportFilters,
  ReportSummary,
  PresignedPart,
  PublicDocument,
  User,
  UserJournalItem,
} from './types'

export class ApiError extends Error {
  status: number
  detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.status = status
    this.detail = detail
  }
}

function getCookie(name: string): string | null {
  const value = document.cookie
    .split('; ')
    .find((row) => row.startsWith(`${name}=`))
    ?.split('=')[1]
  return value ? decodeURIComponent(value) : null
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  const method = (options.method || 'GET').toUpperCase()
  if (options.body && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = getCookie('csrftoken')
    if (csrf) headers.set('X-CSRFToken', csrf)
  }
  const response = await fetch(`/api${path}`, {
    ...options,
    headers,
    credentials: 'include',
  })
  if (response.status === 204) {
    return undefined as T
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const firstValue =
      data && typeof data === 'object'
        ? Object.values(data).flat().find((value) => typeof value === 'string')
        : null
    const detail =
      (data && (data.detail || data.non_field_errors?.[0])) ||
      firstValue ||
      `Ошибка запроса (${response.status})`
    const detailText = String(detail)
    if (
      response.status === 401 ||
      (response.status === 403 &&
        /учетные данные|credentials were not provided/i.test(detailText))
    ) {
      window.dispatchEvent(new CustomEvent('auth:required'))
    }
    throw new ApiError(response.status, detailText)
  }
  return data as T
}

export const api = {
  csrf: () => request<{ detail: string }>('/auth/csrf/'),
  login: (username: string, password: string) =>
    request<User>('/auth/login/', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  logout: () => request<void>('/auth/logout/', { method: 'POST' }),
  me: () => request<User>('/auth/me/'),
  updateProfile: (payload: { full_name: string; email: string; phone: string }) =>
    request<User>('/auth/me/', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  changePassword: (oldPassword: string, newPassword: string) =>
    request<{ detail: string }>('/auth/change-password/', {
      method: 'POST',
      body: JSON.stringify({
        old_password: oldPassword,
        new_password: newPassword,
      }),
    }),
  applications: {
    list: (ordering: ApplicationOrdering = '-date', overdue = false) =>
      request<ApplicationSummary[]>(
        `/applications/?ordering=${encodeURIComponent(ordering)}${
          overdue ? '&overdue=1' : ''
        }`,
      ),
    get: (id: number) => request<ApplicationDetail>(`/applications/${id}/`),
    searchArea: (area: GeoJSONGeometry) =>
      request<ApplicationSummary[]>('/applications/search/', {
        method: 'POST',
        body: JSON.stringify({ area_geojson: area }),
      }),
    create: (payload: CreateApplicationPayload) =>
      request<ApplicationDetail>('/applications/', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    update: (id: number, payload: CreateApplicationPayload) =>
      request<ApplicationDetail>(`/applications/${id}/`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }),
    review: (id: number, action: ApplicationReviewAction, comment: string) =>
      request<ApplicationDetail>(`/applications/${id}/review/`, {
        method: 'POST',
        body: JSON.stringify({ action, comment }),
      }),
    submit: (id: number) =>
      request<ApplicationDetail>(`/applications/${id}/submit/`, {
        method: 'POST',
        body: JSON.stringify({}),
      }),
    approve: (id: number, comment: string) =>
      request<DocumentInfo>(`/applications/${id}/approve/`, {
        method: 'POST',
        body: JSON.stringify({ comment }),
      }),
  },
  materials: {
    get: (applicationId: number) =>
      request<MaterialBatch>(`/applications/${applicationId}/materials/`),
    initUpload: (
      applicationId: number,
      payload: { filename: string; content_type: string; size_bytes: number },
    ) =>
      request<MaterialUploadInit>(`/applications/${applicationId}/materials/uploads/`, {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    presignParts: (uploadId: number, partNumbers: number[]) =>
      request<{ parts: PresignedPart[] }>(`/materials/uploads/${uploadId}/parts/`, {
        method: 'POST',
        body: JSON.stringify({ part_numbers: partNumbers }),
      }),
    completeUpload: (
      uploadId: number,
      parts: Array<{ part_number: number; etag: string }>,
    ) =>
      request<MaterialBatch>(`/materials/uploads/${uploadId}/complete/`, {
        method: 'POST',
        body: JSON.stringify({ parts }),
      }),
    abortUpload: (uploadId: number) =>
      request<void>(`/materials/uploads/${uploadId}/`, { method: 'DELETE' }),
    submit: (applicationId: number) =>
      request<MaterialBatch>(`/applications/${applicationId}/materials/submit/`, {
        method: 'POST',
        body: JSON.stringify({}),
      }),
    review: (
      applicationId: number,
      decision: 'accepted' | 'refused',
      comment: string,
    ) =>
      request<ApplicationDetail>(
        `/applications/${applicationId}/materials/review/`,
        {
          method: 'POST',
          body: JSON.stringify({ decision, comment }),
        },
      ),
    addAnnotation: (fileId: number, comment: string) =>
      request<MaterialAnnotation>(`/materials/files/${fileId}/annotations/`, {
        method: 'POST',
        body: JSON.stringify({ comment }),
      }),
    resolveAnnotation: (annotationId: number, resolved: boolean) =>
      request<MaterialAnnotation>(`/materials/annotations/${annotationId}/`, {
        method: 'PATCH',
        body: JSON.stringify({ resolved }),
      }),
    removeAnnotation: (annotationId: number) =>
      request<void>(`/materials/annotations/${annotationId}/`, {
        method: 'DELETE',
      }),
  },
  operators: {
    list: () => request<Operator[]>('/operators/'),
    create: (payload: {
      full_name: string
      phone: string
      link_to_me: boolean
    }) =>
      request<Operator>('/operators/', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    update: (
      id: number,
      payload: { full_name: string; phone: string; link_to_me: boolean },
    ) =>
      request<Operator>(`/operators/${id}/`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }),
    remove: (id: number) =>
      request<void>(`/operators/${id}/`, { method: 'DELETE' }),
  },
  aircraft: {
    list: () => request<Aircraft[]>('/aircraft/'),
    create: (payload: {
      aircraft_type: string
      registration_number: string
      serial_number: string
    }) =>
      request<Aircraft>('/aircraft/', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    update: (
      id: number,
      payload: {
        aircraft_type: string
        registration_number: string
        serial_number: string
      },
    ) =>
      request<Aircraft>(`/aircraft/${id}/`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }),
    remove: (id: number) =>
      request<void>(`/aircraft/${id}/`, { method: 'DELETE' }),
  },
  adminUsers: {
    list: (
      ordering: '-date' | 'date' | 'name' | '-name' | 'status' | '-status' =
        '-date',
      search = '',
    ) =>
      request<UserJournalItem[]>(
        `/admin/users/?ordering=${encodeURIComponent(ordering)}${
          search ? `&q=${encodeURIComponent(search)}` : ''
        }`,
      ),
    create: (payload: {
      username: string
      password: string
      full_name: string
      email: string
      phone: string
      role: string
      organization: number | null
      is_active: boolean
      must_change_password: boolean
    }) =>
      request<UserJournalItem>('/admin/users/', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    update: (
      id: number,
      payload: {
        full_name: string
        email: string
        phone: string
        role: string
        organization: number | null
        is_active: boolean
        must_change_password: boolean
      },
    ) =>
      request<UserJournalItem>(`/admin/users/${id}/`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }),
    resetPassword: (
      id: number,
      newPassword: string,
      mustChangePassword: boolean,
    ) =>
      request<UserJournalItem>(`/admin/users/${id}/reset-password/`, {
        method: 'POST',
        body: JSON.stringify({
          new_password: newPassword,
          must_change_password: mustChangePassword,
        }),
      }),
  },
  adminAudit: {
    list: (filters: {
      action?: string
      entity_type?: string
      entity_id?: string
      date_from?: string
      date_to?: string
    }) => {
      const params = new URLSearchParams()
      Object.entries(filters).forEach(([key, value]) => {
        if (value) params.set(key, value)
      })
      const query = params.toString()
      return request<AuditEventItem[]>(
        `/admin/audit/${query ? `?${query}` : ''}`,
      )
    },
  },
  adminOrganizations: {
    list: () => request<AdminOrganization[]>('/admin/organizations/'),
    create: (payload: { name: string; unp: string; address: string }) =>
      request<AdminOrganization>('/admin/organizations/', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    update: (
      id: number,
      payload: { name: string; unp: string; address: string },
    ) =>
      request<AdminOrganization>(`/admin/organizations/${id}/`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }),
    remove: (id: number) =>
      request<void>(`/admin/organizations/${id}/`, { method: 'DELETE' }),
  },
  notifications: {
    list: () => request<NotificationsResponse>('/notifications/'),
    read: (id: number) =>
      request<NotificationItem>(`/notifications/${id}/read/`, {
        method: 'POST',
        body: JSON.stringify({}),
      }),
    readAll: () =>
      request<{ detail: string; updated: number }>('/notifications/read-all/', {
        method: 'POST',
        body: JSON.stringify({}),
      }),
  },
  reports: {
    summary: (filters: ReportFilters = {}) =>
      request<ReportSummary>(`/reports/summary/${reportQuery(filters)}`),
    exportUrl: (filters: ReportFilters = {}) =>
      `/api/reports/applications.csv${reportQuery(filters)}`,
  },
  verify: (token: string) => request<PublicDocument>(`/verify/${token}/`),
}

function reportQuery(filters: ReportFilters): string {
  const params = new URLSearchParams()
  if (filters.date_from) params.set('date_from', filters.date_from)
  if (filters.date_to) params.set('date_to', filters.date_to)
  if (filters.overdue) params.set('overdue', '1')
  const query = params.toString()
  return query ? `?${query}` : ''
}
