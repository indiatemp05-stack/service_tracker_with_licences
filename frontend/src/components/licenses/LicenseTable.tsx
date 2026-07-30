import { useMemo, useState } from 'react'
import {
  useReactTable, getCoreRowModel, getSortedRowModel,
  getPaginationRowModel, flexRender, createColumnHelper, SortingState,
} from '@tanstack/react-table'
import { ChevronUp, ChevronDown, Pencil, Trash2, ChevronLeft, ChevronRight, FileText, Eye, Download } from 'lucide-react'
import { License } from '@/types'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { formatDate, daysLabel, formatCurrency } from '@/lib/utils'

const ch = createColumnHelper<License>()

interface Props {
  licenses:          License[]
  selectedIds:       number[]
  onSelectionChange: (ids: number[]) => void
  onEdit:            (l: License) => void
  onDelete:          (l: License) => void
  onViewNda?:        (l: License) => void
  onDownloadNda?:    (l: License) => void
}

// Over-assigned rows get a noticeably darker red background — text within
// them switches to a light shade so it stays readable against it.
function cellText(row: License, dimClass: string, size = 'text-sm'): string {
  return row.available_licenses < 0 ? `text-red-50 ${size}` : `${dimClass} ${size}`
}

export function LicenseTable({
  licenses, selectedIds, onSelectionChange, onEdit, onDelete, onViewNda, onDownloadNda,
}: Props) {
  const [sorting, setSorting] = useState<SortingState>([])

  const toggleOne = (id: number) =>
    onSelectionChange(selectedIds.includes(id) ? selectedIds.filter(x => x !== id) : [...selectedIds, id])
  const toggleAll = () =>
    onSelectionChange(selectedIds.length === licenses.length ? [] : licenses.map(l => l.id))

  const columns = useMemo(() => [
    ch.display({
      id: 'select',
      header: () => (
        <input type="checkbox"
          checked={licenses.length > 0 && selectedIds.length === licenses.length}
          onChange={toggleAll}
          className="h-4 w-4 rounded border-ink-300" />
      ),
      cell: ({ row }) => (
        <input type="checkbox"
          checked={selectedIds.includes(row.original.id)}
          onChange={() => toggleOne(row.original.id)}
          className="h-4 w-4 rounded border-ink-300" />
      ),
    }),
    ch.accessor('product_title', {
      header: 'Product Title',
      cell: ({ row, getValue }) => (
        <span className={row.original.available_licenses < 0 ? 'font-medium text-red-50' : 'font-medium text-ink-900'}>
          {getValue()}
        </span>
      ),
    }),
    ch.accessor('total_licenses', {
      header: 'Total Licenses',
      cell: ({ row, getValue }) => <span className={`font-mono ${cellText(row.original, 'text-ink-700')}`}>{getValue()}</span>,
    }),
    ch.accessor('expired_licenses', {
      header: 'Expired Licenses',
      cell: ({ row, getValue }) => <span className={`font-mono ${cellText(row.original, 'text-ink-500')}`}>{getValue()}</span>,
    }),
    ch.accessor('assigned_licenses', {
      header: 'Assigned Licenses',
      cell: ({ row, getValue }) => <span className={`font-mono ${cellText(row.original, 'text-ink-500')}`}>{getValue()}</span>,
    }),
    ch.accessor('available_licenses', {
      header: 'Available Licenses',
      cell: ({ row, getValue }) => {
        const v = getValue()
        return (
          <span className={`text-sm font-mono font-semibold ${v < 0 ? 'text-red-50' : 'text-ink-700'}`}>
            {v}
          </span>
        )
      },
    }),
    ch.accessor('purchase_date', {
      header: 'Purchase Date',
      cell: ({ row, getValue }) => <span className={cellText(row.original, 'text-ink-500')}>{formatDate(getValue())}</span>,
    }),
    ch.accessor('payment_term', {
      header: 'Payment Term',
      cell: ({ row, getValue }) => <span className={cellText(row.original, 'text-ink-500')}>{getValue() || '—'}</span>,
    }),
    ch.accessor('renewal_date', {
      header: 'Renewal Date',
      cell: ({ row, getValue }) => (
        <span className={`font-medium ${cellText(row.original, 'text-ink-700')}`}>{formatDate(getValue())}</span>
      ),
    }),
    ch.accessor('days_remaining', {
      header: 'Days Left',
      cell: ({ row, getValue }) => <span className={`font-mono ${cellText(row.original, 'text-ink-600')}`}>{daysLabel(getValue())}</span>,
    }),
    ch.accessor('unit_cost', {
      header: 'Unit Cost',
      cell: ({ row, getValue }) => (
        <span className={`font-mono ${cellText(row.original, 'text-ink-500')}`}>{formatCurrency(getValue())}</span>
      ),
    }),
    ch.accessor('vendor_name', {
      header: 'Vendor Name',
      cell: ({ row, getValue }) => (
        <span className={row.original.available_licenses < 0 ? 'text-red-50' : 'text-ink-700'}>{getValue() || '—'}</span>
      ),
    }),
    ch.accessor('primary_contact', {
      header: 'Primary Contact',
      cell: ({ row, getValue }) => <span className={cellText(row.original, 'text-ink-500')}>{getValue() || '—'}</span>,
    }),
    ch.accessor('vendor_email', {
      header: 'Vendor Email',
      cell: ({ row, getValue }) => <span className={cellText(row.original, 'text-ink-500')}>{getValue() || '—'}</span>,
    }),
    ch.accessor('vendor_phone', {
      header: 'Vendor Phone',
      cell: ({ row, getValue }) => <span className={cellText(row.original, 'text-ink-500')}>{getValue() || '—'}</span>,
    }),
    ch.display({
      id: 'nda_document',
      header: 'NDA',
      cell: ({ row }) => {
        const filename = row.original.nda_document_filename
        const overAssigned = row.original.available_licenses < 0
        if (!filename) return <span className={cellText(row.original, 'text-ink-400')}>—</span>
        return (
          <div className="flex items-center gap-1">
            <FileText size={14} className={`shrink-0 ${overAssigned ? 'text-red-50' : 'text-ink-400'}`} />
            <span className={`truncate max-w-[120px] ${cellText(row.original, 'text-ink-600')}`} title={filename}>{filename}</span>
            {onViewNda && (
              <button onClick={() => onViewNda(row.original)}
                className={`rounded-md p-1 transition-colors ${overAssigned ? 'text-red-50 hover:bg-red-900' : 'text-ink-400 hover:bg-ink-100 hover:text-ink-700'}`} title="View">
                <Eye size={13} />
              </button>
            )}
            {onDownloadNda && (
              <button onClick={() => onDownloadNda(row.original)}
                className={`rounded-md p-1 transition-colors ${overAssigned ? 'text-red-50 hover:bg-red-900' : 'text-ink-400 hover:bg-ink-100 hover:text-ink-700'}`} title="Download">
                <Download size={13} />
              </button>
            )}
          </div>
        )
      },
    }),
    ch.display({
      id: 'expiry_status',
      header: 'Status',
      cell: ({ row }) => <StatusBadge status={row.original.expiry_status} />,
    }),
    ch.display({
      id: 'actions',
      header: 'Actions',
      cell: ({ row }) => {
        const overAssigned = row.original.available_licenses < 0
        return (
          <div className="flex items-center gap-1">
            <button onClick={() => onEdit(row.original)}
              className={`rounded-md p-1.5 transition-colors ${overAssigned ? 'text-red-50 hover:bg-red-900' : 'text-ink-400 hover:bg-ink-100 hover:text-ink-700'}`} title="Edit">
              <Pencil size={14} />
            </button>
            <button onClick={() => onDelete(row.original)}
              className={`rounded-md p-1.5 transition-colors ${overAssigned ? 'text-red-50 hover:bg-red-900' : 'text-ink-400 hover:bg-status-dangerBg hover:text-status-danger'}`} title="Delete">
              <Trash2 size={14} />
            </button>
          </div>
        )
      },
    }),
  ], [licenses, selectedIds, onViewNda, onDownloadNda])

  const table = useReactTable({
    data: licenses, columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: { pagination: { pageSize: 25 } },
  })

  return (
    <div className="card overflow-hidden">
      {/* Many columns — horizontal scroll keeps every column reachable without over-compressing them */}
      <div className="overflow-x-auto">
        <table className="w-full text-sm min-w-[1700px]">
          <thead className="sticky top-0 bg-ink-50 border-b border-ink-200">
            {table.getHeaderGroups().map(hg => (
              <tr key={hg.id}>
                {hg.headers.map(header => (
                  <th key={header.id}
                    className="px-4 py-3 text-left text-xs font-semibold text-ink-500 uppercase tracking-wide whitespace-nowrap">
                    {header.column.getCanSort() ? (
                      <button onClick={header.column.getToggleSortingHandler()}
                        className="flex items-center gap-1 hover:text-ink-900 transition-colors">
                        {flexRender(header.column.columnDef.header, header.getContext())}
                        {header.column.getIsSorted() === 'asc'  && <ChevronUp size={13} />}
                        {header.column.getIsSorted() === 'desc' && <ChevronDown size={13} />}
                      </button>
                    ) : flexRender(header.column.columnDef.header, header.getContext())}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody className="divide-y divide-ink-100">
            {table.getRowModel().rows.map(row => {
              const isOverAssigned = row.original.available_licenses < 0
              return (
                <tr key={row.id}
                  className={isOverAssigned ? 'bg-red-800 hover:bg-red-900 transition-colors' : 'hover:bg-ink-50/60 transition-colors'}
                >
                  {row.getVisibleCells().map(cell => (
                    <td key={cell.id} className="px-4 py-3 align-middle whitespace-nowrap">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between border-t border-ink-100 px-4 py-3">
        <p className="text-sm text-ink-500">
          {licenses.length} license{licenses.length !== 1 ? 's' : ''}
          {table.getPageCount() > 1 && ` · page ${table.getState().pagination.pageIndex + 1} of ${table.getPageCount()}`}
        </p>
        <div className="flex items-center gap-2">
          <button onClick={() => table.previousPage()} disabled={!table.getCanPreviousPage()}
            className="rounded-md p-1.5 text-ink-500 hover:bg-ink-100 disabled:opacity-30 transition-colors">
            <ChevronLeft size={16} />
          </button>
          <button onClick={() => table.nextPage()} disabled={!table.getCanNextPage()}
            className="rounded-md p-1.5 text-ink-500 hover:bg-ink-100 disabled:opacity-30 transition-colors">
            <ChevronRight size={16} />
          </button>
        </div>
      </div>
    </div>
  )
}
