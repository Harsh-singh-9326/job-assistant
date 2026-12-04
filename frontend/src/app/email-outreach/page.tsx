'use client';

import React, { useEffect, useState } from 'react';
import { Mail, Copy, ExternalLink, RotateCw, CheckCircle2 } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import {
  PageContainer,
  PageHeader,
  Card,
  Badge,
  Button,
  EmptyState,
  Skeleton,
} from '@/components/ui';

export default function EmailOutreachPage() {
  const [messages, setMessages] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const loadMessages = async () => {
    try {
      setLoading(true);
      const res = await api.getOutreachMessages('email');
      setMessages(res.items || []);
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMessages();
  }, []);

  const handleSend = async (id: string) => {
    try {
      await api.handleOutreachAction(id, 'send');
      toast.success('Email marked as dispatched');
      loadMessages();
    } catch (e: any) {
      toast.error('Action failed', { description: e.message });
    }
  };

  return (
    <PageContainer>
      <PageHeader
        eyebrow="Outreach"
        title="Email Outreach"
        description="Personalized cold emails and application follow-ups addressed to verified recruiters and hiring managers."
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={loadMessages}
            disabled={loading}
          >
            <RotateCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </Button>
        }
      />

      {loading && messages.length === 0 ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-40 w-full" />
          ))}
        </div>
      ) : messages.length === 0 ? (
        <EmptyState
          icon={<Mail className="h-5 w-5" />}
          title="No email drafts yet"
          description="Find recruiters on job cards or in Founders & Recruiters to draft personalized messages."
        />
      ) : (
        <div className="space-y-4">
          {messages.map((msg) => (
            <Card key={msg.id} className="p-5 space-y-3.5">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold text-ink">
                      {msg.subject}
                    </h3>
                    <Badge
                      variant={msg.status === 'sent' ? 'success' : 'brand'}
                      className="uppercase font-mono text-[10px]"
                    >
                      {msg.status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-ink-secondary">
                    To: <strong className="text-ink">{msg.recruiter?.full_name}</strong>{' '}
                    ({msg.recruiter?.email || 'Public contact'}) ·{' '}
                    {msg.recruiter?.company_name}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {msg.recruiter?.email && (
                    <a
                      href={`https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(
                        msg.recruiter.email
                      )}&su=${encodeURIComponent(msg.subject)}&body=${encodeURIComponent(
                        msg.body
                      )}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex h-8 items-center gap-1.5 rounded-md border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle transition-colors"
                    >
                      <ExternalLink className="h-3.5 w-3.5" />
                      <span>Open in Gmail</span>
                    </a>
                  )}

                  {msg.recruiter?.email && (
                    <a
                      href={`mailto:${encodeURIComponent(
                        msg.recruiter.email
                      )}?subject=${encodeURIComponent(
                        msg.subject
                      )}&body=${encodeURIComponent(msg.body)}`}
                      className="inline-flex h-8 items-center gap-1.5 rounded-md border border-line bg-surface px-3 text-xs font-medium text-ink-secondary hover:bg-surface-subtle hover:text-ink transition-colors"
                    >
                      <Mail className="h-3.5 w-3.5" />
                      <span>Mail Client</span>
                    </a>
                  )}

                  {msg.status === 'drafted' && (
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => handleSend(msg.id)}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Mark Sent</span>
                    </Button>
                  )}
                </div>
              </div>

              <div className="whitespace-pre-line rounded-md border border-line bg-surface-subtle/50 p-3.5 text-xs leading-relaxed text-ink-secondary">
                {msg.body}
              </div>

              <div className="flex items-center justify-between text-xs text-ink-muted">
                <span className="font-mono text-[11px]">
                  Created {new Date(msg.created_at).toLocaleDateString()}
                </span>
                <Button
                  variant="ghost"
                  size="xs"
                  onClick={() => {
                    navigator.clipboard.writeText(msg.body);
                    toast.success('Copied message body');
                  }}
                >
                  <Copy className="h-3 w-3" />
                  <span>Copy</span>
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </PageContainer>
  );
}
