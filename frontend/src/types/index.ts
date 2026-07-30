export type ExpiryStatus = 'healthy' | 'expiring_soon' | 'expired' | 'over_assigned'

export interface Service {
  id:               number
  // required
  service_name:     string
  entity_name:      string
  expiry_date:      string
  // optional
  location:         string | null
  start_date:       string | null
  status:           string | null
  service_provider: string | null
  account_details:  string | null
  contact_details:  string | null
  nda_status:       string | null
  nda_expire_date:  string | null
  cost:             string | null
  // NDA agreement PDF (optional) — original filename, or null if none uploaded
  nda_document_filename: string | null
  // metadata
  created_at:       string
  updated_at:       string
  // computed
  expiry_status:    ExpiryStatus
  days_remaining:   number
}

export interface ServiceFormData {
  service_name:     string
  entity_name:      string
  expiry_date:      string
  location?:        string
  start_date?:      string
  status?:          string
  service_provider?: string
  account_details?: string
  contact_details?: string
  nda_status?:      string
  nda_expire_date?: string
  cost?:            string
}

export interface DashboardStats {
  total:            number
  healthy:          number
  expiring_soon:    number
  expired:          number
  expiring_next_60: Service[]
  recently_expired: Service[]
}

export interface CSVPreviewRow {
  row:              number
  service_name:     string
  entity_name:      string
  expiry_date:      string
  location?:        string | null
  start_date?:      string | null
  status?:          string | null
  service_provider?: string | null
  account_details?: string | null
  contact_details?: string | null
  nda_status?:      string | null
  nda_expire_date?: string | null
  cost?:            string | null
  is_duplicate:     boolean
  is_valid:         boolean
  error?:           string | null
}

export interface CSVImportResult {
  imported: number
  updated:  number
  skipped:  number
  invalid:  number
  errors:   string[]
}

export interface Settings {
  smtp_host:         string | null
  smtp_port:         number | null
  smtp_username:     string | null
  smtp_from:         string | null
  recipients:        string | null
  scheduler_enabled: boolean
}

export interface ActivityLogEntry {
  id:          number
  action:      string
  description: string | null
  created_at:  string
}

export interface EmailLogEntry {
  id:            number
  service_id:    number
  email_type:    string
  days_before:   number
  recipient:     string
  status:        string
  error_message: string | null
  sent_at:       string
  service_name:  string | null
  entity_name:   string | null
}

// ─── Licenses ────────────────────────────────────────────────────────────────

export type PaymentTerm = 'Monthly' | 'Quarterly' | 'Half Yearly' | 'Yearly'
export const PAYMENT_TERMS: PaymentTerm[] = ['Monthly', 'Quarterly', 'Half Yearly', 'Yearly']

export interface License {
  id:                 number
  // required
  product_title:      string
  total_licenses:     number
  purchase_date:      string
  renewal_date:       string
  // optional
  expired_licenses:   number
  assigned_licenses:  number
  unit_cost:          string | null
  vendor_name:        string | null
  payment_term:       PaymentTerm | null
  primary_contact:    string | null
  vendor_email:       string | null
  vendor_phone:       string | null
  // NDA agreement PDF (optional) — original filename, or null if none uploaded
  nda_document_filename: string | null
  // metadata
  created_at:         string
  updated_at:          string
  // computed
  available_licenses: number   // can be negative when over-assigned
  monthly_unit_cost:  string | null
  expiry_status:      ExpiryStatus   // includes 'over_assigned'
  days_remaining:     number
}

export interface LicenseFormData {
  product_title:      string
  total_licenses:     number | string
  purchase_date:      string
  renewal_date:       string
  expired_licenses?:  number | string
  assigned_licenses?: number | string
  payment_term?:      string
  unit_cost?:         string
  vendor_name?:       string
  primary_contact?:   string
  vendor_email?:      string
  vendor_phone?:      string
}

export interface LicenseDashboardStats {
  total_products:         number
  total_licenses:         number
  total_assigned:         number
  total_available:        number
  overall_utilization:    number
  expired_licenses:       number
  estimated_monthly_cost: string
  expiring_soon:          number
  expired:                number
  over_assigned:          number
  total_over_used_licenses: number
  expiring_next_60:       License[]
  recently_expired:       License[]
}

export interface CombinedDashboardStats {
  services: DashboardStats
  licenses: LicenseDashboardStats
}

export interface LicenseCSVPreviewRow {
  row:                number
  product_title:      string
  total_licenses?:    string | null
  expired_licenses?:  string | null
  assigned_licenses?: string | null
  purchase_date?:     string | null
  payment_term?:      string | null
  renewal_date?:      string | null
  unit_cost?:         string | null
  vendor_name?:       string | null
  primary_contact?:   string | null
  vendor_email?:      string | null
  vendor_phone?:      string | null
  is_duplicate:       boolean
  is_valid:           boolean
  error?:             string | null
}
