import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import {
  CheckCircle2,
  ExternalLink,
  FileText,
  Mail,
  Plus,
  RefreshCw,
  Settings,
  Trash2,
} from 'lucide-react'

import {
  accounts as accountsApi,
  categories as categoriesApi,
  categoryGroups as categoryGroupsApi,
  emailIngestion as emailIngestionApi,
} from '@/lib/api'
import { extractApiError } from '@/lib/api-errors'
import { useWorkspace } from '@/contexts/workspace-context'
import { useDateLocale } from '@/hooks/use-display-locale'
import { PageHeader } from '@/components/page-header'
import { CategorySelect } from '@/components/category-select'
import { DeleteConfirmationDialog } from '@/components/delete-confirmation-dialog'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Hint } from '@/components/ui/tooltip'
import type { EmailAllowedSender, EmailIngestionRun, QuarantinedEmail } from '@/types'

const INTERVAL_OPTIONS = [15, 30, 60, 120, 360, 720, 1440]

function runStatusVariant(status: string): 'default' | 'secondary' | 'destructive' {
  if (status === 'success') return 'default'
  if (status === 'error' || status === 'failed') return 'destructive'
  return 'secondary'
}

export default function EmailIngestionPage() {
  const { t } = useTranslation()
  const locale = useDateLocale()
  const queryClient = useQueryClient()
  const { canWrite } = useWorkspace()

  const [newSender, setNewSender] = useState('')
  const [newParser, setNewParser] = useState('generic')
  const [newLabel, setNewLabel] = useState('')
  const [deleteTarget, setDeleteTarget] = useState<EmailAllowedSender | null>(null)
  const [logsRun, setLogsRun] = useState<EmailIngestionRun | null>(null)
  const [resolveTarget, setResolveTarget] = useState<QuarantinedEmail | null>(null)

  const [resDesc, setResDesc] = useState('')
  const [resAmount, setResAmount] = useState('')
  const [resType, setResType] = useState<'debit' | 'credit'>('debit')
  const [resAccountId, setResAccountId] = useState('')
  const [resCategoryId, setResCategoryId] = useState('')
  const [resDate, setResDate] = useState('')
  const [resRemember, setResRemember] = useState(false)

  const { data: runs = [], isLoading: runsLoading } = useQuery({
    queryKey: ['email-ingestion', 'runs'],
    queryFn: () => emailIngestionApi.listRuns(50),
    refetchInterval: (query) => {
      const list = query.state.data ?? []
      return list.some((r) => r.status === 'queued' || r.status === 'running') ? 2000 : false
    },
  })

  const hasActiveRun = runs.some((r) => r.status === 'queued' || r.status === 'running')

  const { data: gmailStatus } = useQuery({
    queryKey: ['email-ingestion', 'gmail-status'],
    queryFn: () => emailIngestionApi.gmailStatus(),
    refetchInterval: hasActiveRun ? 2000 : false,
  })

  const { data: config, isLoading: configLoading } = useQuery({
    queryKey: ['email-ingestion', 'config'],
    queryFn: () => emailIngestionApi.getConfig(),
    refetchInterval: hasActiveRun ? 2000 : false,
  })

  const { data: parsers = [] } = useQuery({
    queryKey: ['email-ingestion', 'parsers'],
    queryFn: () => emailIngestionApi.listParsers(),
  })

  const { data: senders = [], isLoading: sendersLoading } = useQuery({
    queryKey: ['email-ingestion', 'allowed-senders'],
    queryFn: () => emailIngestionApi.listAllowedSenders(),
  })

  const { data: quarantine = [], isLoading: quarantineLoading } = useQuery({
    queryKey: ['email-ingestion', 'quarantine'],
    queryFn: () => emailIngestionApi.listQuarantine(false),
  })

  const { data: accounts = [] } = useQuery({
    queryKey: ['accounts'],
    queryFn: () => accountsApi.list(),
  })

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => categoriesApi.list(),
  })

  const { data: groups = [] } = useQuery({
    queryKey: ['category-groups'],
    queryFn: () => categoryGroupsApi.list(),
  })

  const activeAccounts = accounts.filter((a) => !a.closed_at)

  const updateConfigMutation = useMutation({
    mutationFn: (payload: Parameters<typeof emailIngestionApi.updateConfig>[0]) =>
      emailIngestionApi.updateConfig(payload),
    onSuccess: () => {
      toast.success(t('emailIngestion.configSaved'))
      queryClient.invalidateQueries({ queryKey: ['email-ingestion'] })
    },
    onError: (err) => {
      toast.error(extractApiError(err, t('emailIngestion.configError')))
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

  const addSenderMutation = useMutation({
    mutationFn: () =>
      emailIngestionApi.createAllowedSender({
        sender_address: newSender.trim(),
        parser_key: newParser,
        label: newLabel.trim() || null,
        is_active: true,
      }),
    onSuccess: (created) => {
      setNewSender('')
      setNewLabel('')
      queryClient.setQueryData<EmailAllowedSender[]>(
        ['email-ingestion', 'allowed-senders'],
        (prev) => (prev ? [created, ...prev] : [created]),
      )
      queryClient.invalidateQueries({ queryKey: ['email-ingestion', 'allowed-senders'] })
      toast.success(t('emailIngestion.senderAdded'))
    },
    onError: (err) => {
      toast.error(extractApiError(err, t('emailIngestion.senderAddError')))
    },
  })

  const toggleSenderMutation = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      emailIngestionApi.updateAllowedSender(id, { is_active }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['email-ingestion', 'allowed-senders'] })
    },
    onError: (err) => {
      toast.error(extractApiError(err, t('emailIngestion.senderUpdateError')))
    },
  })

  const updateSenderParserMutation = useMutation({
    mutationFn: ({ id, parser_key }: { id: string; parser_key: string }) =>
      emailIngestionApi.updateAllowedSender(id, { parser_key }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['email-ingestion', 'allowed-senders'] })
    },
    onError: (err) => {
      toast.error(extractApiError(err, t('emailIngestion.senderUpdateError')))
    },
  })

  const deleteSenderMutation = useMutation({
    mutationFn: (id: string) => emailIngestionApi.deleteAllowedSender(id),
    onSuccess: (_res, id) => {
      setDeleteTarget(null)
      queryClient.setQueryData<EmailAllowedSender[]>(
        ['email-ingestion', 'allowed-senders'],
        (prev) => (prev ? prev.filter((s) => s.id !== id) : []),
      )
      queryClient.invalidateQueries({ queryKey: ['email-ingestion', 'allowed-senders'] })
      toast.success(t('emailIngestion.senderDeleted'))
    },
    onError: (err) => {
      toast.error(extractApiError(err, t('emailIngestion.senderDeleteError')))
    },
  })

  const resolveMutation = useMutation({
    mutationFn: (payload: { id: string; action: 'create_transaction' | 'ignore' }) =>
      emailIngestionApi.resolveQuarantine(
        payload.id,
        payload.action === 'ignore'
          ? { action: 'ignore' }
          : {
              action: 'create_transaction',
              description: resDesc.trim(),
              amount: resAmount,
              type: resType,
              account_id: resAccountId || null,
              category_id: resCategoryId || null,
              date: resDate || null,
              remember_sender: resRemember,
            },
      ),
    onSuccess: () => {
      setResolveTarget(null)
      toast.success(t('emailIngestion.quarantineResolved'))
      queryClient.invalidateQueries({ queryKey: ['email-ingestion'] })
      queryClient.invalidateQueries({ queryKey: ['transactions'] })
    },
    onError: (err) => {
      toast.error(extractApiError(err, t('emailIngestion.quarantineResolveError')))
    },
  })

  const openResolveDialog = (item: QuarantinedEmail) => {
    setResolveTarget(item)
    setResDesc(item.subject || item.sender || '')
    setResAmount('')
    setResType('debit')
    setResAccountId(config?.default_account_id || activeAccounts[0]?.id || '')
    setResCategoryId('')
    setResDate(item.received_at ? item.received_at.slice(0, 10) : '')
    setResRemember(false)
  }

  return (
    <div className="space-y-6">
      <PageHeader
        section={t('nav.groupAccounts')}
        title={t('emailIngestion.pageTitle')}
        action={
          <div className="flex items-center gap-2">
            <Button variant="outline" asChild className="rounded-lg">
              <Link to="/workspace/settings">
                <Settings className="me-2 h-4 w-4" />
                {t('emailIngestion.settingsButton')}
              </Link>
            </Button>
            <Button
              type="button"
              onClick={() => pullMutation.mutate()}
              disabled={!canWrite || !gmailStatus?.connected || pullMutation.isPending}
              className="rounded-lg"
            >
              <RefreshCw
                className={`me-2 h-4 w-4 ${pullMutation.isPending ? 'animate-spin' : ''}`}
              />
              {t('emailIngestion.pullNow')}
            </Button>
          </div>
        }
      />

      {/* Schedule & Connection Overview */}
      <Card>
        <CardHeader>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="text-base">{t('emailIngestion.scheduleTitle')}</CardTitle>
              <CardDescription>{t('emailIngestion.scheduleDescription')}</CardDescription>
            </div>
            {gmailStatus && (
              <Badge variant={gmailStatus.connected ? 'default' : 'secondary'}>
                <Mail className="me-1.5 h-3.5 w-3.5" />
                {gmailStatus.connected
                  ? gmailStatus.account_email || t('emailIngestion.statusConnected')
                  : t('emailIngestion.statusNotConnected')}
              </Badge>
            )}
          </div>
        </CardHeader>
        <CardContent>
          {configLoading ? (
            <Skeleton className="h-16 w-full" />
          ) : config ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="flex items-center justify-between rounded-lg border px-4 py-3">
                <div className="space-y-0.5">
                  <Label htmlFor="email-sync-enabled">{t('emailIngestion.enableSchedule')}</Label>
                  <p className="text-xs text-muted-foreground">
                    {config.is_enabled
                      ? t('emailIngestion.scheduleActive')
                      : t('emailIngestion.schedulePaused')}
                  </p>
                </div>
                <Switch
                  id="email-sync-enabled"
                  checked={config.is_enabled}
                  disabled={!canWrite || updateConfigMutation.isPending}
                  onCheckedChange={(checked) =>
                    updateConfigMutation.mutate({ is_enabled: checked })
                  }
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="email-interval">{t('emailIngestion.intervalLabel')}</Label>
                <Select
                  value={String(config.interval_minutes)}
                  onValueChange={(val) =>
                    updateConfigMutation.mutate({ interval_minutes: Number(val) })
                  }
                  disabled={!canWrite || updateConfigMutation.isPending}
                >
                  <SelectTrigger id="email-interval">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {INTERVAL_OPTIONS.map((mins) => (
                      <SelectItem key={mins} value={String(mins)}>
                        {mins < 60
                          ? t('emailIngestion.everyMinutes', { count: mins })
                          : t('emailIngestion.everyHours', { count: mins / 60 })}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="email-default-account">{t('emailIngestion.defaultAccountLabel')}</Label>
                <Select
                  value={config.default_account_id ?? '__none__'}
                  onValueChange={(val) =>
                    updateConfigMutation.mutate({
                      default_account_id: val === '__none__' ? null : val,
                    })
                  }
                  disabled={!canWrite || updateConfigMutation.isPending}
                >
                  <SelectTrigger id="email-default-account">
                    <SelectValue placeholder={t('emailIngestion.firstActiveAccount')} />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__none__">{t('emailIngestion.firstActiveAccount')}</SelectItem>
                    {activeAccounts.map((acc) => (
                      <SelectItem key={acc.id} value={acc.id}>
                        {acc.name} ({acc.currency})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label>{t('emailIngestion.lastRunLabel')}</Label>
                <p className="text-sm font-medium pt-2">
                  {config.last_run_at
                    ? new Date(config.last_run_at).toLocaleString(locale)
                    : t('emailIngestion.neverSynced')}
                </p>
              </div>
              {(config.last_error || gmailStatus?.last_error) && (
                <div className="sm:col-span-2 lg:col-span-4 rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-xs text-destructive">
                  {config.last_error || gmailStatus?.last_error}
                </div>
              )}
            </div>
          ) : null}
        </CardContent>
      </Card>

      <Tabs defaultValue="senders" className="space-y-4">
        <TabsList>
          <TabsTrigger value="senders">
            {t('emailIngestion.tabSenders')} ({senders.length})
          </TabsTrigger>
          <TabsTrigger value="runs">
            {t('emailIngestion.tabRuns')} ({runs.length})
          </TabsTrigger>
          <TabsTrigger value="quarantine">
            {t('emailIngestion.tabQuarantine')} ({quarantine.length})
          </TabsTrigger>
        </TabsList>

        {/* Allowed Senders */}
        <TabsContent value="senders" className="space-y-4 min-w-0">
          <Card className="min-w-0">
            <CardHeader>
              <CardTitle className="text-base">{t('emailIngestion.sendersTitle')}</CardTitle>
              <CardDescription>{t('emailIngestion.sendersDescription')}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 min-w-0">
              {canWrite && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault()
                    if (newSender.trim()) addSenderMutation.mutate()
                  }}
                  className="grid gap-3 sm:grid-cols-4 items-end"
                >
                  <div className="space-y-1.5 sm:col-span-2">
                    <Label htmlFor="sender-email">{t('emailIngestion.senderAddressLabel')}</Label>
                    <Input
                      id="sender-email"
                      type="email"
                      placeholder="alerts@axis.bank.in"
                      value={newSender}
                      onChange={(e) => setNewSender(e.target.value)}
                      required
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="sender-parser">{t('emailIngestion.parserLabel')}</Label>
                    <Select value={newParser} onValueChange={setNewParser}>
                      <SelectTrigger id="sender-parser">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {parsers.map((p) => (
                          <SelectItem key={p.key} value={p.key}>
                            {p.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <Button
                    type="submit"
                    disabled={addSenderMutation.isPending || !newSender.trim()}
                    className="rounded-lg"
                  >
                    <Plus className="me-2 h-4 w-4" />
                    {t('emailIngestion.addSender')}
                  </Button>
                </form>
              )}

              {sendersLoading ? (
                <Skeleton className="h-28 w-full" />
              ) : senders.length === 0 ? (
                <p className="text-sm text-muted-foreground py-6 text-center">
                  {t('emailIngestion.noSenders')}
                </p>
              ) : (
                <div className="w-full overflow-x-auto">
                <Table className="min-w-[540px]">
                  <TableHeader>
                    <TableRow>
                      <TableHead>{t('emailIngestion.senderAddressLabel')}</TableHead>
                      <TableHead>{t('emailIngestion.parserLabel')}</TableHead>
                      <TableHead>{t('emailIngestion.activeLabel')}</TableHead>
                      <TableHead className="text-end">{t('emailIngestion.actionsLabel')}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {senders.map((sender) => (
                      <TableRow key={sender.id}>
                        <TableCell className="font-medium">{sender.sender_address}</TableCell>
                        <TableCell>
                          <Select
                            value={sender.parser_key}
                            onValueChange={(val) =>
                              updateSenderParserMutation.mutate({ id: sender.id, parser_key: val })
                            }
                            disabled={!canWrite}
                          >
                            <SelectTrigger className="w-[180px]" aria-label={t('emailIngestion.parserLabel')}>
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              {parsers.map((p) => (
                                <SelectItem key={p.key} value={p.key}>
                                  {p.label}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                        </TableCell>
                        <TableCell>
                          <Switch
                            checked={sender.is_active}
                            disabled={!canWrite}
                            aria-label={t('emailIngestion.activeLabel')}
                            onCheckedChange={(checked) =>
                              toggleSenderMutation.mutate({ id: sender.id, is_active: checked })
                            }
                          />
                        </TableCell>
                        <TableCell className="text-end">
                          <Hint label={t('common.delete')}>
                            <Button
                              type="button"
                              variant="ghost"
                              size="icon"
                              aria-label={t('common.delete')}
                              disabled={!canWrite}
                              onClick={() => setDeleteTarget(sender)}
                            >
                              <Trash2 className="h-4 w-4 text-destructive" />
                            </Button>
                          </Hint>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Run History */}
        <TabsContent value="runs" className="min-w-0">
          <Card className="min-w-0">
            <CardHeader>
              <CardTitle className="text-base">{t('emailIngestion.runsTitle')}</CardTitle>
              <CardDescription>{t('emailIngestion.runsDescription')}</CardDescription>
            </CardHeader>
            <CardContent className="min-w-0">
              {runsLoading ? (
                <Skeleton className="h-32 w-full" />
              ) : runs.length === 0 ? (
                <p className="text-sm text-muted-foreground py-6 text-center">
                  {t('emailIngestion.noRuns')}
                </p>
              ) : (
                <div className="w-full overflow-x-auto">
                <Table className="min-w-[640px]">
                  <TableHeader>
                    <TableRow>
                      <TableHead>{t('emailIngestion.startedAt')}</TableHead>
                      <TableHead>{t('emailIngestion.triggerLabel')}</TableHead>
                      <TableHead>{t('emailIngestion.statusLabel')}</TableHead>
                      <TableHead className="text-end">{t('emailIngestion.checkedLabel')}</TableHead>
                      <TableHead className="text-end">{t('emailIngestion.addedLabel')}</TableHead>
                      <TableHead className="text-end">{t('emailIngestion.quarantinedLabel')}</TableHead>
                      <TableHead className="text-end">{t('emailIngestion.logsLabel')}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {runs.map((run) => (
                      <TableRow key={run.id}>
                        <TableCell className="whitespace-nowrap">
                          {new Date(run.started_at).toLocaleString(locale)}
                        </TableCell>
                        <TableCell>{run.trigger}</TableCell>
                        <TableCell>
                          <Badge variant={runStatusVariant(run.status)}>{run.status}</Badge>
                        </TableCell>
                        <TableCell className="text-end tabular-nums">{run.emails_checked}</TableCell>
                        <TableCell className="text-end tabular-nums">{run.transactions_added}</TableCell>
                        <TableCell className="text-end tabular-nums">{run.unparsed_count}</TableCell>
                        <TableCell className="text-end">
                          <Hint label={t('emailIngestion.viewLogs')}>
                            <Button
                              type="button"
                              variant="ghost"
                              size="icon"
                              aria-label={t('emailIngestion.viewLogs')}
                              onClick={() => setLogsRun(run)}
                            >
                              <FileText className="h-4 w-4" />
                            </Button>
                          </Hint>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Quarantine / Review */}
        <TabsContent value="quarantine">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">{t('emailIngestion.quarantineTitle')}</CardTitle>
              <CardDescription>{t('emailIngestion.quarantineDescription')}</CardDescription>
            </CardHeader>
            <CardContent>
              {quarantineLoading ? (
                <Skeleton className="h-32 w-full" />
              ) : quarantine.length === 0 ? (
                <p className="text-sm text-muted-foreground py-6 text-center">
                  {t('emailIngestion.noQuarantine')}
                </p>
              ) : (
                <div className="w-full overflow-x-auto">
                <Table className="min-w-[540px]">
                  <TableHeader>
                    <TableRow>
                      <TableHead>{t('emailIngestion.senderAddressLabel')}</TableHead>
                      <TableHead>{t('emailIngestion.subjectLabel')}</TableHead>
                      <TableHead>{t('emailIngestion.reasonLabel')}</TableHead>
                      <TableHead className="text-end">{t('emailIngestion.actionsLabel')}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {quarantine.map((item) => (
                      <TableRow key={item.id}>
                        <TableCell className="font-medium">{item.sender ?? '—'}</TableCell>
                        <TableCell className="max-w-xs truncate">{item.subject ?? '—'}</TableCell>
                        <TableCell>
                          <Badge variant="secondary">{item.error_reason}</Badge>
                        </TableCell>
                        <TableCell className="text-end">
                          <div className="flex justify-end gap-1">
                            {item.email_url && (
                              <Hint label={t('emailIngestion.openInGmail')}>
                                <Button variant="ghost" size="icon" asChild>
                                  <a
                                    href={item.email_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    aria-label={t('emailIngestion.openInGmail')}
                                  >
                                    <ExternalLink className="h-4 w-4" />
                                  </a>
                                </Button>
                              </Hint>
                            )}
                            {canWrite && (
                              <Button
                                type="button"
                                size="sm"
                                variant="outline"
                                onClick={() => openResolveDialog(item)}
                                className="rounded-lg"
                              >
                                <CheckCircle2 className="me-1.5 h-3.5 w-3.5" />
                                {t('emailIngestion.resolve')}
                              </Button>
                            )}
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Delete sender dialog */}
      <DeleteConfirmationDialog
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        title={t('emailIngestion.deleteSenderTitle')}
        description={t('emailIngestion.deleteSenderDescription', {
          sender: deleteTarget?.sender_address ?? '',
        })}
        onConfirm={() => deleteTarget && deleteSenderMutation.mutate(deleteTarget.id)}
        isPending={deleteSenderMutation.isPending}
      />

      {/* Run logs dialog */}
      <Dialog open={!!logsRun} onOpenChange={(open) => !open && setLogsRun(null)}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>{t('emailIngestion.logsDialogTitle')}</DialogTitle>
            <DialogDescription>
              {logsRun ? `${logsRun.status} — ${new Date(logsRun.started_at).toLocaleString(locale)}` : ''}
            </DialogDescription>
          </DialogHeader>
          <div className="max-h-72 overflow-y-auto rounded-lg border bg-muted/40 p-3 font-mono text-xs space-y-1">
            {logsRun?.error_message && (
              <p className="text-destructive">{logsRun.error_message}</p>
            )}
            {logsRun?.logs && logsRun.logs.length > 0 ? (
              logsRun.logs.map((line, i) => <div key={i}>{line}</div>)
            ) : (
              <p className="text-muted-foreground">{t('emailIngestion.noLogs')}</p>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setLogsRun(null)} className="rounded-lg">
              {t('common.close')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Resolve quarantine dialog */}
      <Dialog open={!!resolveTarget} onOpenChange={(open) => !open && setResolveTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('emailIngestion.resolveTitle')}</DialogTitle>
            <DialogDescription>
              {resolveTarget?.sender} — {resolveTarget?.error_reason}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="res-desc">{t('transactions.description')}</Label>
              <Input
                id="res-desc"
                value={resDesc}
                onChange={(e) => setResDesc(e.target.value)}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="res-amount">{t('transactions.amount')}</Label>
                <Input
                  id="res-amount"
                  type="number"
                  step="0.01"
                  value={resAmount}
                  onChange={(e) => setResAmount(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="res-type">{t('transactions.type')}</Label>
                <Select value={resType} onValueChange={(v) => setResType(v as 'debit' | 'credit')}>
                  <SelectTrigger id="res-type">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="debit">{t('emailIngestion.typeDebit')}</SelectItem>
                    <SelectItem value="credit">{t('emailIngestion.typeCredit')}</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="res-account">{t('transactions.account')}</Label>
                <Select value={resAccountId} onValueChange={setResAccountId}>
                  <SelectTrigger id="res-account">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {activeAccounts.map((acc) => (
                      <SelectItem key={acc.id} value={acc.id}>
                        {acc.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="res-category">{t('transactions.category')}</Label>
                <CategorySelect
                  id="res-category"
                  value={resCategoryId}
                  onChange={setResCategoryId}
                  categories={categories}
                  groups={groups}
                  allowNone
                />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="res-date">{t('transactions.date')}</Label>
              <Input
                id="res-date"
                type="date"
                value={resDate}
                onChange={(e) => setResDate(e.target.value)}
              />
            </div>
            <div className="flex items-center justify-between rounded-lg border px-3 py-2">
              <Label htmlFor="res-remember">{t('emailIngestion.rememberSender')}</Label>
              <Switch
                id="res-remember"
                checked={resRemember}
                onCheckedChange={setResRemember}
              />
            </div>
          </div>
          <DialogFooter className="gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() =>
                resolveTarget && resolveMutation.mutate({ id: resolveTarget.id, action: 'ignore' })
              }
              disabled={resolveMutation.isPending}
              className="rounded-lg"
            >
              {t('emailIngestion.ignoreEmail')}
            </Button>
            <Button
              type="button"
              onClick={() =>
                resolveTarget &&
                resolveMutation.mutate({ id: resolveTarget.id, action: 'create_transaction' })
              }
              disabled={resolveMutation.isPending || !resDesc.trim() || !resAmount}
              className="rounded-lg"
            >
              {t('emailIngestion.createTransaction')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
