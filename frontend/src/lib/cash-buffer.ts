import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'

import { accounts as accountsApi, forecast, goals as goalsApi } from '@/lib/api'
import { useHasModule } from '@/contexts/workspace-context'
import type { Goal } from '@/types'

const LIQUID_ACCOUNT_TYPES = new Set(['checking', 'savings', 'wallet'])
const BUFFER_NAME_RE = /buffer|emergency|reserve|rainy|safety/i

export type BufferHealth = 'ok' | 'warn' | 'low'

export function pickBufferGoal(goalsList: Goal[]): Goal | null {
  const active = goalsList.filter((g) => g.status === 'active')
  if (active.length === 0) return null
  return (
    active.find((g) => BUFFER_NAME_RE.test(g.name)) ??
    active.find((g) => g.tracking_type === 'account' || g.tracking_type === 'net_worth') ??
    active[0]
  )
}

export function computeBufferHealth(
  spendableBalance: number,
  runwayDays: number | null,
  targetAmount: number | null,
): BufferHealth {
  if (
    spendableBalance <= 0 ||
    (runwayDays !== null && runwayDays < 30) ||
    (targetAmount !== null && targetAmount > 0 && spendableBalance < targetAmount * 0.5)
  ) {
    return 'low'
  }
  if (
    (runwayDays !== null && runwayDays < 60) ||
    (targetAmount !== null && targetAmount > 0 && spendableBalance < targetAmount)
  ) {
    return 'warn'
  }
  return 'ok'
}

export function useCashBufferData(accountIds?: string[] | null) {
  const hasGoals = useHasModule()('goals')

  const accountsQuery = useQuery({
    queryKey: ['accounts'],
    queryFn: () => accountsApi.list(),
  })

  const cashflowQuery = useQuery({
    queryKey: ['forecast', 'cashflow', 90],
    queryFn: () => forecast.cashflow(90, true),
  })

  const goalsQuery = useQuery({
    queryKey: ['goals'],
    queryFn: () => goalsApi.list(),
    enabled: hasGoals,
  })

  const computed = useMemo(() => {
    const allAccounts = accountsQuery.data ?? []
    const liquidAccounts = allAccounts.filter(
      (a) =>
        !a.is_closed &&
        LIQUID_ACCOUNT_TYPES.has(a.type) &&
        (!accountIds || accountIds.includes(a.id)),
    )

    let liquidBalance = 0
    let reservedBalance = 0
    for (const acc of liquidAccounts) {
      const bal = Number(acc.balance_primary ?? acc.current_balance ?? 0)
      const rawBal = Number(acc.current_balance ?? 0)
      const rawReserved = Number(acc.reserved_total ?? 0)
      const reservedPrimary =
        acc.balance_primary != null && rawBal !== 0
          ? rawReserved * (bal / rawBal)
          : rawReserved
      liquidBalance += bal
      reservedBalance += reservedPrimary
    }

    const spendableBalance = liquidBalance - reservedBalance
    const runwayDays = cashflowQuery.data?.summary.runway_days ?? null
    const targetGoal = pickBufferGoal(goalsQuery.data ?? [])
    const targetAmount = targetGoal
      ? Number(targetGoal.target_amount_primary ?? targetGoal.target_amount)
      : null
    const progressPct =
      targetAmount && targetAmount > 0
        ? Math.max(0, Math.min(100, Math.round((spendableBalance / targetAmount) * 100)))
        : null
    const health = computeBufferHealth(spendableBalance, runwayDays, targetAmount)

    return {
      liquidAccountsCount: liquidAccounts.length,
      liquidBalance,
      reservedBalance,
      spendableBalance,
      runwayDays,
      targetGoal,
      targetAmount,
      progressPct,
      health,
    }
  }, [accountsQuery.data, cashflowQuery.data, goalsQuery.data, accountIds])

  return {
    ...computed,
    isLoading: accountsQuery.isLoading,
    runwayLoading: cashflowQuery.isLoading,
    isError: accountsQuery.isError && cashflowQuery.isError,
    refetch: () => {
      accountsQuery.refetch()
      cashflowQuery.refetch()
      if (hasGoals) goalsQuery.refetch()
    },
  }
}
