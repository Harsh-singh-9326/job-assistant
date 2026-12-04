'use client';

import React, { useEffect, useState } from 'react';
import { ShieldCheck, CheckCircle2, Lock } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import {
  PageContainer,
  PageHeader,
  Card,
  Badge,
  Button,
  Input,
} from '@/components/ui';

const PROVIDERS = [
  {
    id: 'jsearch',
    title: 'RapidAPI JSearch (LinkedIn + Naukri + Indeed)',
    desc: 'Recommended ban-safe aggregator: fetches live LinkedIn, Naukri, Indeed, and Glassdoor jobs for your chosen fields in one API without touching personal cookies.',
    placeholder: 'rapidapi_key_********************************',
  },
  {
    id: 'serpapi',
    title: 'SerpAPI Google Jobs',
    desc: 'Alternative ban-safe aggregator indexing LinkedIn, Naukri, Foundit, and company career boards via Google Jobs.',
    placeholder: 'serpapi_key_********************************',
  },
  {
    id: 'apify',
    title: 'Apify Cookie-less Actors (LinkedIn, Naukri, Indeed)',
    desc: 'Runs cloud scraping actors with managed proxies — never uses your personal account credentials.',
    placeholder: 'apify_api_********************************',
  },
  {
    id: 'openai',
    title: 'OpenAI API (GPT-4o / GPT-4o-mini)',
    desc: 'Powers ATS keyword extraction, resume tailoring, and compatibility scoring.',
    placeholder: 'sk-proj-********************************',
  },
  {
    id: 'anthropic',
    title: 'Anthropic Claude API',
    desc: 'Optional LLM provider for cover letter drafting and recruiter outreach.',
    placeholder: 'sk-ant-********************************',
  },
  {
    id: 'gmail',
    title: 'Gmail / SMTP Outreach',
    desc: 'Enables approved cold email and follow-up dispatching directly from your inbox.',
    placeholder: 'smtp_app_password or OAuth token',
  },
  {
    id: 'linkedin',
    title: 'LinkedIn Assisted Integration',
    desc: 'Supports Easy Apply screening synthesis and connection note drafting.',
    placeholder: 'li_at cookie or OAuth token',
  },
];

export default function IntegrationsPage() {
  const [integrations, setIntegrations] = useState<any[]>([]);
  const [tokens, setTokens] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState<string | null>(null);

  const loadIntegrations = async () => {
    try {
      const res = await api.getIntegrations();
      setIntegrations(res);
    } catch (e: any) {
      console.error(e);
    }
  };

  useEffect(() => {
    loadIntegrations();
  }, []);

  const handleSave = async (provider: string) => {
    const val = tokens[provider];
    if (!val) {
      toast.error('Enter an API token or key before saving');
      return;
    }
    try {
      setSaving(provider);
      await api.saveIntegration(provider, val);
      toast.success(`${provider.toUpperCase()} credentials encrypted & saved`);
      setTokens({ ...tokens, [provider]: '' });
      loadIntegrations();
    } catch (e: any) {
      toast.error('Failed to save credentials', { description: e.message });
    } finally {
      setSaving(null);
    }
  };

  return (
    <PageContainer className="max-w-5xl">
      <PageHeader
        eyebrow="System"
        title="Integrations & Credentials"
        description="Connect Apify actors, LLM providers, and outreach channels with encrypted-at-rest storage."
      />

      <div className="flex items-start gap-2.5 rounded-md border border-emerald-200 bg-emerald-50/70 p-3.5 text-xs text-emerald-900">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
        <span>
          <strong>Encrypted Storage:</strong> All keys are encrypted at rest with
          AES-GCM/Fernet. Raw secrets are never returned to the browser.
        </span>
      </div>

      <div className="space-y-3">
        {PROVIDERS.map((item) => {
          const cfg = integrations.find((i) => i.provider === item.id);
          const isConfigured = cfg?.is_configured;

          return (
            <Card key={item.id} className="p-5 space-y-3.5">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-semibold text-ink">{item.title}</h3>
                    {isConfigured ? (
                      <Badge variant="success">
                        <CheckCircle2 className="h-3 w-3" />
                        Connected
                      </Badge>
                    ) : (
                      <Badge variant="neutral">Not Configured</Badge>
                    )}
                  </div>
                  <p className="mt-0.5 text-xs text-ink-secondary">{item.desc}</p>
                </div>

                {cfg?.masked_token && (
                  <code className="shrink-0 rounded border border-line bg-surface-subtle px-2 py-1 font-mono text-xs text-ink-muted">
                    {cfg.masked_token}
                  </code>
                )}
              </div>

              <div className="flex flex-col gap-2 sm:flex-row">
                <Input
                  type="password"
                  placeholder={item.placeholder}
                  value={tokens[item.id] || ''}
                  onChange={(e) =>
                    setTokens({ ...tokens, [item.id]: e.target.value })
                  }
                  className="flex-1 font-mono text-xs"
                />
                <Button
                  variant="dark"
                  size="md"
                  onClick={() => handleSave(item.id)}
                  disabled={saving === item.id}
                >
                  <Lock className="h-3.5 w-3.5" />
                  <span>{saving === item.id ? 'Encrypting…' : 'Save & Encrypt'}</span>
                </Button>
              </div>
            </Card>
          );
        })}
      </div>
    </PageContainer>
  );
}
