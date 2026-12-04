'use client';

import React, { useState, useEffect } from 'react';
import {
  Send,
  CheckCircle2,
  Copy,
  ExternalLink,
  RefreshCw,
  AlertTriangle,
  Mail,
  Lock,
} from 'lucide-react';
import { toast } from 'sonner';
import { api, getUser } from '@/lib/api';
import {
  PageContainer,
  PageHeader,
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui';

export default function TelegramPage() {
  const [status, setStatus] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [generating, setGenerating] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);
  const [user, setUser] = useState<any>(null);
  const [confirmDisconnect, setConfirmDisconnect] = useState(false);

  useEffect(() => {
    setUser(getUser());
    api.getMe().then((u) => {
      if (u) setUser(u);
    }).catch(() => {});
    loadStatus();
  }, []);

  async function loadStatus() {
    try {
      setLoading(true);
      const data = await api.getTelegramStatus();
      setStatus(data);
    } catch (err: any) {
      console.error('Failed to load Telegram status:', err);
    } finally {
      setLoading(false);
    }
  }

  async function handleGenerateCode() {
    try {
      setGenerating(true);
      const data = await api.generateTelegramCode();
      setStatus((prev: any) => ({
        ...prev,
        verify_code: data.verify_code,
        connect_link: data.connect_link,
      }));
      toast.success('Connect code generated');
    } catch (err: any) {
      toast.error('Failed to generate code', { description: err.message });
    } finally {
      setGenerating(false);
    }
  }

  async function handleDisconnect() {
    try {
      await api.disconnectTelegram();
      setConfirmDisconnect(false);
      toast.success('Telegram account disconnected');
      loadStatus();
    } catch (err: any) {
      toast.error('Failed to disconnect', { description: err.message });
    }
  }

  function handleCopy(text: string) {
    navigator.clipboard.writeText(text);
    setCopied(true);
    toast.success('Copied /link command');
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <PageContainer className="max-w-4xl">
      <PageHeader
        eyebrow="Mobile Companion"
        title="Telegram Bot Sync"
        description="Connect @JobApplyHashbot to share job links from mobile, run 85% ATS checks, and receive application reports."
        actions={
          status?.is_linked ? (
            <Badge variant="success">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Connected
            </Badge>
          ) : (
            <Badge variant="warning">
              <AlertTriangle className="h-3.5 w-3.5" />
              Not Connected
            </Badge>
          )
        }
      />

      <div className="flex items-start gap-2.5 rounded-md border border-line bg-surface-subtle/60 p-4 text-xs text-ink-secondary">
        <Lock className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
        <div>
          <strong className="text-ink">Multi-Tenant Isolation:</strong> Messages sent to{' '}
          <code className="font-mono text-ink">@JobApplyHashbot</code> are strictly scoped to{' '}
          <strong className="text-ink">{user?.email || 'your account'}</strong>.
        </div>
      </div>

      <Card>
        <CardHeader className="flex-row items-center justify-between py-3.5">
          <CardTitle>Connection Gateway</CardTitle>
          <span className="font-mono text-xs text-ink-muted">
            @{status?.bot_username || 'JobApplyHashbot'}
          </span>
        </CardHeader>

        <CardContent className="space-y-5">
          {loading ? (
            <div className="py-8 text-center text-xs text-ink-muted">
              Checking bot status…
            </div>
          ) : status?.is_linked ? (
            <div className="space-y-4">
              <div className="flex items-start gap-3 rounded-md border border-emerald-200 bg-emerald-50/70 p-4 text-xs text-emerald-900">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
                <div className="space-y-1.5">
                  <div className="font-semibold text-sm">
                    Telegram Account Linked
                  </div>
                  <div>
                    Chat ID:{' '}
                    <code className="rounded border border-emerald-200 bg-surface px-1.5 py-0.5 font-mono text-ink">
                      {status.chat_id_masked}
                    </code>
                  </div>
                  <p className="text-emerald-900/80">
                    Share any LinkedIn post, job URL, or recruiter email to{' '}
                    <a
                      href={status.bot_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-semibold underline"
                    >
                      @{status.bot_username}
                    </a>{' '}
                    for automated ATS checks and dispatch.
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <a
                  href={status.bot_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex h-9 items-center gap-1.5 rounded-md bg-brand-600 px-3.5 text-xs font-medium text-white hover:bg-brand-700 transition-colors"
                >
                  <span>Open @{status.bot_username}</span>
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
                <Button
                  variant="danger-outline"
                  size="md"
                  onClick={() => setConfirmDisconnect(true)}
                >
                  Disconnect
                </Button>
              </div>
            </div>
          ) : (
            <div className="space-y-5">
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
                {[
                  {
                    step: '01',
                    title: 'Generate Code',
                    desc: 'Create a 6-digit pairing code tied to your profile.',
                  },
                  {
                    step: '02',
                    title: 'Message the Bot',
                    desc: 'Open @JobApplyHashbot and send /link <CODE>.',
                  },
                  {
                    step: '03',
                    title: 'Instant Sync',
                    desc: 'Shared jobs and status confirmations sync automatically.',
                  },
                ].map((s) => (
                  <div
                    key={s.step}
                    className="rounded-md border border-line bg-surface-subtle/50 p-3.5 space-y-1"
                  >
                    <div className="font-mono text-[11px] font-semibold text-brand-600">
                      STEP {s.step}
                    </div>
                    <div className="font-semibold text-ink">{s.title}</div>
                    <p className="text-ink-muted">{s.desc}</p>
                  </div>
                ))}
              </div>

              {status?.verify_code ? (
                <div className="rounded-md border border-brand-200 bg-brand-50/50 p-5 text-center space-y-3">
                  <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-brand-700">
                    6-Digit Connect Code
                  </div>
                  <div className="select-all font-mono text-3xl font-semibold tracking-widest text-ink">
                    {status.verify_code}
                  </div>
                  <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleCopy(`/link ${status.verify_code}`)}
                    >
                      <Copy className="h-3.5 w-3.5" />
                      <span>{copied ? 'Copied' : 'Copy /link Command'}</span>
                    </Button>
                    <a
                      href={status.connect_link}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex h-8 items-center gap-1.5 rounded-md bg-brand-600 px-3 text-xs font-medium text-white hover:bg-brand-700 transition-colors"
                    >
                      <span>Open in Telegram</span>
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  </div>
                </div>
              ) : (
                <div className="py-2 text-center">
                  <Button
                    variant="primary"
                    size="md"
                    onClick={handleGenerateCode}
                    disabled={generating}
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${generating ? 'animate-spin' : ''}`}
                    />
                    <span>
                      {generating ? 'Generating…' : 'Generate Connect Code'}
                    </span>
                  </Button>
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3 text-xs">
        {[
          {
            icon: CheckCircle2,
            title: '85% ATS Score Guard',
            desc: 'Scores every shared job automatically and chooses original vs. tailored ATS resume.',
          },
          {
            icon: Mail,
            title: 'Inbox Delivery Reports',
            desc: 'Every submission emails a summary with company, recruiter, score, and attached CV.',
          },
          {
            icon: Send,
            title: '1-Click SMTP Dispatch',
            desc: 'Send cold pitches with tailored PDFs directly from Telegram using verified SMTP.',
          },
        ].map((f, i) => {
          const Icon = f.icon;
          return (
            <Card key={i} className="p-4 space-y-2">
              <Icon className="h-4 w-4 text-brand-600" />
              <div className="font-semibold text-ink">{f.title}</div>
              <p className="leading-relaxed text-ink-secondary">{f.desc}</p>
            </Card>
          );
        })}
      </div>

      <Dialog open={confirmDisconnect} onOpenChange={setConfirmDisconnect}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>Disconnect Telegram?</DialogTitle>
            <DialogDescription>
              You can re-link your Telegram chat at any time with a new 6-digit code.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setConfirmDisconnect(false)}
            >
              Cancel
            </Button>
            <Button variant="danger" size="sm" onClick={handleDisconnect}>
              Disconnect
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </PageContainer>
  );
}
