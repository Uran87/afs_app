export type Role =
  | 'applicant'
  | 'officer'
  | 'chief'
  | 'geodesy'
  | 'admin'
  | 'reviewer'
  | 'auditor'

export interface User {
  id: number
  username: string
  full_name: string
  display_name: string
  email: string
  phone: string
  role: Role
  role_display: string
  organization: number | null
  organization_name: string | null
  is_operator: boolean
  must_change_password: boolean
}

export interface Operator {
  id: number
  organization: number
  organization_name: string
  full_name: string
  phone: string
  user: number | null
  linked_user_name: string | null
  created_at: string
}

export interface Aircraft {
  id: number
  organization: number
  organization_name: string
  aircraft_type: string
  registration_number: string
  serial_number: string
  created_at: string
}

export interface AdminOrganization {
  id: number
  name: string
  unp: string
  address: string
  users_count: number
  operators_count: number
  applications_count: number
  created_at: string
}

export type ApplicationOrdering =
  | '-date'
  | 'date'
  | 'name'
  | '-name'
  | 'status'
  | '-status'
export type ApplicationReviewAction = 'confirm' | 'return'

export interface UserJournalItem {
  id: number
  username: string
  full_name: string
  display_name: string
  email: string
  phone: string
  role: Role
  role_display: string
  organization: number | null
  organization_name: string | null
  is_active: boolean
  is_staff: boolean
  must_change_password: boolean
  date_joined: string
  last_login: string | null
}

export interface ReportSummary {
  total: number
  active: number
  completed: number
  overdue: number
  due_soon: number
  materials_total_bytes: number
  materials_file_count: number
  by_status: Array<{
    status: string
    status_display: string
    count: number
  }>
  by_organization: Array<{
    organization: string
    count: number
  }>
  by_month: Array<{
    month: string
    count: number
  }>
}

export interface ReportFilters {
  date_from?: string
  date_to?: string
  overdue?: boolean
}

export interface AuditEventItem {
  id: number
  created_at: string
  user: number | null
  user_name: string | null
  user_username: string | null
  action: string
  entity_type: string
  entity_id: string
  details: Record<string, unknown>
  ip_address: string | null
}

export interface ApplicationSummary {
  id: number
  registry_number: string | null
  status: string
  status_display: string
  applicant: number
  applicant_name: string
  organization_name: string
  operator_mode: 'self' | 'employee'
  operator_mode_display: string
  operator: number | null
  operator_name: string
  operator_phone: string
  purpose: string
  valid_from: string
  valid_to: string
  area_ha: string
  area_geojson: GeoJSONGeometry
  created_at: string
  submitted_at: string | null
  sla_deadline: string | null
  is_overdue: boolean
  sla_days_left: number | null
}

export interface NotificationItem {
  id: number
  event: string
  event_display: string
  title: string
  message: string
  application: number | null
  application_registry_number: string | null
  actor_name: string | null
  is_read: boolean
  created_at: string
}

export interface NotificationsResponse {
  items: NotificationItem[]
  unread_count: number
}

export interface HistoryItem {
  id: number
  status: string
  status_display: string
  comment: string
  changed_by: number | null
  changed_by_name: string | null
  created_at: string
}

export interface DocumentApproval {
  id: number
  user: number
  user_name: string
  role_code: string
  decision: string
  comment: string
  ip_address: string | null
  created_at: string
}

export interface DocumentInfo {
  id: number
  doc_type: string
  doc_type_display: string
  number: string
  status: string
  status_display: string
  application: number
  qr_token: string
  approved_by: number | null
  approved_by_name: string | null
  approved_at: string | null
  download_url: string | null
  approvals: DocumentApproval[]
  created_at: string
}

export interface ApplicationDetail extends ApplicationSummary {
  aircraft_type: string
  aircraft_reg_number: string
  area_geojson: GeoJSONGeometry
  contact_email: string
  contact_phone: string
  approved_at: string | null
  updated_at: string
  history: HistoryItem[]
  documents: DocumentInfo[]
}

export interface GeoJSONGeometry {
  type: 'Polygon' | 'MultiPolygon'
  coordinates: number[][][] | number[][][][]
}

export interface PublicDocument {
  doc_type_display: string
  number: string
  status_display: string
  approved_at: string | null
  created_at: string
}

export interface MaterialAnnotation {
  id: number
  file: number
  author: number | null
  author_name: string | null
  comment: string
  resolved: boolean
  resolved_by: number | null
  resolved_by_name: string | null
  resolved_at: string | null
  created_at: string
}

export interface MaterialFile {
  id: number
  original_name: string
  content_type: string
  size_bytes: number
  status: string
  status_display: string
  etag: string
  checksum_sha256: string
  metadata: Record<string, unknown>
  created_at: string
  download_url: string | null
  annotations: MaterialAnnotation[]
}

export interface MaterialBatch {
  id: number | null
  status: string
  status_display: string
  total_bytes: number
  file_count: number
  files: MaterialFile[]
  submitted_by?: number | null
  submitted_by_name?: string | null
  submitted_at?: string | null
  review_decision?: '' | 'accepted' | 'refused' | 'returned'
  review_decision_display?: string
  review_comment?: string
  reviewed_by?: number | null
  reviewed_by_name?: string | null
  reviewed_at?: string | null
  created_at?: string
  updated_at?: string
}

export interface MaterialUploadInit {
  id: number
  upload_id: string
  storage_key: string
  filename: string
  content_type: string
  size_bytes: number
  part_size: number
  part_count: number
  status: string
}

export interface PresignedPart {
  part_number: number
  url: string
}

export interface CreateApplicationPayload {
  purpose: string
  aircraft_type: string
  aircraft_reg_number: string
  valid_from: string
  valid_to: string
  area_geojson: GeoJSONGeometry
  area_ha: number
  operator_mode: 'self' | 'employee'
  operator: number | null
}
