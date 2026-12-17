import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { ArrowRight, Mail, RefreshCw, Unplug } from 'lucide-react'

import { emailIngestion as emailIngestionApi } from '@/lib/api'
import { extractApiError } from '@/lib/api-errors'
import { useWorkspace } from '@/contexts/workspace-context'
import { useDateLocale } from '@/hooks/use-display-locale'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { DeleteConfirmationDialog } from '@/components/delete-confirmation-dialog'
import type { GmailConnectionStatus } from '@/types'

function statusBadgeVariant(status: GmailConnectionStatus): 'default' | 'secondary' | 'destructive' {
  if (status === 'connected') return 'default'
  if (status === 'needs_reconnect') return 'destructive'
  return 'secondary'
}

export function EmailTransactionsSettingsSection() {
  const { t } = useTranslation()
  const locale = useDateLocale()
  const queryClient = useQueryClient()
  const { canWrite } = useWorkspace()
  const [searchParams, setSearchParams] = useSearchParams()
  const [disconnectOpen, setDisconnectOpen] = useState(false)

  useEffect(() => {
    const gmailParam = searchParams.get('gmail')
    const gmailErr = searchParams.get('gmail_error')
    if (gmailParam === 'connected') {
      toast.success(t('emailIngestion.connectedToast'))
      queryClient.invalidateQueries({ queryKey: ['email-ingestion'] })
      const next = new URLSearchParams(searchParams)
      next.delete('gmail')
      setSearchParams(next, { replace: true })
    } else if (gmailErr) {
      toast.error(t('emailIngestion.connectErrorToast', { error: gmailErr }))
      const next = new URLSearchParams(searchParams)
      next.delete('gmail_error')
      setSearchParams(next, { replace: true })
    }
  }, [searchParams, setSearchParams, queryClient, t])

  const { data: status, isLoading } = useQuery({
    queryKey: ['email-ingestion', 'gmail-status'],
    queryFn: () => emailIngestionApi.gmailStatus(),
  })

  const connectMutation = useMutation({
    mutationFn: () => emailIngestionApi.gmailAuthorizeUrl(),
    onSuccess: (res) => {
      window.location.assign(res.authorize_url)
    },
    onError: (err) => {
      toast.error(extractApiError(err, t('emailIngestion.authorizeError')))
    },
  })

  const disconnectMutation = useMutation({
    mutationFn: () => emailIngestionApi.gmailDisconnect(),
    onSuccess: () => {
      setDisconnectOpen(false)
      toast.success(t('emailIngestion.disconnectedToast'))
      queryClient.invalidateQueries({ queryKey: ['email-ingestion'] })
    },
    onError: (err) => {
      toast.error(extractApiError(err, t('emailIngestion.disconnectError')))
    },
  })

  const pullMutation = useMutation({
    mutationFn: () => emailIngestionApi.trigger(),
    onSuccess: () => {
      toast.success(t('emailIngestion.pullQueued'))
      queryClient.invalidateQueries({ queryKey: ['email-ingestion'] })
    },
    onError: (err) => {
      toast.error(extractApiError(err, t('emailIngestion.pullError')))
    },
  })

  const statusLabel = (s: GmailConnectionStatus) => {
    if (s === 'connected') return t('emailIngestion.statusConnected')
    if (s === 'needs_reconnect') return t('emailIngestion.statusNeedsReconnect')
    return t('emailIngestion.statusNotConnected')
  }

  return (
    <>
      <Card>
        <CardHeader>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <CardTitle className="flex items-center gap-2 text-base">
                <Mail className="h-4 w-4 text-muted-foreground" />
                {t('emailIngestion.settingsTitle')}
              </CardTitle>
              <CardDescription>{t('emailIngestion.settingsDescription')}</CardDescription>
            </div>
            {status && (
              <Badge variant={statusBadgeVariant(status.status)}>
                {statusLabel(status.status)}
              </Badge>
            )}
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {isLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-5 w-48" />
              <Skeleton className="h-9 w-40" />
            </div>
          ) : status ? (
            <>
              <div className="grid gap-3 text-sm sm:grid-cols-2">
                <div>
                  <p className="text-xs text-muted-foreground">{t('emailIngestion.accountLabel')}</p>
                  <p className="font-medium mt-0.5">
                    {status.account_email ?? t('emailIngestion.noAccountConnected')}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">{t('emailIngestion.lastRunLabel')}</p>
                  <p className="font-medium mt-0.5">
                    {status.last_synced_at
                      ? new Date(status.last_synced_at).toLocaleString(locale)
                      : t('emailIngestion.neverSynced')}
                    {status.last_run_status ? ` (${status.last_run_status})` : ''}
                  </p>
                </div>
              </div>

              {status.last_error && (
                <p className="text-xs text-destructive">{status.last_error}</p>
              )}

              <div className="flex flex-wrap items-center gap-2">
                {status.status !== 'connected' ? (
                  <Button
                    type="button"
                    onClick={() => connectMutation.mutate()}
                    disabled={!canWrite || connectMutation.isPending}
                    className="rounded-lg"
                  >
                    <Mail className="me-2 h-4 w-4" />
                    {status.status === 'needs_reconnect'
                      ? t('emailIngestion.reconnectGmail')
                      : t('emailIngestion.connectGmail')}
                  </Button>
                ) : (
                  <>
                    <Button
                      type="button"
                      onClick={() => pullMutation.mutate()}
                      disabled={!canWrite || pullMutation.isPending}
                      className="rounded-lg"
                    >
                      <RefreshCw
                        className={`me-2 h-4 w-4 ${pullMutation.isPending ? 'animate-spin' : ''}`}
                      />
                      {t('emailIngestion.pullNow')}
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => setDisconnectOpen(true)}
                      disabled={!canWrite || disconnectMutation.isPending}
                      className="rounded-lg"
                    >
                      <Unplug className="me-2 h-4 w-4" />
                      {t('emailIngestion.disconnectGmail')}
                    </Button>
                  </>
                )}

                <Button type="button" variant="ghost" asChild className="rounded-lg ms-auto">
                  <Link to="/email-ingestion">
                    {t('emailIngestion.managePageLink')}
                    <ArrowRight className="ms-1.5 h-4 w-4 rtl-mirror" />
                  </Link>
                </Button>
              </div>
            </>
          ) : null}
        </CardContent>
      </Card>

      <DeleteConfirmationDialog
        open={disconnectOpen}
        onClose={() => setDisconnectOpen(false)}
        title={t('emailIngestion.disconnectConfirmTitle')}
        description={t('emailIngestion.disconnectConfirmDescription')}
        confirmLabel={t('emailIngestion.disconnectGmail')}
        onConfirm={() => disconnectMutation.mutate()}
        isPending={disconnectMutation.isPending}
      />
    </>
  )
}
