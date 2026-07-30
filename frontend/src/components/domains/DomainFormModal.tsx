import { useEffect, useRef, useState } from 'react'
import { useForm } from 'react-hook-form'
import { FileText, Upload, X, Eye, Download } from 'lucide-react'
import { Modal } from '@/components/ui/Modal'
import { Service, ServiceFormData } from '@/types'

interface ServiceFormModalProps {
  isOpen:         boolean
  onClose:        () => void
  onSubmit:       (data: ServiceFormData, ndaFile: File | null, removeNda: boolean) => Promise<void>
  initialData?:   Service | null
  isSubmitting?:  boolean
  serverError?:   string | null
  onViewNda?:     (service: Service) => void
  onDownloadNda?: (service: Service) => void
}

export function DomainFormModal({
  isOpen, onClose, onSubmit, initialData, isSubmitting, serverError,
  onViewNda, onDownloadNda,
}: ServiceFormModalProps) {
  const { register, handleSubmit, reset, formState: { errors } } = useForm<ServiceFormData>()
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [ndaFile, setNdaFile]         = useState<File | null>(null)
  const [removeNda, setRemoveNda]     = useState(false)
  const [ndaError, setNdaError]       = useState<string | null>(null)

  useEffect(() => {
    if (!isOpen) return
    setNdaFile(null)
    setRemoveNda(false)
    setNdaError(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
    reset(initialData ? {
      service_name:     initialData.service_name,
      entity_name:      initialData.entity_name,
      expiry_date:      initialData.expiry_date,
      location:         initialData.location         ?? '',
      start_date:       initialData.start_date        ?? '',
      status:           initialData.status            ?? '',
      service_provider: initialData.service_provider  ?? '',
      account_details:  initialData.account_details   ?? '',
      contact_details:  initialData.contact_details   ?? '',
      nda_status:       initialData.nda_status         ?? '',
      nda_expire_date:  initialData.nda_expire_date    ?? '',
      cost:             initialData.cost               ?? '',
    } : {
      service_name: '', entity_name: '', expiry_date: '',
      location: '', start_date: '', status: '', service_provider: '',
      account_details: '', contact_details: '', nda_status: '',
      nda_expire_date: '', cost: '',
    })
  }, [isOpen, initialData, reset])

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

  const submit = (data: ServiceFormData) => onSubmit(data, ndaFile, removeNda)

  const hasExistingFile = !!initialData?.nda_document_filename && !removeNda

  const label = (text: string, required = false) => (
    <label className="block text-sm font-medium text-ink-700 mb-1.5">
      {text}{required && <span className="text-status-danger ml-0.5">*</span>}
    </label>
  )

  return (
    <Modal isOpen={isOpen} onClose={onClose}
      title={initialData ? 'Edit Service' : 'Add Service'} size="lg">
      <form onSubmit={handleSubmit(submit)} className="space-y-5">

        {serverError && (
          <div className="rounded-lg bg-status-dangerBg border border-status-dangerBorder px-3 py-2 text-sm text-status-danger">
            {serverError}
          </div>
        )}

        {/* ── Required ── */}
        <div className="rounded-lg border border-ink-200 p-4 space-y-4">
          <p className="text-xs font-semibold text-ink-500 uppercase tracking-wide">Required</p>
          <div className="grid grid-cols-2 gap-4">
            <div>
              {label('Service Name', true)}
              <input {...register('service_name', { required: 'Required' })}
                placeholder="Domain, SSL, NDA, Licence…" className="input-field" />
              {errors.service_name && <p className="text-xs text-status-danger mt-1">{errors.service_name.message}</p>}
            </div>
            <div>
              {label('Entity Name', true)}
              <input {...register('entity_name', { required: 'Required' })}
                placeholder="example.com, Vendor X…" className="input-field" />
              {errors.entity_name && <p className="text-xs text-status-danger mt-1">{errors.entity_name.message}</p>}
            </div>
          </div>
          <div className="w-1/2 pr-2">
            {label('Expiration Date', true)}
            <input type="date" {...register('expiry_date', { required: 'Required' })} className="input-field" />
            {errors.expiry_date && <p className="text-xs text-status-danger mt-1">{errors.expiry_date.message}</p>}
          </div>
        </div>

        {/* ── Optional ── */}
        <div className="rounded-lg border border-ink-200 p-4 space-y-4">
          <p className="text-xs font-semibold text-ink-500 uppercase tracking-wide">Optional</p>

          <div className="grid grid-cols-3 gap-4">
            <div>
              {label('Start Date')}
              <input type="date" {...register('start_date')} className="input-field" />
            </div>
            <div>
              {label('Location')}
              <input {...register('location')} placeholder="US-East, Mumbai…" className="input-field" />
            </div>
            <div>
              {label('Service Provider')}
              <input {...register('service_provider')} placeholder="Cloudflare, GoDaddy…" className="input-field" />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              {label('Status')}
              <input {...register('status')} placeholder="Active, Pending…" className="input-field" />
            </div>
            <div>
              {label('Cost')}
              <input {...register('cost')} placeholder="1200.00" className="input-field" />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div>
              {label('NDA Status')}
              <input {...register('nda_status')} placeholder="Signed, N/A…" className="input-field" />
            </div>
            <div>
              {label('NDA Expire Date')}
              <input type="date" {...register('nda_expire_date')} className="input-field" />
            </div>
          </div>

          <div>
            {label('Account Details')}
            <textarea {...register('account_details')} rows={2}
              placeholder="Account ID, login portal…" className="input-field resize-none" />
          </div>
          <div>
            {label('Contact Details')}
            <textarea {...register('contact_details')} rows={2}
              placeholder="Account manager name, phone…" className="input-field resize-none" />
          </div>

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
            {isSubmitting ? 'Saving…' : initialData ? 'Save Changes' : 'Add Service'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
