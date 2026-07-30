import { useEffect, useRef, useState } from 'react'
import { useForm } from 'react-hook-form'
import { FileText, Upload, X, Eye, Download, AlertTriangle } from 'lucide-react'
import { Modal } from '@/components/ui/Modal'
import { License, LicenseFormData, PAYMENT_TERMS } from '@/types'

interface LicenseFormModalProps {
  isOpen:         boolean
  onClose:        () => void
  onSubmit:       (data: LicenseFormData, ndaFile: File | null, removeNda: boolean) => Promise<void>
  initialData?:   License | null
  isSubmitting?:  boolean
  serverError?:   string | null
  onViewNda?:     (license: License) => void
  onDownloadNda?: (license: License) => void
}

// Only these four are mandatory now — everything else, including vendor
// details, cost, and the NDA agreement, is optional.
export function LicenseFormModal({
  isOpen, onClose, onSubmit, initialData, isSubmitting, serverError,
  onViewNda, onDownloadNda,
}: LicenseFormModalProps) {
  const { register, handleSubmit, reset, watch, formState: { errors } } = useForm<LicenseFormData>()
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [ndaFile, setNdaFile]     = useState<File | null>(null)
  const [removeNda, setRemoveNda] = useState(false)
  const [ndaError, setNdaError]   = useState<string | null>(null)

  useEffect(() => {
    if (!isOpen) return
    setNdaFile(null)
    setRemoveNda(false)
    setNdaError(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
    reset(initialData ? {
      product_title:     initialData.product_title,
      total_licenses:    initialData.total_licenses,
      expired_licenses:  initialData.expired_licenses ?? '',
      assigned_licenses: initialData.assigned_licenses ?? '',
      purchase_date:     initialData.purchase_date,
      payment_term:      initialData.payment_term ?? '',
      renewal_date:      initialData.renewal_date,
      unit_cost:         initialData.unit_cost ?? '',
      vendor_name:       initialData.vendor_name ?? '',
      primary_contact:   initialData.primary_contact ?? '',
      vendor_email:      initialData.vendor_email ?? '',
      vendor_phone:      initialData.vendor_phone ?? '',
    } : {
      product_title: '', total_licenses: '', expired_licenses: '', assigned_licenses: '',
      purchase_date: '', payment_term: '', renewal_date: '', unit_cost: '', vendor_name: '',
      primary_contact: '', vendor_email: '', vendor_phone: '',
    })
  }, [isOpen, initialData, reset])

  const total    = Number(watch('total_licenses') || 0)
  const assigned = Number(watch('assigned_licenses') || 0)
  const expired  = Number(watch('expired_licenses') || 0)
  const available = total - assigned - expired
  // Over-assignment is allowed by design — this is informational only, never
  // blocks submission.
  const isOverAssigned = (watch('total_licenses') !== '' && watch('total_licenses') !== undefined) && available < 0

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] || null
    if (f && !f.name.toLowerCase().endsWith('.pdf')) {
      setNdaError('Only PDF files are allowed')
      setNdaFile(null)
      if (fileInputRef.current) fileInputRef.current.value = ''
      return
    }
    setNdaError(null)
    setNdaFile(f)
    setRemoveNda(false)
  }

  const handleRemoveExisting = () => {
    setRemoveNda(true)
    setNdaFile(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  const submit = (data: LicenseFormData) => {
    onSubmit(data, ndaFile, removeNda)
  }

  const hasExistingFile = !!initialData?.nda_document_filename && !removeNda

  const label = (text: string, required = false) => (
    <label className="block text-sm font-medium text-ink-700 mb-1.5">
      {text}{required && <span className="text-status-danger ml-0.5">*</span>}
    </label>
  )

  return (
    <Modal isOpen={isOpen} onClose={onClose}
      title={initialData ? 'Edit License' : 'Add License'} size="lg">
      <form onSubmit={handleSubmit(submit)} className="space-y-5">

        {serverError && (
          <div className="rounded-lg bg-status-dangerBg border border-status-dangerBorder px-3 py-2 text-sm text-status-danger whitespace-pre-line">
            {serverError}
          </div>
        )}

        {/* ── Required ── */}
        <div className="rounded-lg border border-ink-200 p-4 space-y-4">
          <p className="text-xs font-semibold text-ink-500 uppercase tracking-wide">Required</p>

          <div>
            {label('Product Title', true)}
            <input {...register('product_title', { required: 'Product Title is required.' })}
              placeholder="Figma Enterprise, JetBrains All Products…" className="input-field" />
            {errors.product_title && <p className="text-xs text-status-danger mt-1">{errors.product_title.message}</p>}
          </div>

          <div>
            {label('Total Licenses', true)}
            <input type="number" min={0} step={1}
              {...register('total_licenses', { required: 'Total Licenses is required.', min: { value: 0, message: 'Total Licenses cannot be negative.' } })}
              className="input-field" />
            {errors.total_licenses && <p className="text-xs text-status-danger mt-1">{errors.total_licenses.message}</p>}
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              {label('Purchase Date', true)}
              <input type="date" {...register('purchase_date', { required: 'Purchase Date is required.' })} className="input-field" />
              {errors.purchase_date && <p className="text-xs text-status-danger mt-1">{errors.purchase_date.message}</p>}
            </div>
            <div>
              {label('Renewal Date', true)}
              <input type="date" {...register('renewal_date', { required: 'Renewal Date is required.' })} className="input-field" />
              {errors.renewal_date && <p className="text-xs text-status-danger mt-1">{errors.renewal_date.message}</p>}
            </div>
          </div>
        </div>

        {/* ── Optional ── */}
        <div className="rounded-lg border border-ink-200 p-4 space-y-4">
          <p className="text-xs font-semibold text-ink-500 uppercase tracking-wide">Optional</p>

          <div className="grid grid-cols-2 gap-4">
            <div>
              {label('Expired Licenses')}
              <input type="number" min={0} step={1}
                {...register('expired_licenses', { min: { value: 0, message: 'Expired Licenses cannot be negative.' } })}
                className="input-field" />
              {errors.expired_licenses && <p className="text-xs text-status-danger mt-1">{errors.expired_licenses.message}</p>}
            </div>
            <div>
              {label('Assigned Licenses')}
              <input type="number" min={0} step={1}
                {...register('assigned_licenses', { min: { value: 0, message: 'Assigned Licenses cannot be negative.' } })}
                className="input-field" />
              {errors.assigned_licenses && <p className="text-xs text-status-danger mt-1">{errors.assigned_licenses.message}</p>}
            </div>
          </div>

          {/* Over-assignment is allowed — shown as an informational note, never blocks saving */}
          {total > 0 && (
            <p className={`text-xs -mt-2 flex items-center gap-1.5 ${isOverAssigned ? 'text-status-danger font-medium' : 'text-ink-400'}`}>
              {isOverAssigned && <AlertTriangle size={13} />}
              Available Licenses will be {available < 0 ? '' : 'calculated as '}{available}
              {isOverAssigned && ' — this license will be marked "Over Assigned" (this is allowed and will still save).'}
            </p>
          )}

          <div className="w-1/2 pr-2">
            {label('Payment Term')}
            <select {...register('payment_term')} className="input-field">
              <option value="">Select…</option>
              {PAYMENT_TERMS.map(t => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>

          <div>
            {label('Unit Cost')}
            <input {...register('unit_cost')} placeholder="1200.00" className="input-field" />
            <p className="text-xs text-ink-400 mt-1">Cost for the selected Payment Term (e.g. yearly cost if Payment Term is Yearly)</p>
            {errors.unit_cost && <p className="text-xs text-status-danger mt-1">{errors.unit_cost.message}</p>}
          </div>

          {/* ── Vendor Details ── */}
          <div className="rounded-lg border border-ink-100 bg-ink-50/50 p-3 space-y-3">
            <p className="text-xs font-semibold text-ink-500">Vendor Details</p>
            <div>
              {label('Vendor Name')}
              <input {...register('vendor_name')} placeholder="Figma Inc, Atlassian…" className="input-field" />
            </div>
            <div className="grid grid-cols-3 gap-4">
              <div>
                {label('Primary Contact')}
                <input {...register('primary_contact')} placeholder="Jane Smith" className="input-field" />
              </div>
              <div>
                {label('Vendor Email')}
                <input type="email" {...register('vendor_email')} placeholder="support@vendor.com" className="input-field" />
              </div>
              <div>
                {label('Vendor Phone')}
                <input {...register('vendor_phone')} placeholder="+1-555-0100" className="input-field" />
              </div>
            </div>
          </div>

          {/* ── NDA row (below Vendor Details) ── */}
          <div>
            {label('NDA Agreement (PDF)')}

            {hasExistingFile && !ndaFile && (
              <div className="flex items-center justify-between rounded-lg border border-ink-200 bg-ink-50 px-3 py-2 mb-2">
                <div className="flex items-center gap-2 min-w-0">
                  <FileText size={16} className="text-ink-400 shrink-0" />
                  <span className="text-sm text-ink-700 truncate">{initialData!.nda_document_filename}</span>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  {onViewNda && (
                    <button type="button" onClick={() => onViewNda(initialData!)}
                      className="rounded-md p-1.5 text-ink-400 hover:bg-ink-100 hover:text-ink-700 transition-colors" title="View">
                      <Eye size={14} />
                    </button>
                  )}
                  {onDownloadNda && (
                    <button type="button" onClick={() => onDownloadNda(initialData!)}
                      className="rounded-md p-1.5 text-ink-400 hover:bg-ink-100 hover:text-ink-700 transition-colors" title="Download">
                      <Download size={14} />
                    </button>
                  )}
                  <button type="button" onClick={handleRemoveExisting}
                    className="rounded-md p-1.5 text-ink-400 hover:bg-status-dangerBg hover:text-status-danger transition-colors" title="Remove">
                    <X size={14} />
                  </button>
                </div>
              </div>
            )}

            {removeNda && (
              <p className="text-xs text-status-danger mb-2">
                Current NDA agreement will be removed when you save.
              </p>
            )}

            <label className="flex items-center gap-2 rounded-lg border border-dashed border-ink-300 px-3 py-2.5 text-sm text-ink-500 hover:bg-ink-50 cursor-pointer transition-colors">
              <Upload size={15} />
              {ndaFile
                ? ndaFile.name
                : hasExistingFile
                  ? 'Choose a new PDF to replace it'
                  : 'Choose a PDF to upload (optional)'}
              <input ref={fileInputRef} type="file" accept="application/pdf,.pdf"
                onChange={handleFileChange} className="hidden" />
            </label>

            {ndaError && <p className="text-xs text-status-danger mt-1">{ndaError}</p>}
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
          <button type="submit" disabled={isSubmitting} className="btn-primary">
            {isSubmitting ? 'Saving…' : initialData ? 'Save Changes' : 'Add License'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
