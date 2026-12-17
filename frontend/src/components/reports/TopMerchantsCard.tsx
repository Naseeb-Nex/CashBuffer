import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Store } from 'lucide-react'

import { reports } from '@/lib/api'
import { formatCurrency } from '@/lib/format'
import { useDisplayLocale } from '@/hooks/use-display-locale'
import { usePrivacyMode } from '@/hooks/use-privacy-mode'
import { Skeleton } from '@/components/ui/skeleton'

interface TopMerchantsCardProps {
  accountIds?: string[]
  startDate?: string
  endDate?: string
  months?: number
  currency: string
}

export function TopMerchantsCard({
  accountIds,
  startDate,
  endDate,
  months = 3,
  currency,
}: TopMerchantsCardProps) {
  const { t } = useTranslation()
  const locale = useDisplayLocale()
  const { mask } = usePrivacyMode()

  const { data, isLoading, isError } = useQuery({
    queryKey: ['reports', 'merchants', months, accountIds ?? null, startDate ?? null, endDate ?? null],
    queryFn: () =>
      reports.merchants({
        months,
        direction: 'out',
        limit: 8,
        accountIds,
        startDate,
        endDate,
      }),
  })

  const items = data?.items ?? []
  const displayCurrency = data?.currency ?? currency
  const maxTotal = items.length > 0 ? items[0].total : 0

  return (
    <div className="bg-card rounded-xl border border-border shadow-sm flex flex-col" data-testid="top-merchants-card">
      <div className="flex items-center justify-between gap-3 border-b border-border px-5 py-4">
        <div className="flex items-center gap-2 min-w-0">
          <Store className="h-4 w-4 shrink-0 text-muted-foreground" />
          <p className="truncate text-sm font-semibold text-foreground">
            {t('reports.topMerchants')}
          </p>
        </div>
        {data && (
          <span className="shrink-0 text-xs tabular-nums text-muted-foreground">
            {mask(formatCurrency(data.total, displayCurrency, locale))}
          </span>
        )}
      </div>
      <div className="flex-1 p-5">
        {isLoading ? (
          <div className="space-y-3">
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
          </div>
        ) : isError ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            {t('reports.loadFailed')}
          </p>
        ) : items.length === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            {t('reports.noMerchants')}
          </p>
        ) : (
          <div className="space-y-3">
            {items.map((item) => {
              const barWidth = maxTotal > 0 ? Math.max(4, Math.round((item.total / maxTotal) * 100)) : 0
              return (
                <div key={item.key} className="space-y-1">
                  <div className="flex items-baseline justify-between gap-2 text-sm">
                    <span className="truncate font-medium text-foreground">{item.merchant}</span>
                    <div className="flex items-baseline gap-2 shrink-0 tabular-nums">
                      <span className="text-xs text-muted-foreground">
                        {t('reports.merchantCount', { count: item.count })}
                      </span>
                      <span className="font-semibold text-foreground">
                        {mask(formatCurrency(item.total, displayCurrency, locale))}
                      </span>
                      <span className="w-11 text-end text-xs text-muted-foreground">
                        {item.share.toFixed(1)}%
                      </span>
                    </div>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                    <div
                      className="h-full rounded-full bg-primary transition-all"
                      style={{ width: `${barWidth}%` }}
                    />
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
