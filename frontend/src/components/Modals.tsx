'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  Sparkles,
  Download,
  Send,
  ExternalLink,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Mail,
  Linkedin,
  Copy,
  Check,
  FileText,
  Link2,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogBody,
  DialogFooter,
  Button,
  Badge,
  Input,
  Textarea,
  Label,
} from '@/components/ui';

// 1. Job Detail Modal
export function JobDetailModal({
  job,
  onClose,
  onPrepareApply,
}: {
  job: any;
  onClose: () => void;
  onPrepareApply: (job: any) => void;
}) {
  if (!job) return null;

  return (
    <Dialog open={Boolean(job)} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{job.title}</DialogTitle>
          <DialogDescription>
            {job.company_name} · {job.location || 'India / Remote'}
            {job.work_type ? ` · ${job.work_type}` : ''}
          </DialogDescription>
        </DialogHeader>

        <DialogBody className="space-y-5 text-sm text-ink-secondary">
          {job.recruiter_name && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line bg-surface-subtle px-3.5 py-2.5 text-xs">
              <div>
                <span className="font-medium text-ink-muted">Recruiter: </span>
                <span className="font-semibold text-ink">{job.recruiter_name}</span>
                {job.recruiter_email && (
                  <span className="ml-2 font-mono text-ink-secondary">
                    {job.recruiter_email}
                  </span>
                )}
              </div>
              <Badge variant="brand">Contact Found</Badge>
            </div>
          )}

          {job.required_skills?.length > 0 && (
            <div>
              <h4 className="mb-2 font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                Required Skills
              </h4>
              <div className="flex flex-wrap gap-1.5">
                {job.required_skills.map((s: string, idx: number) => (
                  <Badge key={idx} variant="outline">
                    {s}
                  </Badge>
                ))}
              </div>
            </div>
          )}

          <div>
            <h4 className="mb-2 font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
              Job Description
            </h4>
            <div className="max-h-72 overflow-y-auto whitespace-pre-line rounded-md border border-line bg-surface-subtle/60 p-4 text-xs leading-relaxed text-ink-secondary">
              {job.description_raw || job.description || 'No description provided.'}
            </div>
          </div>
        </DialogBody>

        <DialogFooter className="justify-between">
          <a
            href={
              job.application_url ||
              `https://www.google.com/search?q=${encodeURIComponent(
                `${job.company_name} ${job.title} career jobs apply`
              )}`
            }
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-600 hover:underline"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            <span>
              {job.application_url
                ? 'Open Official Listing'
                : 'Search Official Career Page'}
            </span>
          </a>

          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" size="sm" onClick={onClose}>
              Close
            </Button>
            {job.application_url?.startsWith('http') && (
              <Link href={`/career-apply?url=${encodeURIComponent(job.application_url)}`} onClick={onClose}>
                <Button variant="outline" size="sm">
                  <Link2 className="h-3.5 w-3.5" />
                  <span>Auto-Fill Career Form</span>
                </Button>
              </Link>
            )}
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                onClose();
                onPrepareApply(job);
              }}
            >
              <Send className="h-3.5 w-3.5" />
              <span>Prepare Application</span>
            </Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// 2. Application Preparation & Approval Modal
export function ApplicationModal({
  app,
  onClose,
  onRefresh,
}: {
  app: any;
  onClose: () => void;
  onRefresh: () => void;
}) {
  const [submitting, setSubmitting] = useState(false);
  const [answers, setAnswers] = useState<any[]>(app?.form_questions_answers || []);
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [selectedResumeType, setSelectedResumeType] = useState<'original' | 'tailored'>('tailored');
  const [atsData, setAtsData] = useState<any>(null);
  const [loadingAts, setLoadingAts] = useState<boolean>(true);

  useEffect(() => {
    let isMounted = true;
    async function evaluateATS() {
      if (!app?.job?.id) return;
      try {
        setLoadingAts(true);
        const res = await api.checkAtsScore({
          job_id: app.job.id,
          job_title: app.job.title,
          company_name: app.job.company_name,
          description: app.job.description_cleaned || app.job.description_raw,
        });
        if (isMounted) {
          setAtsData(res);
          setSelectedResumeType(res.needs_tailoring ? 'tailored' : 'original');
        }
      } catch (err) {
        console.error('ATS evaluation error:', err);
      } finally {
        if (isMounted) setLoadingAts(false);
      }
    }
    evaluateATS();
    return () => {
      isMounted = false;
    };
  }, [app?.job?.id]);

  if (!app) return null;

  const unansweredAlertCount = answers.filter((qa: any) => qa.is_unanswered_alert).length;

  const handleAnswerChange = (index: number, newAnswer: string) => {
    setAnswers((prev) =>
      prev.map((item, idx) =>
        idx === index
          ? { ...item, answer: newAnswer, is_unanswered_alert: false, verified: true }
          : item
      )
    );
  };

  const handleApprove = async () => {
    try {
      setSubmitting(true);
      await api.approveApplication(app.id, {
        form_questions_answers: answers,
        resume_type: selectedResumeType,
      });
      toast.success('Application authorized & submitted', {
        description: `Submitted using ${
          selectedResumeType === 'tailored' ? 'AI-Tailored ATS' : 'Original'
        } resume. Screening answers saved.`,
      });
      onRefresh();
      onClose();
    } catch (e: any) {
      toast.error('Submission failed', { description: e.message });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={Boolean(app)} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <div className="flex flex-wrap items-center gap-2">
            <DialogTitle>Application Review Gate</DialogTitle>
            <Badge variant="brand">
              {app.mode === 'auto' ? 'Auto Apply' : 'Assisted Apply'}
            </Badge>
            {unansweredAlertCount > 0 && (
              <Badge variant="warning">
                <AlertTriangle className="h-3 w-3" />
                {unansweredAlertCount} needs answer
              </Badge>
            )}
          </div>
          <DialogDescription>
            {app.job?.title} at {app.job?.company_name} ({app.portal_type})
          </DialogDescription>
        </DialogHeader>

        <DialogBody className="space-y-5 text-xs">
          {app.job?.application_url && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-emerald-200 bg-emerald-50/70 px-3.5 py-2">
              <span className="text-emerald-900 font-medium">
                Verified active listing
              </span>
              <div className="flex items-center gap-3">
                {app.job.application_url.startsWith('http') && (
                  <Link
                    href={`/career-apply?url=${encodeURIComponent(app.job.application_url)}`}
                    onClick={onClose}
                    className="inline-flex items-center gap-1 font-medium text-brand-700 hover:underline"
                  >
                    <Link2 className="h-3.5 w-3.5" />
                    <span>Auto-Fill Live Form</span>
                  </Link>
                )}
                <a
                  href={app.job.application_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-medium text-emerald-800 hover:underline"
                >
                  <span>Open Career Page</span>
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            </div>
          )}

          {/* Policy / Unanswered Banner */}
          {unansweredAlertCount > 0 ? (
            <div className="flex items-start gap-2.5 rounded-md border border-amber-200 bg-amber-50 p-3 text-amber-950">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <p className="leading-relaxed">
                <strong>Employer Screening Alert:</strong> Review or edit the{' '}
                {unansweredAlertCount} unanswered question(s) below. Approved answers are
                stored for future applications.
              </p>
            </div>
          ) : (
            <div className="flex items-start gap-2.5 rounded-md border border-line bg-surface-subtle p-3 text-ink-secondary">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
              <p className="leading-relaxed">
                All screening responses were synthesized from your verified profile and
                memory bank. Review before authorizing submission.
              </p>
            </div>
          )}

          {/* ATS Compliance Card */}
          <div className="rounded-md border border-line bg-surface p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
              <div className="flex items-center gap-3">
                <div
                  className={`flex h-9 w-12 items-center justify-center rounded-md border font-mono text-xs font-semibold tabular-nums ${
                    loadingAts
                      ? 'border-line bg-surface-subtle text-ink-muted'
                      : atsData?.needs_tailoring
                      ? 'border-amber-200 bg-amber-50 text-amber-800'
                      : 'border-emerald-200 bg-emerald-50 text-emerald-800'
                  }`}
                >
                  {loadingAts ? '…' : `${atsData?.ats_score}%`}
                </div>
                <div>
                  <div className="font-semibold text-ink">
                    ATS Compliance Score (85% Threshold)
                  </div>
                  <p className="text-ink-muted">
                    {loadingAts
                      ? 'Evaluating keyword alignment…'
                      : atsData?.recommendation}
                  </p>
                </div>
              </div>

              {!loadingAts && atsData && (
                <Badge variant={atsData.needs_tailoring ? 'warning' : 'success'}>
                  {atsData.needs_tailoring
                    ? 'Tailoring Recommended'
                    : 'Original Meets Threshold'}
                </Badge>
              )}
            </div>

            {!loadingAts && atsData && (
              <div className="space-y-2">
                {atsData.matched_keywords?.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-medium text-ink-muted">Matched:</span>
                    {atsData.matched_keywords.slice(0, 8).map((kw: string, i: number) => (
                      <Badge key={i} variant="success">
                        {kw}
                      </Badge>
                    ))}
                  </div>
                )}
                {atsData.missing_keywords?.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-medium text-ink-muted">Missing:</span>
                    {atsData.missing_keywords.slice(0, 6).map((kw: string, i: number) => (
                      <Badge key={i} variant="warning">
                        + {kw}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Resume Selection */}
          <div className="space-y-2">
            <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
              Resume Document
            </div>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <label
                className={`flex cursor-pointer items-start gap-2.5 rounded-md border p-3 transition-colors ${
                  selectedResumeType === 'original'
                    ? 'border-brand-600 bg-brand-50/50'
                    : 'border-line bg-surface hover:border-line-strong'
                }`}
              >
                <input
                  type="radio"
                  name="resume_choice"
                  checked={selectedResumeType === 'original'}
                  onChange={() => setSelectedResumeType('original')}
                  className="mt-0.5 accent-brand-600"
                />
                <div>
                  <div className="font-semibold text-ink">Original Master Resume</div>
                  <p className="mt-0.5 text-ink-muted">
                    Submit your base uploaded PDF without keyword adjustments.
                  </p>
                </div>
              </label>

              <label
                className={`flex cursor-pointer items-start gap-2.5 rounded-md border p-3 transition-colors ${
                  selectedResumeType === 'tailored'
                    ? 'border-emerald-600 bg-emerald-50/50'
                    : 'border-line bg-surface hover:border-line-strong'
                }`}
              >
                <input
                  type="radio"
                  name="resume_choice"
                  checked={selectedResumeType === 'tailored'}
                  onChange={() => setSelectedResumeType('tailored')}
                  className="mt-0.5 accent-emerald-700"
                />
                <div>
                  <div className="flex items-center gap-1.5 font-semibold text-ink">
                    <span>AI-Tailored ATS Resume</span>
                    <Badge variant="success">Recommended</Badge>
                  </div>
                  <p className="mt-0.5 text-ink-muted">
                    Aligned with role keywords while preserving verified experience.
                  </p>
                </div>
              </label>
            </div>
          </div>

          {/* Screening Q&A */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                Screening Questions ({answers.length})
              </span>
              <span className="text-[11px] text-ink-muted">Click any answer to edit</span>
            </div>

            {answers.map((qa: any, idx: number) => {
              const isAlert = Boolean(qa.is_unanswered_alert);
              const isEditing = editingIndex === idx;

              return (
                <div
                  key={idx}
                  className={`rounded-md border p-3 space-y-2 ${
                    isAlert
                      ? 'border-amber-300 bg-amber-50/50'
                      : 'border-line bg-surface-subtle/40'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium text-ink">{qa.question}</span>
                    <div className="flex items-center gap-1.5">
                      {isAlert ? (
                        <Badge variant="warning">Needs Answer</Badge>
                      ) : qa.source === 'learned_memory_bank' ? (
                        <Badge variant="brand">Memory Bank</Badge>
                      ) : qa.requires_approval ? (
                        <Badge variant="warning">Review</Badge>
                      ) : (
                        <Badge variant="success">Verified</Badge>
                      )}
                      <Button
                        variant="ghost"
                        size="xs"
                        onClick={() => setEditingIndex(isEditing ? null : idx)}
                      >
                        {isEditing ? 'Done' : 'Edit'}
                      </Button>
                    </div>
                  </div>

                  {isAlert && qa.alert_message && (
                    <p className="text-amber-800 italic">{qa.alert_message}</p>
                  )}

                  {isEditing ? (
                    <Textarea
                      rows={2}
                      value={qa.answer}
                      onChange={(e) => handleAnswerChange(idx, e.target.value)}
                      className="font-mono text-xs"
                    />
                  ) : (
                    <div
                      onClick={() => setEditingIndex(idx)}
                      className="cursor-pointer rounded border border-line bg-surface px-3 py-2 font-mono text-xs text-ink-secondary hover:border-line-strong"
                    >
                      {qa.answer}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {app.automation_log && app.automation_log.length > 0 && (
            <div className="space-y-1.5">
              <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                Execution Log
              </div>
              <div className="overflow-x-auto rounded-md bg-sidebar p-3 font-mono text-[11px] text-neutral-300 space-y-1">
                {app.automation_log.map((log: any, idx: number) => (
                  <div key={idx} className="flex gap-2 min-w-max">
                    <span className="text-neutral-500">{log.timestamp?.slice(11, 19)}</span>
                    <span className="text-emerald-400">[{log.action}]</span>
                    <span>{log.details}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </DialogBody>

        <DialogFooter className="justify-between">
          <span className="text-xs text-ink-muted">
            Status: <strong className="text-ink">{app.status}</strong>
          </span>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={onClose}>
              Close
            </Button>
            <Button
              variant="success"
              size="sm"
              onClick={handleApprove}
              disabled={submitting}
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              <span>{submitting ? 'Submitting…' : 'Authorize & Submit'}</span>
            </Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// 3. Recruiter Outreach Modal
export function RecruiterOutreachModal({
  recruiter,
  onClose,
  onRefresh,
}: {
  recruiter: any;
  onClose: () => void;
  onRefresh: () => void;
}) {
  const [channel, setChannel] = useState<
    'email' | 'linkedin_connection' | 'linkedin_message' | 'follow_up' | 'thank_you'
  >('email');
  const [draft, setDraft] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [copied, setCopied] = useState(false);

  if (!recruiter) return null;

  const handleGenerate = async () => {
    try {
      setLoading(true);
      const res = await api.draftOutreach(recruiter.id, channel);
      setDraft(res);
      toast.success('Draft generated');
    } catch (e: any) {
      toast.error('Drafting failed', { description: e.message });
    } finally {
      setLoading(false);
    }
  };

  const handleSend = async () => {
    if (!draft) return;
    try {
      setSending(true);
      await api.handleOutreachAction(draft.id, 'send');
      toast.success('Outreach approved and dispatched');
      onRefresh();
      onClose();
    } catch (e: any) {
      toast.error('Failed to send outreach', { description: e.message });
    } finally {
      setSending(false);
    }
  };

  const copyToClipboard = () => {
    if (draft?.body) {
      navigator.clipboard.writeText(draft.body);
      setCopied(true);
      toast.success('Copied to clipboard');
      setTimeout(() => setCopied(false), 1800);
    }
  };

  return (
    <Dialog open={Boolean(recruiter)} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Personalized Recruiter Outreach</DialogTitle>
          <DialogDescription>
            {recruiter.full_name} · {recruiter.title} at {recruiter.company_name}
          </DialogDescription>
        </DialogHeader>

        <DialogBody className="space-y-4 text-xs">
          <div>
            <Label>Outreach Channel</Label>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 md:grid-cols-3">
              {[
                { id: 'email', label: 'Email Outreach', icon: Mail },
                { id: 'linkedin_connection', label: 'LinkedIn Note (≤300)', icon: Linkedin },
                { id: 'linkedin_message', label: 'LinkedIn Message', icon: Linkedin },
                { id: 'follow_up', label: 'Follow-up Email', icon: Mail },
                { id: 'thank_you', label: 'Thank-You Note', icon: Mail },
              ].map((c) => {
                const Icon = c.icon;
                const active = channel === c.id;
                return (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => setChannel(c.id as any)}
                    className={`flex items-center gap-2 rounded-md border px-3 py-2 text-left font-medium transition-colors ${
                      active
                        ? 'border-brand-600 bg-brand-50 text-brand-800'
                        : 'border-line bg-surface text-ink-secondary hover:bg-surface-subtle hover:text-ink'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">{c.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex justify-end">
            <Button
              variant="primary"
              size="sm"
              onClick={handleGenerate}
              disabled={loading}
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>{loading ? 'Drafting…' : 'Generate Message'}</span>
            </Button>
          </div>

          {draft && (
            <div className="space-y-3 border-t border-line pt-4">
              <div>
                <Label htmlFor="outreach-subject">Subject</Label>
                <Input
                  id="outreach-subject"
                  type="text"
                  value={draft.subject || ''}
                  onChange={(e) => setDraft({ ...draft, subject: e.target.value })}
                />
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <Label htmlFor="outreach-body" className="mb-0">
                    Message Body
                  </Label>
                  <Button variant="ghost" size="xs" onClick={copyToClipboard}>
                    {copied ? (
                      <Check className="h-3 w-3 text-emerald-600" />
                    ) : (
                      <Copy className="h-3 w-3" />
                    )}
                    <span>{copied ? 'Copied' : 'Copy'}</span>
                  </Button>
                </div>
                <Textarea
                  id="outreach-body"
                  rows={7}
                  value={draft.body || ''}
                  onChange={(e) => setDraft({ ...draft, body: e.target.value })}
                />
              </div>
            </div>
          )}
        </DialogBody>

        <DialogFooter className="justify-between">
          <span className="text-xs text-ink-muted capitalize">
            Channel: <strong className="text-ink">{channel.replace(/_/g, ' ')}</strong>
          </span>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={onClose}>
              Close
            </Button>
            {draft && (
              <Button
                variant="primary"
                size="sm"
                onClick={handleSend}
                disabled={sending}
              >
                <Send className="h-3.5 w-3.5" />
                <span>{sending ? 'Sending…' : 'Approve & Send'}</span>
              </Button>
            )}
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// 4. ATS Resume & Cover Letter Modal
export function ResumeModal({
  resume,
  onClose,
}: {
  resume: any;
  onClose: () => void;
}) {
  const [activeTab, setActiveTab] = useState<'resume' | 'cover_letter'>('resume');

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className={resume ? 'max-w-3xl' : 'max-w-sm'}>
        {!resume ? (
          <DialogBody className="py-8 text-center space-y-3">
            <div className="mx-auto h-8 w-8 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
            <div className="text-sm font-semibold text-ink">
              Compiling ATS-Optimized Resume
            </div>
            <p className="text-xs text-ink-muted">
              Aligning verified experience with role keywords…
            </p>
          </DialogBody>
        ) : (
          <>
            <DialogHeader>
              <DialogTitle>{resume.title}</DialogTitle>
              <DialogDescription>
                Single-column ATS compliant · Verified genuine experience
              </DialogDescription>
            </DialogHeader>

            <div className="flex gap-4 border-b border-line px-6 pt-2 text-xs font-medium">
              <button
                type="button"
                onClick={() => setActiveTab('resume')}
                className={`border-b-2 pb-2.5 transition-colors ${
                  activeTab === 'resume'
                    ? 'border-brand-600 text-brand-600'
                    : 'border-transparent text-ink-muted hover:text-ink'
                }`}
              >
                ATS Resume Preview
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('cover_letter')}
                className={`border-b-2 pb-2.5 transition-colors ${
                  activeTab === 'cover_letter'
                    ? 'border-brand-600 text-brand-600'
                    : 'border-transparent text-ink-muted hover:text-ink'
                }`}
              >
                Tailored Cover Letter
              </button>
            </div>

            <DialogBody className="space-y-4 text-xs text-ink-secondary">
              {activeTab === 'resume' ? (
                <div className="space-y-4">
                  <div>
                    <h4 className="mb-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                      Targeted Summary
                    </h4>
                    <p className="rounded-md border border-line bg-surface-subtle/60 p-3.5 leading-relaxed text-ink">
                      {resume.targeted_summary}
                    </p>
                  </div>

                  {resume.highlighted_skills?.length > 0 && (
                    <div>
                      <h4 className="mb-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                        Highlighted Technical Skills
                      </h4>
                      <div className="space-y-1.5">
                        {resume.highlighted_skills.map((cat: any, idx: number) => (
                          <div
                            key={idx}
                            className="rounded-md border border-line bg-surface-subtle/40 px-3 py-2"
                          >
                            <span className="font-semibold text-ink">
                              {cat.category}:{' '}
                            </span>
                            <span>
                              {Array.isArray(cat.skills)
                                ? cat.skills.join(', ')
                                : cat.skills}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {resume.optimized_experience?.length > 0 && (
                    <div>
                      <h4 className="mb-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                        Optimized Experience
                      </h4>
                      <div className="space-y-3">
                        {resume.optimized_experience.map((exp: any, idx: number) => (
                          <div key={idx} className="rounded-md border border-line p-3.5">
                            <div className="font-semibold text-ink">
                              {exp.title} ·{' '}
                              <span className="text-brand-600">{exp.company}</span>{' '}
                              <span className="font-mono font-normal text-ink-muted">
                                ({exp.start_date} – {exp.end_date || 'Present'})
                              </span>
                            </div>
                            <ul className="mt-2 list-inside list-disc space-y-1 text-ink-secondary">
                              {exp.bullet_points?.map((bp: string, bpIdx: number) => (
                                <li key={bpIdx}>{bp}</li>
                              ))}
                            </ul>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div>
                  <h4 className="mb-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                    Customized Cover Letter
                  </h4>
                  <div className="whitespace-pre-line rounded-md border border-line bg-surface-subtle/50 p-4 text-sm leading-relaxed text-ink">
                    {resume.cover_letter_text}
                  </div>
                </div>
              )}
            </DialogBody>

            <DialogFooter className="justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs text-ink-muted">
                <FileText className="h-3.5 w-3.5" />
                Single-Column ATS Standard
              </span>
              <div className="flex items-center gap-2">
                <a
                  href={`/api/v1/resumes/${resume.id}/download/docx`}
                  target="_blank"
                  download
                  className="inline-flex h-8 items-center gap-1.5 rounded-md border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle transition-colors"
                >
                  <Download className="h-3.5 w-3.5 text-brand-600" />
                  <span>DOCX</span>
                </a>
                <a
                  href={`/api/v1/resumes/${resume.id}/download/pdf`}
                  target="_blank"
                  download
                  className="inline-flex h-8 items-center gap-1.5 rounded-md bg-brand-600 px-3 text-xs font-medium text-white hover:bg-brand-700 transition-colors"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>PDF</span>
                </a>
              </div>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
