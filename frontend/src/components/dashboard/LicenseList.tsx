import { License } from '@/types'
import { formatDate, daysLabel } from '@/lib/utils'
import { StatusBadge } from '@/components/ui/StatusBadge'

interface LicenseListProps {
  title:      string
  licenses:   License[]
  emptyLabel: string
}

export function LicenseList({ title, licenses, emptyLabel }: LicenseListProps) {
  return (
    <div className="card">
      <div className="border-b border-ink-100 px-5 py-4">
        <h3 className="text-sm font-semibold text-ink-900">{title}</h3>
      </div>
      <div className="divide-y divide-ink-100">
        {licenses.length === 0 ? (
          <p className="px-5 py-8 text-center text-sm text-ink-400">{emptyLabel}</p>
        ) : (
          licenses.map(l => (
            <div key={l.id} className="flex items-center justify-between px-5 py-3">
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-ink-900 truncate">{l.product_title}</p>
                <p className="text-xs text-ink-400 mt-0.5">
                  {l.vendor_name}
                  {' · '}
                  {l.assigned_licenses}/{l.total_licenses} assigned
                  {' · '}
                  {formatDate(l.renewal_date)}
                </p>
              </div>
              <div className="flex items-center gap-3 flex-shrink-0 ml-4">
                <span className="text-xs text-ink-500 font-mono">{daysLabel(l.days_remaining)}</span>
                <StatusBadge status={l.expiry_status} />
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
