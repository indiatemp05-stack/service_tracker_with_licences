import { useEffect, useMemo, useState } from 'react'
import { Plus, Download } from 'lucide-react'
import { AppLayout } from '@/components/layout/AppLayout'
import { LicenseTable } from '@/components/licenses/LicenseTable'
import { FilterBar, FilterValue } from '@/components/domains/FilterBar'
import { BulkActionsBar } from '@/components/domains/BulkActionsBar'
import { LicenseFormModal } from '@/components/licenses/LicenseFormModal'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { LoadingSpinner, EmptyState, ErrorState } from '@/components/ui/States'
import { api } from '@/lib/api'
import { License, LicenseFormData } from '@/types'

export function LicensesPage() {
  const [licenses, setLicenses]       = useState<License[]>([])
  const [loading, setLoading]         = useState(true)
  const [error, setError]             = useState<string | null>(null)
  const [search, setSearch]           = useState('')
  const [filter, setFilter]           = useState<FilterValue>('all')
  const [selectedIds, setSelectedIds] = useState<number[]>([])

  const [formOpen, setFormOpen]             = useState(false)
  const [editTarget, setEditTarget]         = useState<License | null>(null)
  const [formError, setFormError]           = useState<string | null>(null)
  const [submitting, setSubmitting]         = useState(false)
  const [deleteTarget, setDeleteTarget]     = useState<License | null>(null)
  const [bulkDeleteOpen, setBulkDeleteOpen] = useState(false)

  const fetch = async () => {
    setLoading(true)
    try {
      const res = await api.get('/licenses')
      setLicenses(res.data)
      setError(null)
    } catch (e: any) {
      setError(e.response?.data?.detail || 'Failed to load licenses')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { fetch() }, [])

  const filtered = useMemo(() => {
    let result = licenses
    if (search) {
      const s = search.toLowerCase()
      result = result.filter(lic =>
        (lic.product_title   || '').toLowerCase().includes(s) ||
        (lic.vendor_name     || '').toLowerCase().includes(s) ||
        (lic.primary_contact || '').toLowerCase().includes(s) ||
        (lic.vendor_email    || '').toLowerCase().includes(s) ||
        (lic.vendor_phone    || '').toLowerCase().includes(s)
      )
    }
    if (filter !== 'all') {
      result = result.filter(lic => lic.expiry_status === filter)
    }
    return result
  }, [licenses, search, filter])

  const counts = useMemo(() => ({
    all:           licenses.length,
    healthy:       licenses.filter(l => l.expiry_status === 'healthy').length,
    expiring_soon: licenses.filter(l => l.expiry_status === 'expiring_soon').length,
    expired:       licenses.filter(l => l.expiry_status === 'expired').length,
  }), [licenses])

  const handleFormSubmit = async (data: LicenseFormData, ndaFile: File | null, removeNda: boolean) => {
    setSubmitting(true); setFormError(null)
    try {
      const payload: any = {
        ...data,
        total_licenses:    Number(data.total_licenses),
        expired_licenses:  Number(data.expired_licenses),
        assigned_licenses: Number(data.assigned_licenses),
      }
      for (const k of Object.keys(payload)) {
        if (payload[k] === '') payload[k] = null
      }

      let license: License
      if (editTarget) {
        const res = await api.put(`/licenses/${editTarget.id}`, payload)
        license = res.data
      } else {
        const res = await api.post('/licenses', payload)
        license = res.data
      }

      if (ndaFile) {
        const formData = new FormData()
        formData.append('file', ndaFile)
        await api.post(`/licenses/${license.id}/nda-document`, formData)
      } else if (removeNda) {
        await api.delete(`/licenses/${license.id}/nda-document`)
      }

      setFormOpen(false)
      fetch()
    } catch (e: any) {
      const detail = e.response?.data?.detail
      setFormError(
        typeof detail === 'string' ? detail
        : Array.isArray(detail) ? detail.map((d: any) => d.msg || String(d)).join(' ')
        : `Failed to save license (HTTP ${e.response?.status || 'unknown'}). Please check the fields and try again.`
      )
    } finally {
      setSubmitting(false)
    }
  }

  const handleViewNda = async (license: License) => {
    try {
      const res = await api.get(`/licenses/${license.id}/nda-document`, { responseType: 'blob' })
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      window.open(url, '_blank')
    } catch (e: any) {
      window.alert(e.response?.data?.detail || 'Failed to open NDA agreement')
    }
  }

  const handleDownloadNda = async (license: License) => {
    try {
      const res = await api.get(`/licenses/${license.id}/nda-document`, {
        params: { download: true },
        responseType: 'blob',
      })
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url
      a.setAttribute('download', license.nda_document_filename || 'nda-agreement.pdf')
      document.body.appendChild(a); a.click(); a.remove()
    } catch (e: any) {
      window.alert(e.response?.data?.detail || 'Failed to download NDA agreement')
    }
  }

  const handleDelete = async () => {
    if (!deleteTarget) return
    await api.delete(`/licenses/${deleteTarget.id}`)
    fetch()
  }

  const handleBulkDelete = async () => {
    await api.post('/licenses/bulk-delete', { ids: selectedIds })
    setSelectedIds([])
    fetch()
  }

  const handleExport = async () => {
    const res = await api.get('/licenses/export', { responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([res.data]))
    const a = document.createElement('a')
    a.href = url
    a.setAttribute('download', 'licenses_export.csv')
    document.body.appendChild(a); a.click(); a.remove()
  }

  return (
    <AppLayout onSearch={setSearch}>
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink-900">Licenses</h1>
          <p className="text-sm text-ink-500 mt-0.5">Manage software licenses, seats, and renewal dates</p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={handleExport} className="btn-secondary"><Download size={15} />Export CSV</button>
          <button onClick={() => { setEditTarget(null); setFormError(null); setFormOpen(true) }} className="btn-primary">
            <Plus size={15} />Add License
          </button>
        </div>
      </div>

      <div className="mb-4 space-y-3">
        <FilterBar active={filter} onChange={setFilter} counts={counts} />
        <BulkActionsBar selectedCount={selectedIds.length}
          onClear={() => setSelectedIds([])} onBulkDelete={() => setBulkDeleteOpen(true)} />
      </div>

      {loading && <LoadingSpinner label="Loading licenses…" />}
      {error   && <ErrorState message={error} />}

      {!loading && !error && filtered.length === 0 && (
        <EmptyState
          title="No licenses found"
          description={search || filter !== 'all' ? 'Try adjusting your search or filters' : 'Get started by adding your first license'}
          action={!search && filter === 'all' ? (
            <button onClick={() => { setEditTarget(null); setFormOpen(true) }} className="btn-primary">
              <Plus size={15} />Add License
            </button>
          ) : undefined}
        />
      )}

      {!loading && !error && filtered.length > 0 && (
        <LicenseTable licenses={filtered} selectedIds={selectedIds}
          onSelectionChange={setSelectedIds}
          onEdit={l => { setEditTarget(l); setFormError(null); setFormOpen(true) }}
          onDelete={setDeleteTarget}
          onViewNda={handleViewNda}
          onDownloadNda={handleDownloadNda} />
      )}

      <LicenseFormModal isOpen={formOpen} onClose={() => setFormOpen(false)}
        onSubmit={handleFormSubmit} initialData={editTarget}
        isSubmitting={submitting} serverError={formError}
        onViewNda={handleViewNda} onDownloadNda={handleDownloadNda} />

      <ConfirmDialog isOpen={!!deleteTarget} onClose={() => setDeleteTarget(null)}
        onConfirm={handleDelete} title="Delete License"
        message={`Delete "${deleteTarget?.product_title} (${deleteTarget?.vendor_name})"? This cannot be undone.`}
        confirmLabel="Delete" />

      <ConfirmDialog isOpen={bulkDeleteOpen} onClose={() => setBulkDeleteOpen(false)}
        onConfirm={handleBulkDelete} title="Delete Selected Licenses"
        message={`Delete ${selectedIds.length} license(s)? This cannot be undone.`}
        confirmLabel="Delete All" />
    </AppLayout>
  )
}
