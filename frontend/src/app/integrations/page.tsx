'use client';

import React, { useEffect, useState } from 'react';
import { Sliders, ShieldCheck, Key, CheckCircle2, Lock, Save } from 'lucide-react';
import { api } from '@/lib/api';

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
      alert('Please enter a valid API token or key');
      return;
    }
    try {
      setSaving(provider);
      await api.saveIntegration(provider, val);
      alert(`${provider.toUpperCase()} credentials encrypted and securely saved!`);
      setTokens({ ...tokens, [provider]: '' });
      loadIntegrations();
    } catch (e: any) {
      alert(`Error saving credentials: ${e.message}`);
    } finally {
      setSaving(null);
    }
  };

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-5xl mx-auto w-full">
      <div>
        <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
          <Sliders className="w-5 sm:w-6 h-5 sm:h-6 text-blue-600" />
          <span>Integrations & Credential Security</span>
        </h1>
        <p className="text-xs text-slate-500 mt-1">
          Connect your Apify actors, LLM models (OpenAI/Anthropic), and outreach accounts with AES-256 encrypted credential storage.
        </p>
      </div>

      <div className="p-4 bg-emerald-50 rounded-2xl border border-emerald-200/80 flex items-start gap-3 text-xs text-emerald-900">
        <ShieldCheck className="w-5 h-5 text-emerald-600 flex-shrink-0 mt-0.5" />
        <div>
          <span className="font-bold">Enterprise Encryption: </span>
          All private tokens and keys are encrypted at rest using AES-GCM/Fernet cryptography. Secrets are never transmitted in plain text to the browser.
        </div>
      </div>

      <div className="space-y-4">
        {[
          {
            id: 'apify',
            title: 'Apify Job Scraping Integration',
            desc: 'Automates job discovery across LinkedIn, Indeed, Naukri, and career pages using configured Apify actors.',
            placeholder: 'apify_api_********************************',
            docs: 'https://console.apify.com/account/integrations'
          },
          {
            id: 'openai',
            title: 'OpenAI API (GPT-4o / GPT-4o-mini)',
            desc: 'Powers ATS resume keyword extraction, anti-hallucination rewriting, and compatibility scoring.',
            placeholder: 'sk-proj-********************************',
            docs: 'https://platform.openai.com/api-keys'
          },
          {
            id: 'anthropic',
            title: 'Anthropic Claude API (Claude 3.5 Sonnet)',
            desc: 'Optional LLM engine for detailed cover letter drafting and personalized recruiter outreach.',
            placeholder: 'sk-ant-********************************',
            docs: 'https://console.anthropic.com/settings/keys'
          },
          {
            id: 'gmail',
            title: 'Gmail / SMTP Email Outreach',
            desc: 'Enables user-approved cold email and follow-up dispatching to recruiters directly from your inbox.',
            placeholder: 'smtp_app_password or OAuth token',
            docs: 'https://myaccount.google.com/apppasswords'
          },
          {
            id: 'linkedin',
            title: 'LinkedIn API & Assisted Integration',
            desc: 'Assists with LinkedIn Easy Apply question filling and connection request drafting.',
            placeholder: 'li_at cookie or OAuth token',
            docs: 'https://www.linkedin.com/developers'
          }
        ].map((item) => {
          const cfg = integrations.find(i => i.provider === item.id);
          const isConfigured = cfg?.is_configured;

          return (
            <div key={item.id} className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="font-bold text-sm text-slate-900">{item.title}</h3>
                    {isConfigured ? (
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 flex items-center gap-1">
                        <CheckCircle2 className="w-2.5 h-2.5" /> Connected
                      </span>
                    ) : (
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
                        Default / Unconfigured
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">{item.desc}</p>
                </div>
                {cfg?.masked_token && (
                  <span className="text-xs font-mono text-slate-400 bg-slate-50 px-2 py-1 rounded border border-slate-200">
                    {cfg.masked_token}
                  </span>
                )}
              </div>

              <div className="flex flex-col sm:flex-row gap-2 pt-2">
                <input
                  type="password"
                  placeholder={item.placeholder}
                  value={tokens[item.id] || ''}
                  onChange={(e) => setTokens({ ...tokens, [item.id]: e.target.value })}
                  className="flex-1 p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-mono"
                />
                <button
                  onClick={() => handleSave(item.id)}
                  disabled={saving === item.id}
                  className="px-4 py-2.5 rounded-xl bg-slate-900 text-white font-semibold text-xs hover:bg-slate-800 transition flex items-center justify-center gap-1.5 shadow-sm disabled:opacity-50"
                >
                  <Lock className="w-3.5 h-3.5" />
                  <span>{saving === item.id ? 'Encrypting...' : 'Save & Encrypt'}</span>
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
