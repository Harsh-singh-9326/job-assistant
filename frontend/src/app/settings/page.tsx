'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { ShieldCheck, Save, CheckCircle2, ArrowRight } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import {
  PageContainer,
  PageHeader,
  Card,
  Button,
  Input,
  Label,
  Badge,
} from '@/components/ui';

export default function SettingsPage() {
  const [autoApplyEnabled, setAutoApplyEnabled] = useState(false);
  const [minScore, setMinScore] = useState(85);
  const [maxDaily, setMaxDaily] = useState(10);
  const [requireSalaryApproval, setRequireSalaryApproval] = useState(true);
  const [requireLegalApproval, setRequireLegalApproval] = useState(true);
  const [blacklist, setBlacklist] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api
      .getProfile()
      .then((res) => {
        const policy = res.approval_policy || {};
        setAutoApplyEnabled(policy.auto_apply_enabled ?? false);
        setMinScore(policy.auto_apply_min_score ?? 85);
        setMaxDaily(policy.max_daily_applications ?? 10);
        setRequireSalaryApproval(policy.require_salary_approval ?? true);
        setRequireLegalApproval(policy.require_legal_approval ?? true);
        setBlacklist((policy.blacklisted_companies || []).join(', '));
      })
      .catch(() => null);
  }, []);

  const handleSave = async () => {
    try {
      setSaving(true);
      await api.updateProfile({
        approval_policy: {
          auto_apply_enabled: autoApplyEnabled,
          auto_apply_min_score: Number(minScore),
          max_daily_applications: Number(maxDaily),
          require_salary_approval: requireSalaryApproval,
          require_legal_approval: requireLegalApproval,
          blacklisted_companies: blacklist
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean),
          allowed_sources: [
            'linkedin',
            'indeed',
            'naukri',
            'career_site',
            'wellfound',
          ],
        },
      });
      toast.success('Governance & automation settings saved');
    } catch (e: any) {
      toast.error('Failed to save settings', { description: e.message });
    } finally {
      setSaving(false);
    }
  };

  return (
    <PageContainer className="max-w-4xl">
      <PageHeader
        eyebrow="Governance"
        title="Policy & Automation Settings"
        description="Configure human-in-the-loop safety gates, match score thresholds, daily caps, and company exclusions."
        actions={
          <Button
            variant="primary"
            size="sm"
            onClick={handleSave}
            disabled={saving}
          >
            <Save className="h-3.5 w-3.5" />
            <span>{saving ? 'Saving…' : 'Save Settings'}</span>
          </Button>
        }
      />

      <div className="flex items-start gap-2.5 rounded-md border border-brand-200 bg-brand-50/60 p-3.5 text-xs text-brand-900">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
        <span>
          <strong>Human-in-the-Loop Guarantee:</strong> Applications with unverified
          legal declarations or salary commitments are always held for explicit review.
        </span>
      </div>

      <Card className="divide-y divide-line">
        {/* Automation Mode */}
        <div className="p-5 space-y-3">
          <div className="text-sm font-semibold text-ink">
            Application Automation Mode
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => setAutoApplyEnabled(false)}
              className={`rounded-md border p-4 text-left transition-colors ${
                !autoApplyEnabled
                  ? 'border-brand-600 bg-brand-50/50'
                  : 'border-line bg-surface hover:bg-surface-subtle/50'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-ink">
                  Mode A · Assisted Apply
                </span>
                {!autoApplyEnabled ? (
                  <CheckCircle2 className="h-4 w-4 text-brand-600" />
                ) : (
                  <Badge variant="neutral">Recommended</Badge>
                )}
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-ink-secondary">
                Prepares tailored resumes and screening answers, then pauses at the
                approval gate for 1-click sign-off.
              </p>
            </button>

            <button
              type="button"
              onClick={() => setAutoApplyEnabled(true)}
              className={`rounded-md border p-4 text-left transition-colors ${
                autoApplyEnabled
                  ? 'border-brand-600 bg-brand-50/50'
                  : 'border-line bg-surface hover:bg-surface-subtle/50'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-ink">
                  Mode B · Autonomous Auto Apply
                </span>
                {autoApplyEnabled && (
                  <CheckCircle2 className="h-4 w-4 text-brand-600" />
                )}
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-ink-secondary">
                Submits automatically only when match score exceeds your threshold and
                no sensitive declarations exist.
              </p>
            </button>
          </div>
        </div>

        {/* Threshold */}
        <div className="p-5 space-y-2.5">
          <div className="flex items-center justify-between">
            <Label htmlFor="min-score" className="mb-0 text-sm font-semibold text-ink">
              Minimum Match Score for Auto-Apply
            </Label>
            <Badge variant="brand" className="font-mono tabular-nums">
              {minScore}%
            </Badge>
          </div>
          <input
            id="min-score"
            type="range"
            min="60"
            max="95"
            step="1"
            value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value))}
            className="h-2 w-full cursor-pointer accent-brand-600"
          />
          <div className="flex justify-between font-mono text-[11px] text-ink-muted">
            <span>60% Potential</span>
            <span>75% Strong</span>
            <span>90%+ Excellent</span>
          </div>
        </div>

        {/* Review Flags */}
        <div className="p-5 space-y-3">
          <div className="text-sm font-semibold text-ink">
            Mandatory Human Review Gates
          </div>

          <label className="flex cursor-pointer items-center justify-between gap-4 rounded-md border border-line bg-surface-subtle/40 p-3.5">
            <div>
              <div className="text-xs font-semibold text-ink">
                Salary Commitments
              </div>
              <div className="text-xs text-ink-muted">
                Require manual confirmation whenever forms request numeric salary expectations.
              </div>
            </div>
            <input
              type="checkbox"
              checked={requireSalaryApproval}
              onChange={(e) => setRequireSalaryApproval(e.target.checked)}
              className="h-4 w-4 accent-brand-600"
            />
          </label>

          <label className="flex cursor-pointer items-center justify-between gap-4 rounded-md border border-line bg-surface-subtle/40 p-3.5">
            <div>
              <div className="text-xs font-semibold text-ink">
                Visa &amp; Legal Work Authorizations
              </div>
              <div className="text-xs text-ink-muted">
                Pause auto-apply if an ATS asks for immigration or legal sponsorship declarations.
              </div>
            </div>
            <input
              type="checkbox"
              checked={requireLegalApproval}
              onChange={(e) => setRequireLegalApproval(e.target.checked)}
              className="h-4 w-4 accent-brand-600"
            />
          </label>
        </div>

        {/* Daily Cap & Blacklist */}
        <div className="grid grid-cols-1 gap-4 p-5 sm:grid-cols-3">
          <div>
            <Label htmlFor="max-daily">Max Daily Applications</Label>
            <Input
              id="max-daily"
              type="number"
              min="1"
              max="50"
              value={maxDaily}
              onChange={(e) => setMaxDaily(Number(e.target.value))}
              className="font-mono"
            />
          </div>

          <div className="sm:col-span-2">
            <Label htmlFor="blacklist">Company Blacklist (comma-separated)</Label>
            <Input
              id="blacklist"
              type="text"
              placeholder="Current Employer, Revature, Unwanted Vendor Inc"
              value={blacklist}
              onChange={(e) => setBlacklist(e.target.value)}
            />
          </div>
        </div>

        {/* SMTP Shortcut */}
        <div className="flex flex-col gap-3 bg-surface-subtle/50 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="text-xs font-semibold text-ink">
              Email Outreach &amp; SMTP Verification
            </div>
            <p className="text-xs text-ink-muted">
              Configure Gmail App Password, test SMTP handshake, and verify deliverability.
            </p>
          </div>
          <Link
            href="/smtp"
            className="inline-flex h-8 items-center gap-1.5 rounded-md border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle transition-colors shrink-0"
          >
            <span>Configure SMTP</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </Card>
    </PageContainer>
  );
}
