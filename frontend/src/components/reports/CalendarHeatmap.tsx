import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { CalendarDays, ChevronLeft, ChevronRight } from 'lucide-react'

import { transactions as transactionsApi } from '@/lib/api'
import { currentMonth, monthLabel, shiftMonth } from '@/lib/month-utils'
import { formatCurrency } from '@/lib/format'
import { useDateLocale, useDisplayLocale } from '@/hooks/use-display-locale'
import { usePrivacyMode } from '@/hooks/use-privacy-mode'
import { Button } from '@/components/ui/button'
import { Hint } from '@/components/ui/tooltip'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

interface CalendarHeatmapProps {
  accountIds?: string[]
  currency: string
}

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

export function CalendarHeatmap({ accountIds, currency }: CalendarHeatmapProps) {
  const { t } = useTranslation()
  const locale = useDisplayLocale()
  const dateLocale = useDateLocale()
  const { mask } = usePrivacyMode()
  const [month, setMonth] = useState(() => currentMonth())

  const { data, isLoading, isError } = useQuery({
    queryKey: ['transactions', 'calendar', 'heatmap', month, accountIds ?? null],
    queryFn: () =>
      transactionsApi.calendar({
        month: `${month}-01`,
        ...(accountIds && accountIds.length > 0 ? { account_ids: accountIds } : {}),
      }),
  })

  const maxExpense = useMemo(() => {
    if (!data?.days) return 0
    return data.days.reduce((max, d) => {
      if (!d.in_month) return max
      return Math.max(max, d.actual_expense ?? 0)
    }, 0)
  }, [data])

  const displayCurrency = data?.currency ?? currency
  const monthText = monthLabel(month, dateLocale)

  return (
    <div className="bg-card rounded-xl border border-border shadow-sm flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-5 py-4">
        <div className="flex items-center gap-2 min-w-0">
          <CalendarDays className="h-4 w-4 shrink-0 text-muted-foreground" />
          <p className="text-sm font-semibold text-foreground">
            {t('reports.spendingHeatmap')}
          </p>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <Hint label={t('common.previousMonth')}>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="h-7 w-7"
              aria-label={t('common.previousMonth')}
              onClick={() => setMonth((m) => shiftMonth(m, -1))}
            >
              <ChevronLeft className="h-4 w-4 rtl:rotate-180" />
            </Button>
          </Hint>
          <span className="min-w-[6.5rem] text-center text-xs font-medium text-muted-foreground">
            {monthText}
          </span>
          <Hint label={t('common.nextMonth')}>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="h-7 w-7"
              aria-label={t('common.nextMonth')}
              onClick={() => setMonth((m) => shiftMonth(m, 1))}
            >
              <ChevronRight className="h-4 w-4 rtl:rotate-180" />
            </Button>
          </Hint>
        </div>
      </div>

      <div className="flex-1 p-5">
        {isLoading ? (
          <Skeleton className="h-44 w-full" />
        ) : isError ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            {t('reports.loadFailed')}
          </p>
        ) : !data?.days?.length ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            {t('reports.noHeatmapData')}
          </p>
        ) : (
          <div className="space-y-2">
            <div className="grid grid-cols-7 gap-1.5 text-center">
              {WEEKDAYS.map((wd) => (
                <div key={wd} className="text-[10px] font-medium text-muted-foreground">
                  {wd}
                </div>
              ))}
            </div>
            <div className="grid grid-cols-7 gap-1.5" data-testid="calendar-heatmap-grid">
              {data.days.map((day) => {
                const exp = day.actual_expense ?? 0
                const ratio = maxExpense > 0 && day.in_month ? exp / maxExpense : 0
                const level =
                  !day.in_month || exp <= 0
                    ? 0
                    : ratio > 0.75
                      ? 4
                      : ratio > 0.5
                        ? 3
                        : ratio > 0.25
                          ? 2
                          : 1
                const dayNum = Number(day.date.slice(-2))
                const label = `${day.date}: ${mask(formatCurrency(exp, displayCurrency, locale))}`
                return (
                  <Hint key={day.date} label={label}>
                    <div
                      tabIndex={day.in_month ? 0 : -1}
                      aria-label={label}
                      className={cn(
                        'flex h-8 items-center justify-center rounded-md border text-[11px] tabular-nums transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                        !day.in_month && 'border-transparent bg-transparent text-muted-foreground/30',
                        day.in_month && level === 0 && 'border-border bg-muted/40 text-muted-foreground',
                        day.in_month && level === 1 && 'border-rose-200 bg-rose-100 text-rose-900 dark:border-rose-900/50 dark:bg-rose-950/40 dark:text-rose-200',
                        day.in_month && level === 2 && 'border-rose-300 bg-rose-200 text-rose-950 dark:border-rose-800/60 dark:bg-rose-900/50 dark:text-rose-100',
                        day.in_month && level === 3 && 'border-rose-400 bg-rose-400/80 text-white dark:border-rose-700 dark:bg-rose-700/80',
                        day.in_month && level === 4 && 'border-rose-600 bg-rose-600 text-white dark:border-rose-500 dark:bg-rose-600',
                      )}
                    >
                      {dayNum}
                    </div>
                  </Hint>
                )
              })}
            </div>
            <div className="flex items-center justify-end gap-1.5 pt-1 text-[10px] text-muted-foreground">
              <span>{t('reports.heatmapLess')}</span>
              <span className="h-2.5 w-2.5 rounded-sm border border-border bg-muted/40" />
              <span className="h-2.5 w-2.5 rounded-sm bg-rose-100 dark:bg-rose-950/40" />
              <span className="h-2.5 w-2.5 rounded-sm bg-rose-200 dark:bg-rose-900/50" />
              <span className="h-2.5 w-2.5 rounded-sm bg-rose-400/80 dark:bg-rose-700/80" />
              <span className="h-2.5 w-2.5 rounded-sm bg-rose-600" />
              <span>{t('reports.heatmapMore')}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
