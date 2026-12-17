import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { ShieldCheck, ShieldAlert, ShieldX } from 'lucide-react'

import { formatCurrency } from '@/lib/format'
import { useDisplayLocale } from '@/hooks/use-display-locale'
import { usePrivacyMode } from '@/hooks/use-privacy-mode'
import { type BufferHealth, useCashBufferData } from '@/lib/cash-buffer'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

const HEALTH_STYLE: Record<BufferHealth, { badge: string; icon: typeof ShieldCheck }> = {
  ok: {
    badge: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400',
    icon: ShieldCheck,
  },
  warn: {
    badge: 'border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-400',
    icon: ShieldAlert,
  },
  low: {
    badge: 'border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-400',
    icon: ShieldX,
  },
}

export function CashBufferContent({
  currency,
  accountIds,
  compact = false,
}: {
  currency: string
  accountIds?: string[] | null
  compact?: boolean
}) {
  const { t } = useTranslation()
  const locale = useDisplayLocale()
  const { mask } = usePrivacyMode()
  const data = useCashBufferData(accountIds)
  const money = (v: number) => mask(formatCurrency(v, currency, locale))

  if (data.isLoading) {
    return (
      <div className="space-y-3">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-2/3" />
      </div>
    )
  }

  const { badge, icon: HealthIcon } = HEALTH_STYLE[data.health]

  return (
    <div className={cn('flex flex-col gap-3', compact && 'gap-2.5')}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-xs text-muted-foreground">{t('cashBuffer.spendableLiquid')}</p>
          <p
            className="text-2xl font-bold tabular-nums tracking-tight text-foreground"
            data-testid="cash-buffer-spendable"
          >
            {money(data.spendableBalance)}
          </p>
          {data.reservedBalance > 0 && (
            <p className="text-xs text-muted-foreground tabular-nums">
              {t('cashBuffer.reservedExcluded', { amount: money(data.reservedBalance) })}
            </p>
          )}
        </div>
        <Badge
          variant="outline"
          className={cn('gap-1 font-medium', badge)}
          data-testid="cash-buffer-health"
        >
          <HealthIcon className="h-3.5 w-3.5" />
          {t(`cashBuffer.health.${data.health}`)}
        </Badge>
      </div>

      <div className="grid grid-cols-2 gap-3 rounded-lg bg-muted/40 px-3 py-2.5 text-sm">
        <div>
          <p className="text-[11px] text-muted-foreground">{t('cashBuffer.runway')}</p>
          {data.runwayLoading ? (
            <Skeleton className="mt-1 h-5 w-20" />
          ) : (
            <p className="font-semibold tabular-nums text-foreground" data-testid="cash-buffer-runway">
              {data.runwayDays === null
                ? t('cashBuffer.runwaySafe', { days: 90 })
                : t('cashBuffer.runwayDays', { days: data.runwayDays })}
            </p>
          )}
        </div>
        <div>
          <p className="text-[11px] text-muted-foreground">
            {data.targetGoal ? data.targetGoal.name : t('cashBuffer.targetLabel')}
          </p>
          {data.targetAmount !== null ? (
            <p className="font-semibold tabular-nums text-foreground">
              {money(data.targetAmount)}
            </p>
          ) : (
            <Link to="/goals" className="text-xs font-medium text-primary hover:underline">
              {t('cashBuffer.setGoal')}
            </Link>
          )}
        </div>
      </div>

      {data.progressPct !== null && (
        <div className="space-y-1">
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span>{t('cashBuffer.goalProgress')}</span>
            <span className="tabular-nums font-medium text-foreground">{data.progressPct}%</span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
            <div
              className={cn(
                'h-full rounded-full transition-all',
                data.health === 'ok'
                  ? 'bg-emerald-500'
                  : data.health === 'warn'
                    ? 'bg-amber-500'
                    : 'bg-rose-500',
              )}
              style={{ width: `${data.progressPct}%` }}
            />
          </div>
        </div>
      )}
    </div>
  )
}

export function CashBufferSummaryCard({
  currency,
  accountIds,
}: {
  currency: string
  accountIds?: string[] | null
}) {
  const { t } = useTranslation()

  return (
    <div className="bg-card rounded-xl border border-border shadow-sm mb-5" data-testid="reports-cash-buffer">
      <div className="flex items-center justify-between gap-3 border-b border-border px-5 py-3.5">
        <p className="text-sm font-semibold text-foreground">{t('cashBuffer.title')}</p>
        <Link to="/goals" className="text-xs font-medium text-primary hover:underline">
          {t('cashBuffer.manageGoals')} <span aria-hidden="true" className="rtl-mirror">&rarr;</span>
        </Link>
      </div>
      <div className="p-5">
        <CashBufferContent currency={currency} accountIds={accountIds} compact />
      </div>
    </div>
  )
}
