'use client';

import React, { useState, useEffect } from 'react';
import {
  Bot,
  Send,
  ShieldCheck,
  CheckCircle2,
  Copy,
  ExternalLink,
  RefreshCw,
  AlertTriangle,
  Mail,
  Zap,
  Lock,
  FileText
} from 'lucide-react';
import { api, getUser } from '@/lib/api';

export default function TelegramPage() {
  const [status, setStatus] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [generating, setGenerating] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);
  const [user, setUser] = useState<any>(null);

  useEffect(() => {
    setUser(getUser());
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
        connect_link: data.connect_link
      }));
    } catch (err: any) {
      alert('Error generating code: ' + err.message);
    } finally {
      setGenerating(false);
    }
  }

  async function handleDisconnect() {
    if (!confirm('Are you sure you want to disconnect this Telegram account?')) return;
    try {
      await api.disconnectTelegram();
      loadStatus();
    } catch (err: any) {
      alert('Error disconnecting: ' + err.message);
    }
  }

  function handleCopy(text: string) {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 pb-5">
        <div>
          <h1 className="text-2xl font-black text-slate-900 flex items-center gap-2.5">
            <div className="p-2 bg-blue-600 text-white rounded-xl shadow-md shadow-blue-500/20">
              <Bot className="w-6 h-6" />
            </div>
            <span>Telegram Bot Sync & Private Assistant</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Connect <code className="text-blue-600 font-bold">@JobApplyHashbot</code> to dispatch jobs, check 85% ATS score thresholds, and get email delivery reports.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {status?.is_linked ? (
            <span className="px-3 py-1.5 bg-emerald-100 text-emerald-800 text-xs font-bold rounded-xl flex items-center gap-1.5 border border-emerald-200">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" /> Connected
            </span>
          ) : (
            <span className="px-3 py-1.5 bg-amber-100 text-amber-800 text-xs font-bold rounded-xl flex items-center gap-1.5 border border-amber-200">
              <AlertTriangle className="w-4 h-4 text-amber-600" /> Not Connected
            </span>
          )}
        </div>
      </div>

      {/* Account Isolation Notice */}
      <div className="bg-gradient-to-r from-blue-50 to-indigo-50 border border-blue-200/80 rounded-2xl p-4 sm:p-5 flex items-start gap-3.5 text-xs text-slate-700">
        <Lock className="w-5 h-5 text-blue-600 flex-shrink-0 mt-0.5" />
        <div className="space-y-1">
          <h3 className="font-bold text-slate-900 text-sm">Strict Multi-Tenant User Isolation & Privacy</h3>
          <p className="leading-relaxed">
            Every Telegram message sent to <code className="text-blue-700 font-semibold">@JobApplyHashbot</code> is strictly isolated to your authenticated account (<strong>{user?.email || 'Logged In Candidate'}</strong>). If another candidate or phone uses the bot, their applications will <strong>never</strong> appear on your site. Applications and confirmation emails are dispatched strictly to your verified inbox.
          </p>
        </div>
      </div>

      {/* Main Connection Card */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-5 sm:p-6 shadow-sm space-y-6">
        <div className="flex items-center justify-between border-b border-slate-100 pb-4">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-800 flex items-center gap-2">
            <Zap className="w-4 h-4 text-blue-600" />
            <span>Connection Gateway</span>
          </h2>
          <span className="text-xs text-slate-400">Bot: @{status?.bot_username || 'JobApplyHashbot'}</span>
        </div>

        {status?.is_linked ? (
          <div className="space-y-4">
            <div className="p-4 bg-emerald-50 rounded-xl border border-emerald-200 text-xs text-emerald-900 flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0 mt-0.5" />
              <div>
                <p className="font-bold text-sm">Your Telegram Account is Active and Linked</p>
                <p className="mt-1 text-slate-600">
                  Telegram Chat ID: <code className="font-mono bg-white px-2 py-0.5 rounded border border-slate-200">{status.chat_id_masked}</code>
                </p>
                <p className="mt-2 text-slate-600">
                  Simply share any LinkedIn link, career portal JD, or email post directly to <a href={status.bot_url} target="_blank" rel="noopener noreferrer" className="text-blue-600 font-bold underline">@{status.bot_username}</a>. It will automatically calculate your ATS score, apply the 85% rule, and deliver confirmation emails to <strong>{user?.email}</strong>.
                </p>
              </div>
            </div>

            <div className="flex gap-3">
              <a
                href={status.bot_url}
                target="_blank"
                rel="noopener noreferrer"
                className="px-4 py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-bold text-xs rounded-xl shadow-sm flex items-center gap-2 transition"
              >
                <span>Open @{status.bot_username}</span>
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
              <button
                onClick={handleDisconnect}
                className="px-4 py-2.5 border border-red-200 text-red-600 hover:bg-red-50 font-bold text-xs rounded-xl transition"
              >
                Disconnect Telegram
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-1.5">
                <div className="w-6 h-6 rounded-full bg-blue-600 text-white font-bold flex items-center justify-center text-xs">1</div>
                <h4 className="font-bold text-slate-900">Generate Code</h4>
                <p className="text-slate-500">Click below to generate a unique 6-digit connect code tied to your profile.</p>
              </div>

              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-1.5">
                <div className="w-6 h-6 rounded-full bg-blue-600 text-white font-bold flex items-center justify-center text-xs">2</div>
                <h4 className="font-bold text-slate-900">Message the Bot</h4>
                <p className="text-slate-500">Open <code className="text-blue-600 font-semibold">@JobApplyHashbot</code> on Telegram and send <code>/link &lt;CODE&gt;</code>.</p>
              </div>

              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-1.5">
                <div className="w-6 h-6 rounded-full bg-blue-600 text-white font-bold flex items-center justify-center text-xs">3</div>
                <h4 className="font-bold text-slate-900">Instant Sync</h4>
                <p className="text-slate-500">Your chat is authenticated. Applied jobs appear here, and status emails are sent to your inbox.</p>
              </div>
            </div>

            {status?.verify_code ? (
              <div className="p-5 bg-blue-50/70 border border-blue-200 rounded-2xl text-center space-y-3">
                <span className="text-xs font-bold uppercase tracking-wider text-blue-700">Your Secure 6-Digit Connect Code:</span>
                <div className="text-3xl font-black font-mono tracking-widest text-blue-900 select-all">
                  {status.verify_code}
                </div>
                <div className="flex flex-wrap items-center justify-center gap-2.5 pt-2">
                  <button
                    onClick={() => handleCopy(`/link ${status.verify_code}`)}
                    className="px-3.5 py-2 bg-white border border-blue-200 hover:border-blue-400 text-blue-700 text-xs font-bold rounded-xl flex items-center gap-1.5 shadow-sm transition"
                  >
                    <Copy className="w-3.5 h-3.5" />
                    <span>{copied ? 'Copied to Clipboard!' : 'Copy /link Code'}</span>
                  </button>

                  <a
                    href={status.connect_link}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-xl flex items-center gap-1.5 shadow-md shadow-blue-500/20 transition"
                  >
                    <span>Open in Telegram Directly</span>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                </div>
                <p className="text-[11px] text-slate-500 pt-1">
                  Once linked, the code expires and your chat is permanently registered to your email.
                </p>
              </div>
            ) : (
              <div className="text-center py-4">
                <button
                  onClick={handleGenerateCode}
                  disabled={generating}
                  className="px-6 py-3 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-bold text-xs rounded-xl shadow-md shadow-blue-500/20 transition flex items-center gap-2 mx-auto"
                >
                  <RefreshCw className={`w-4 h-4 ${generating ? 'animate-spin' : ''}`} />
                  <span>{generating ? 'Generating Code...' : 'Generate Telegram Connect Code'}</span>
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Features Overview */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-2">
          <div className="w-8 h-8 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center font-bold">
            <CheckCircle2 className="w-5 h-5" />
          </div>
          <h4 className="font-bold text-slate-900 text-xs">85% ATS Score Guard</h4>
          <p className="text-[11px] text-slate-500 leading-relaxed">
            Automatically calculates ATS alignment for every job. If score &lt; 85%, generates an AI-Tailored ATS resume; if &ge; 85%, attaches your verified original resume.
          </p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-2">
          <div className="w-8 h-8 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center font-bold">
            <Mail className="w-5 h-5" />
          </div>
          <h4 className="font-bold text-slate-900 text-xs">Email Reports & Who You Applied</h4>
          <p className="text-[11px] text-slate-500 leading-relaxed">
            Every submission triggers a clean status email to your inbox showing exactly who was applied to, recruiter email, match score, and dispatched resume copy.
          </p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-2">
          <div className="w-8 h-8 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center font-bold">
            <Send className="w-5 h-5" />
          </div>
          <h4 className="font-bold text-slate-900 text-xs">1-Click SMTP Dispatch</h4>
          <p className="text-[11px] text-slate-500 leading-relaxed">
            Tap &ldquo;Dispatch via SMTP&rdquo; inside Telegram to send the professional pitch with resume PDF attached using your configured verified SMTP handshake.
          </p>
        </div>
      </div>
    </div>
  );
}
