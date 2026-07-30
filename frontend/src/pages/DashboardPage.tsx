import { useEffect, useState, useCallback } from 'react'
import { Globe, Clock, XCircle, Package, KeyRound, Users, PieChart, ShieldAlert, IndianRupee, AlertOctagon } from 'lucide-react'
import { AppLayout } from '@/components/layout/AppLayout'
import { StatCard } from '@/components/dashboard/StatCard'
import { DomainList } from '@/components/dashboard/DomainList'
import { LicenseList } from '@/components/dashboard/LicenseList'
import { LoadingSpinner, ErrorState } from '@/components/ui/States'
import { api } from '@/lib/api'
import { CombinedDashboardStats } from '@/types'
import { formatCurrency } from '@/lib/utils'

export function DashboardPage() {
  const [stats, setStats]     = useState<CombinedDashboardStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError]     = useState<string | null>(null)

  const fetchDashboard = useCallback(async () => {
    try {
      const res = await api.get('/dashboard/combined')
      setStats(res.data)
      setError(null)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load dashboard')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchDashboard()
    const interval = setInterval(fetchDashboard, 30000)
    return () => clearInterval(interval)
  }, [fetchDashboard])

  return (
    <AppLayout>
      <div className="mb-6">
        <h1 className="text-xl font-semibold text-ink-900">Dashboard</h1>
        <p className="text-sm text-ink-500 mt-0.5">Overview of all tracked services and licenses</p>
      </div>

      {loading && <LoadingSpinner label="Loading dashboard…" />}
      {error   && <ErrorState message={error} />}

      {stats && (
        <div className="space-y-10">

          {/* ── Section 1: Services ── */}
          <section>
            <h2 className="text-sm font-semibold text-ink-500 uppercase tracking-wide mb-3">Services</h2>

            <div className="grid grid-cols-3 gap-4 mb-6">
              <StatCard label="Total Services" value={stats.services.total}         icon={Globe} />
              <StatCard label="Expiring Soon"  value={stats.services.expiring_soon} icon={Clock}   variant="warning" />
              <StatCard label="Expired"        value={stats.services.expired}       icon={XCircle} variant="danger" />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <DomainList
                title="Expiring in Next 60 Days"
                services={stats.services.expiring_next_60}
                emptyLabel="No services expiring in the next 60 days  🎉"
              />
              <DomainList
                title="Recently Expired"
                services={stats.services.recently_expired}
                emptyLabel="No expired services"
              />
            </div>
          </section>

          {/* ── Section 2: Licenses ── */}
          <section>
            <h2 className="text-sm font-semibold text-ink-500 uppercase tracking-wide mb-3">Licenses</h2>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
              <StatCard label="Total Products"   value={stats.licenses.total_products}   icon={Package} />
              <StatCard label="Total Licenses"   value={stats.licenses.total_licenses}   icon={KeyRound} />
              <StatCard label="Total Assigned"   value={stats.licenses.total_assigned}   icon={Users} />
              <StatCard label="Total Available"  value={stats.licenses.total_available}  icon={PieChart} />
            </div>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
              <StatCard label="Expired Licenses" value={stats.licenses.expired_licenses} icon={ShieldAlert} variant="danger" />
              <StatCard label="Expiring Soon"    value={stats.licenses.expiring_soon}    icon={Clock} variant="warning" />

              {/* Sum of the absolute shortage across all over-assigned products — replaces the old Utilization % card */}
              <div className={`card p-5 ${stats.licenses.total_over_used_licenses > 0 ? 'bg-red-800' : ''}`}>
                <div className="flex items-center justify-between">
                  <div>
                    <p className={`text-sm font-medium ${stats.licenses.total_over_used_licenses > 0 ? 'text-red-50' : 'text-ink-500'}`}>
                      Total Over Assigned
                    </p>
                    <p className={`mt-2 text-2xl font-semibold ${stats.licenses.total_over_used_licenses > 0 ? 'text-red-50' : 'text-ink-900'}`}>
                      {stats.licenses.total_over_used_licenses}
                    </p>
                  </div>
                  <div className={`flex h-10 w-10 items-center justify-center rounded-lg ${stats.licenses.total_over_used_licenses > 0 ? 'bg-red-900' : 'bg-ink-100'}`}>
                    <AlertOctagon size={18} className={stats.licenses.total_over_used_licenses > 0 ? 'text-red-50' : 'text-ink-600'} />
                  </div>
                </div>
              </div>

              <div className="card p-5">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm text-ink-500 font-medium">Est. Monthly Cost</p>
                    <p className="mt-2 text-2xl font-semibold text-ink-900">
                      {formatCurrency(stats.licenses.estimated_monthly_cost)}
                    </p>
                  </div>
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-ink-100">
                    <IndianRupee size={18} className="text-ink-600" />
                  </div>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <LicenseList
                title="Expiring Soon Licenses"
                licenses={stats.licenses.expiring_next_60}
                emptyLabel="No licenses renewing in the next 60 days  🎉"
              />
              <LicenseList
                title="Recently Expired Licenses"
                licenses={stats.licenses.recently_expired}
                emptyLabel="No expired licenses"
              />
            </div>
          </section>

        </div>
      )}
    </AppLayout>
  )
}
