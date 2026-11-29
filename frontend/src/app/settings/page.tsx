'use client';

import React, { useEffect, useState } from 'react';
import { Settings, ShieldCheck, Save, Sliders, CheckCircle2, AlertTriangle } from 'lucide-react';
import { api } from '@/lib/api';

export default function SettingsPage() {
  const [profile, setProfile] = useState<any>(null);
  const [autoApplyEnabled, setAutoApplyEnabled] = useState(false);
  const [minScore, setMinScore] = useState(85);
  const [maxDaily, setMaxDaily] = useState(10);
  const [requireSalaryApproval, setRequireSalaryApproval] = useState(true);
  const [requireLegalApproval, setRequireLegalApproval] = useState(true);
  const [blacklist, setBlacklist] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.getProfile().then(res => {
      setProfile(res);
      const policy = res.approval_policy || {};
      setAutoApplyEnabled(policy.auto_apply_enabled ?? false);
      setMinScore(policy.auto_apply_min_score ?? 85);
      setMaxDaily(policy.max_daily_applications ?? 10);
      setRequireSalaryApproval(policy.require_salary_approval ?? true);
      setRequireLegalApproval(policy.require_legal_approval ?? true);
      setBlacklist((policy.blacklisted_companies || []).join(', '));
    });
  }, []);

  const handleSave = async () => {
    try {
      setSaving(true);
      const policyData = {
        auto_apply_enabled: autoApplyEnabled,
        auto_apply_min_score: Number(minScore),
        max_daily_applications: Number(maxDaily),
        require_salary_approval: requireSalaryApproval,
        require_legal_approval: requireLegalApproval,
        blacklisted_companies: blacklist.split(',').map(s => s.trim()).filter(Boolean),
        allowed_sources: ["linkedin", "indeed", "naukri", "career_site", "wellfound"]
      };

      await api.updateProfile({
        approval_policy: policyData
      });
      alert('Approval policy and autonomous settings updated successfully!');
    } catch (e: any) {
      alert(`Save error: ${e.message}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-4xl mx-auto w-full">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
            <Settings className="w-5 sm:w-6 h-5 sm:h-6 text-slate-700" />
            <span>Governance & Policy Settings</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Configure safety gates, auto-apply thresholds, daily throttles, and sensitive question review rules.
          </p>
        </div>

        <button
          onClick={handleSave}
          disabled={saving}
          className="w-full sm:w-auto justify-center px-5 py-2.5 rounded-xl bg-blue-600 text-white font-bold text-xs hover:bg-blue-700 transition flex items-center gap-1.5 shadow-sm disabled:opacity-50"
        >
          <Save className="w-4 h-4" />
          <span>{saving ? 'Saving...' : 'Save Configuration'}</span>
        </button>
      </div>

      {/* Safety Policy Notice */}
      <div className="p-4 bg-blue-50 rounded-2xl border border-blue-200/80 flex items-start gap-3 text-xs text-blue-900">
        <ShieldCheck className="w-5 h-5 text-blue-600 flex-shrink-0 mt-0.5" />
        <div>
          <span className="font-bold">Human-in-the-Loop Principle: </span>
          The autonomous assistant never submits applications with unverified legal declarations or unconfirmed salary requirements.
        </div>
      </div>

      <div className="bg-white p-4 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-6 text-xs text-slate-700">
        {/* Mode Selector */}
        <div className="space-y-2">
          <label className="font-bold text-slate-900 text-sm block">Application Automation Mode</label>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div
              onClick={() => setAutoApplyEnabled(false)}
              className={`p-4 rounded-xl border-2 cursor-pointer transition flex flex-col justify-between ${
                !autoApplyEnabled ? 'border-blue-600 bg-blue-50/50' : 'border-slate-200 bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className="font-bold text-xs text-slate-900">Mode A: Assisted Apply (Recommended)</span>
                {!autoApplyEnabled && <CheckCircle2 className="w-4 h-4 text-blue-600" />}
              </div>
              <p className="text-[11px] text-slate-500 leading-normal">
                Prepares tailored resumes, drafts answers, and pauses at the approval gate for your 1-click confirmation before submitting.
              </p>
            </div>

            <div
              onClick={() => setAutoApplyEnabled(true)}
              className={`p-4 rounded-xl border-2 cursor-pointer transition flex flex-col justify-between ${
                autoApplyEnabled ? 'border-blue-600 bg-blue-50/50' : 'border-slate-200 bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className="font-bold text-xs text-slate-900">Mode B: Autonomous Auto Apply</span>
                {autoApplyEnabled && <CheckCircle2 className="w-4 h-4 text-blue-600" />}
              </div>
              <p className="text-[11px] text-slate-500 leading-normal">
                Automatically submits applications only when the match score exceeds your threshold and zero sensitive questions are present.
              </p>
            </div>
          </div>
        </div>

        {/* Minimum Compatibility Threshold */}
        <div className="pt-4 border-t border-slate-100 space-y-2">
          <div className="flex justify-between items-center">
            <label className="font-bold text-slate-900 text-xs">Minimum Match Score for Auto-Apply</label>
            <span className="font-mono font-bold text-blue-600 bg-blue-50 px-2 py-0.5 rounded text-xs">{minScore}%</span>
          </div>
          <input
            type="range"
            min="60"
            max="95"
            step="1"
            value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value))}
            className="w-full h-2 bg-slate-200 rounded-lg appearance-none cursor-pointer accent-blue-600"
          />
          <div className="flex justify-between text-[10px] text-slate-400">
            <span>60% (Potential Matches)</span>
            <span>75% (Strong Matches)</span>
            <span>90%+ (Only Excellent Matches)</span>
          </div>
        </div>

        {/* Strict Verification Switches */}
        <div className="pt-4 border-t border-slate-100 space-y-3">
          <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider">Mandatory Human Review Flags</h4>

          <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 bg-slate-50/50 cursor-pointer">
            <div>
              <span className="font-bold text-xs text-slate-800 block">Require Approval for Salary Commitments</span>
              <span className="text-[11px] text-slate-500">Always requires manual check when forms ask for specific numeric salary expectations.</span>
            </div>
            <input
              type="checkbox"
              checked={requireSalaryApproval}
              onChange={(e) => setRequireSalaryApproval(e.target.checked)}
              className="w-4 h-4 text-blue-600 rounded"
            />
          </label>

          <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 bg-slate-50/50 cursor-pointer">
            <div>
              <span className="font-bold text-xs text-slate-800 block">Require Approval for Visa & Legal Work Authorizations</span>
              <span className="text-[11px] text-slate-500">Halts auto-apply if the company ATS asks for immigration or legal sponsorship declarations.</span>
            </div>
            <input
              type="checkbox"
              checked={requireLegalApproval}
              onChange={(e) => setRequireLegalApproval(e.target.checked)}
              className="w-4 h-4 text-blue-600 rounded"
            />
          </label>
        </div>

        {/* Daily Quotas & Blacklist */}
        <div className="pt-4 border-t border-slate-100 space-y-3">
          <div>
            <label className="font-bold text-slate-900 text-xs block mb-1">Max Daily Applications Cap</label>
            <input
              type="number"
              min="1"
              max="50"
              value={maxDaily}
              onChange={(e) => setMaxDaily(Number(e.target.value))}
              className="w-32 p-2 bg-slate-50 border border-slate-200 rounded-xl text-xs font-semibold"
            />
          </div>

          <div>
            <label className="font-bold text-slate-900 text-xs block mb-1">Company Blacklist (Comma separated)</label>
            <input
              type="text"
              placeholder="e.g. Current Employer, Revature, Unwanted Vendor Inc"
              value={blacklist}
              onChange={(e) => setBlacklist(e.target.value)}
              className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs"
            />
          </div>
        </div>

        {/* Quick Link to SMTP & Email Verification */}
        <div className="pt-4 border-t border-slate-100 flex items-center justify-between p-3.5 bg-blue-50/70 rounded-2xl border border-blue-200">
          <div>
            <h4 className="text-xs font-bold text-blue-950">Email Outreach & SMTP Permissions</h4>
            <p className="text-[11px] text-blue-700">Setup Gmail App Password, verify SMTP handshake, and send live test emails.</p>
          </div>
          <a
            href="/smtp"
            className="px-3.5 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold transition flex items-center gap-1 shadow-sm"
          >
            <span>Verify SMTP &rarr;</span>
          </a>
        </div>
      </div>
    </div>
  );
}
