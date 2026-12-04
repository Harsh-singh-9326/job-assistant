'use client';

import React, { useState, useEffect } from 'react';
import { toast } from 'sonner';
import {
  Mail,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Lock,
  Eye,
  EyeOff,
  Send,
  Sparkles,
  ExternalLink,
  ChevronRight,
  HelpCircle,
  Check,
  Server,
  Zap,
  Globe
} from 'lucide-react';
import { api, getUser } from '@/lib/api';

const PRESETS = [
  {
    id: 'gmail',
    name: 'Gmail / Google Workspace',
    host: 'smtp.gmail.com',
    port: 587,
    use_tls: true,
    use_ssl: false,
    badge: 'Popular',
    hint: 'Requires a 16-character Google App Password (not your normal password)'
  },
  {
    id: 'outlook',
    name: 'Microsoft Outlook / Office 365',
    host: 'smtp.office365.com',
    port: 587,
    use_tls: true,
    use_ssl: false,
    badge: '',
    hint: 'Requires modern auth or Microsoft App Password'
  },
  {
    id: 'zoho',
    name: 'Zoho Mail',
    host: 'smtp.zoho.com',
    port: 587,
    use_tls: true,
    use_ssl: false,
    badge: '',
    hint: 'Requires Zoho App Specific Password'
  },
  {
    id: 'custom',
    name: 'Custom SMTP Server',
    host: '',
    port: 587,
    use_tls: true,
    use_ssl: false,
    badge: 'Advanced',
    hint: 'AWS SES, SendGrid, Mailgun, or private corporate relays'
  }
];

export default function SMTPPage() {
  const [selectedPreset, setSelectedPreset] = useState('gmail');
  const [host, setHost] = useState('smtp.gmail.com');
  const [port, setPort] = useState(587);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [fromName, setFromName] = useState('');
  const [useTls, setUseTls] = useState(true);
  const [useSsl, setUseSsl] = useState(false);
  const [testRecipient, setTestRecipient] = useState('');

  const [showPassword, setShowPassword] = useState(false);
  const [loadingConfig, setLoadingConfig] = useState(true);
  const [verifying, setVerifying] = useState(false);
  const [saving, setSaving] = useState(false);

  const [verifyResult, setVerifyResult] = useState<{
    status: 'success' | 'error';
    message: string;
    details?: string;
    latency_ms?: number;
  } | null>(null);

  const [currentConfig, setCurrentConfig] = useState<any>(null);

  useEffect(() => {
    const user = getUser();
    if (user) {
      if (user.email && !username) setUsername(user.email);
      if (user.full_name && !fromName) setFromName(user.full_name);
      if (user.email && !testRecipient) setTestRecipient(user.email);
    }

    loadExistingConfig();
  }, []);

  const loadExistingConfig = async () => {
    try {
      setLoadingConfig(true);
      const res = await api.getSMTPConfig();
      setCurrentConfig(res);
      if (res && res.is_configured) {
        setHost(res.smtp_host || 'smtp.gmail.com');
        setPort(res.smtp_port || 587);
        setUsername(res.username || '');
        setFromName(res.from_name || '');
        setUseTls(res.use_tls ?? true);
        setUseSsl(res.use_ssl ?? false);
        setTestRecipient(res.username || '');
      }
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoadingConfig(false);
    }
  };

  const applyPreset = (preset: typeof PRESETS[0]) => {
    setSelectedPreset(preset.id);
    if (preset.id !== 'custom') {
      setHost(preset.host);
      setPort(preset.port);
      setUseTls(preset.use_tls);
      setUseSsl(preset.use_ssl);
    }
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setVerifyResult(null);

    if (!username.trim()) {
      setVerifyResult({ status: 'error', message: 'Please enter your email or username' });
      return;
    }
    if (!password.trim()) {
      setVerifyResult({ status: 'error', message: 'Please enter your 16-character App Password' });
      return;
    }

    try {
      setVerifying(true);
      const res = await api.verifySMTP({
        smtp_host: host.trim(),
        smtp_port: Number(port),
        username: username.trim(),
        password: password.trim(),
        from_name: fromName.trim(),
        use_tls: useTls,
        use_ssl: useSsl,
        test_recipient: testRecipient.trim() || username.trim()
      });

      if (res.status === 'success') {
        setVerifyResult({
          status: 'success',
          message: res.message,
          latency_ms: res.latency_ms
        });
        loadExistingConfig();
      } else {
        setVerifyResult({
          status: 'error',
          message: res.message || 'Verification failed',
          details: res.technical_details
        });
      }
    } catch (err: any) {
      setVerifyResult({
        status: 'error',
        message: err.message || 'Verification connection failed'
      });
    } finally {
      setVerifying(false);
    }
  };

  const handleSaveOnly = async () => {
    try {
      setSaving(true);
      await api.saveSMTPConfig({
        smtp_host: host.trim(),
        smtp_port: Number(port),
        username: username.trim(),
        password: password.trim(),
        from_name: fromName.trim(),
        use_tls: useTls,
        use_ssl: useSsl,
        is_enabled: true
      });
      toast.success('SMTP settings saved securely');
      loadExistingConfig();
    } catch (err: any) {
      toast.error('Failed to save SMTP settings', { description: err.message });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-5xl mx-auto w-full">
      {/* Header & Status */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
            <Mail className="w-6 h-6 text-blue-600" />
            <span>Email & SMTP Outreach Setup</span>
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 mt-1">
            Configure and verify your email account so AgentHunt AI can dispatch cold applications and recruiter outreach directly from your address.
          </p>
        </div>

        {/* Live Status Badge */}
        <div className="self-start sm:self-auto">
          {currentConfig?.verified ? (
            <div className="px-3.5 py-1.5 rounded-full bg-emerald-100 border border-emerald-300 text-emerald-800 text-xs font-bold flex items-center gap-2 shadow-sm">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse"></span>
              <span>SMTP Verified & Active</span>
            </div>
          ) : (
            <div className="px-3.5 py-1.5 rounded-full bg-slate-100 border border-slate-300 text-slate-600 text-xs font-semibold flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-amber-500"></span>
              <span>Verification Pending</span>
            </div>
          )}
        </div>
      </div>

      {/* Security Guarantee Banner */}
      <div className="p-4 bg-emerald-50/80 rounded-2xl border border-emerald-200 flex items-start gap-3 text-xs text-emerald-950">
        <ShieldCheck className="w-5 h-5 text-emerald-600 flex-shrink-0 mt-0.5" />
        <div>
          <span className="font-bold">Zero Plaintext Storage Guarantee: </span>
          Your email app password is never logged or shown to anyone. It is encrypted at rest using AES-256 and used exclusively for recruiter outreach actions authorized by you.
        </div>
      </div>

      {/* Step-by-Step Gmail Guide */}
      <div className="rounded-lg border border-sidebar-border bg-sidebar p-5 text-white shadow-card space-y-3.5">
        <div className="flex items-center gap-2 font-mono text-xs font-medium uppercase tracking-wider text-amber-400">
          <Sparkles className="h-3.5 w-3.5" />
          <span>How to Get Your Gmail App Password in 60 Seconds</span>
        </div>
        <p className="text-xs text-neutral-300 leading-relaxed">
          Google requires an <strong>App Password</strong> (a 16-letter passcode) when sending automated emails from third-party tools. Your normal Gmail password will not work.
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 pt-1 text-xs">
          <div className="p-3 bg-sidebar-surface rounded-md border border-sidebar-border">
            <span className="font-mono text-[11px] font-semibold text-amber-300 block mb-1">STEP 01</span>
            Go to your{' '}
            <a
              href="https://myaccount.google.com/security"
              target="_blank"
              rel="noreferrer"
              className="text-brand-200 underline font-medium inline-flex items-center gap-0.5"
            >
              Google Security Page <ExternalLink className="w-2.5 h-2.5" />
            </a>
          </div>

          <div className="p-3 bg-sidebar-surface rounded-md border border-sidebar-border">
            <span className="font-mono text-[11px] font-semibold text-amber-300 block mb-1">STEP 02</span>
            Ensure <strong>2-Step Verification</strong> is enabled on your account.
          </div>

          <div className="p-3 bg-sidebar-surface rounded-md border border-sidebar-border">
            <span className="font-mono text-[11px] font-semibold text-amber-300 block mb-1">STEP 03</span>
            Open{' '}
            <a
              href="https://myaccount.google.com/apppasswords"
              target="_blank"
              rel="noreferrer"
              className="text-blue-300 underline font-semibold inline-flex items-center gap-0.5"
            >
              App Passwords <ExternalLink className="w-2.5 h-2.5" />
            </a>{' '}
            and type &ldquo;AgentHunt&rdquo;.
          </div>

          <div className="p-3 bg-white/10 rounded-xl backdrop-blur-sm border border-white/10">
            <span className="font-bold text-amber-300 block mb-1">Step 4</span>
            Copy the 16-character code (e.g. <code className="text-amber-200 font-mono">abcd efgh ijkl mnop</code>) and paste it below.
          </div>
        </div>
      </div>

      {/* Preset Selector */}
      <div>
        <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
          Choose Your Email Provider
        </label>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          {PRESETS.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => applyPreset(p)}
              className={`p-3.5 rounded-2xl border text-left transition relative flex flex-col justify-between ${
                selectedPreset === p.id
                  ? 'border-blue-600 bg-blue-50/70 shadow-sm ring-2 ring-blue-500/20'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }`}
            >
              <div>
                <div className="flex items-center justify-between gap-1 mb-1">
                  <span className="font-bold text-xs sm:text-sm text-slate-900">{p.name}</span>
                  {p.badge && (
                    <span className="text-[10px] bg-blue-100 text-blue-800 font-bold px-1.5 py-0.5 rounded-full">
                      {p.badge}
                    </span>
                  )}
                </div>
                <p className="text-[11px] text-slate-500 leading-tight">{p.hint}</p>
              </div>
              {selectedPreset === p.id && (
                <div className="mt-2 text-[11px] font-bold text-blue-600 flex items-center gap-1">
                  <Check className="w-3.5 h-3.5" /> Selected
                </div>
              )}
            </button>
          ))}
        </div>
      </div>

      {/* Main Verification Form */}
      <div className="bg-white p-5 sm:p-7 rounded-3xl border border-slate-200 shadow-sm space-y-5">
        <div className="border-b border-slate-100 pb-3 flex items-center justify-between">
          <h2 className="font-bold text-base text-slate-900 flex items-center gap-2">
            <Server className="w-4 h-4 text-slate-500" />
            <span>Connection Credentials</span>
          </h2>
          {currentConfig?.masked_password && (
            <span className="text-[11px] text-slate-500">
              Active Password: <strong className="font-mono text-slate-800">{currentConfig.masked_password}</strong>
            </span>
          )}
        </div>

        {/* Live Feedback Alert */}
        {verifyResult && (
          <div
            className={`p-4 rounded-2xl border text-xs leading-relaxed animate-in fade-in duration-200 ${
              verifyResult.status === 'success'
                ? 'bg-emerald-50 border-emerald-300 text-emerald-950'
                : 'bg-rose-50 border-rose-300 text-rose-950'
            }`}
          >
            <div className="flex items-start gap-2.5">
              {verifyResult.status === 'success' ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0 mt-0.5" />
              ) : (
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0 mt-0.5" />
              )}
              <div>
                <p className="font-bold text-sm">
                  {verifyResult.status === 'success' ? 'Verification Successful!' : 'Verification Failed'}
                </p>
                <p className="mt-1">{verifyResult.message}</p>
                {verifyResult.latency_ms && (
                  <p className="text-[11px] text-emerald-700 mt-1 font-semibold">
                    Response time: {verifyResult.latency_ms} ms &bull; Real test message confirmed by server.
                  </p>
                )}
                {verifyResult.details && (
                  <p className="text-[11px] font-mono text-rose-800 mt-1 bg-white/60 p-2 rounded-lg">
                    {verifyResult.details}
                  </p>
                )}
              </div>
            </div>
          </div>
        )}

        <form onSubmit={handleVerify} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Sender Full Name
              </label>
              <input
                type="text"
                required
                value={fromName}
                onChange={(e) => setFromName(e.target.value)}
                placeholder="e.g. Shaikh Anis"
                className="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Your Email Address / Username
              </label>
              <input
                type="email"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="e.g. yourname@gmail.com"
                className="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                16-Character App Password
              </label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="e.g. abcd efgh ijkl mnop"
                  className="w-full pl-3.5 pr-10 py-2.5 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm text-slate-900 font-mono tracking-wider focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              <p className="text-[11px] text-slate-500 mt-1">
                Spaces are stripped automatically. Never enter your regular Google account password.
              </p>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                Send Test Verification Email To:
              </label>
              <input
                type="email"
                required
                value={testRecipient}
                onChange={(e) => setTestRecipient(e.target.value)}
                placeholder="your.email@gmail.com"
                className="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <p className="text-[11px] text-slate-500 mt-1">
                A verification test email will be sent here during the connection handshake.
              </p>
            </div>
          </div>

          {/* Advanced Server Details (Host, Port, TLS) */}
          <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200/80 space-y-3">
            <span className="text-xs font-bold text-slate-700 uppercase tracking-wider block">
              Server & Security Protocol
            </span>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  SMTP Host
                </label>
                <input
                  type="text"
                  required
                  value={host}
                  onChange={(e) => setHost(e.target.value)}
                  placeholder="smtp.gmail.com"
                  className="w-full px-3 py-2 bg-white border border-slate-300 rounded-xl text-xs font-mono text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  SMTP Port
                </label>
                <input
                  type="number"
                  required
                  value={port}
                  onChange={(e) => setPort(Number(e.target.value))}
                  placeholder="587"
                  className="w-full px-3 py-2 bg-white border border-slate-300 rounded-xl text-xs font-mono text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Encryption
                </label>
                <div className="flex items-center gap-3 pt-1 text-xs">
                  <label className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="radio"
                      name="sec"
                      checked={useTls}
                      onChange={() => { setUseTls(true); setUseSsl(false); setPort(587); }}
                      className="text-blue-600 focus:ring-blue-500"
                    />
                    <span>STARTTLS (587)</span>
                  </label>
                  <label className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="radio"
                      name="sec"
                      checked={useSsl}
                      onChange={() => { setUseSsl(true); setUseTls(false); setPort(465); }}
                      className="text-blue-600 focus:ring-blue-500"
                    />
                    <span>SSL (465)</span>
                  </label>
                </div>
              </div>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="pt-2 flex flex-col sm:flex-row items-center justify-end gap-3">
            <button
              type="button"
              onClick={handleSaveOnly}
              disabled={saving || verifying}
              className="w-full sm:w-auto px-5 py-2.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 font-semibold text-xs sm:text-sm transition disabled:opacity-50"
            >
              {saving ? 'Saving...' : 'Save Without Testing'}
            </button>

            <button
              type="submit"
              disabled={verifying || saving}
              className="w-full sm:w-auto px-6 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs sm:text-sm flex items-center justify-center gap-2 shadow-lg shadow-blue-600/25 active:scale-95 transition disabled:opacity-50"
            >
              <Zap className={`w-4 h-4 ${verifying ? 'animate-spin' : 'fill-current'}`} />
              <span>{verifying ? 'Connecting & Verifying Handshake...' : 'Verify & Send Test Email'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
