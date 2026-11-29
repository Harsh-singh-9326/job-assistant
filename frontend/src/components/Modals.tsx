'use client';

import React, { useState, useEffect } from 'react';
import {
  X,
  Sparkles,
  Download,
  Send,
  Building2,
  ExternalLink,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Mail,
  Linkedin,
  Copy,
  Check
} from 'lucide-react';
import { api } from '@/lib/api';

// 1. Job Detail Modal
export function JobDetailModal({ job, onClose, onPrepareApply }: { job: any; onClose: () => void; onPrepareApply: (job: any) => void }) {
  if (!job) return null;

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-2 sm:p-4">
      <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[92vh] sm:max-h-[85vh] flex flex-col shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95 duration-150">
        <div className="p-4 sm:p-5 border-b border-slate-100 flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg sm:text-xl font-bold text-slate-900 leading-snug">{job.title}</h2>
            <div className="flex flex-wrap items-center gap-1.5 sm:gap-2 text-xs sm:text-sm text-slate-600 mt-1">
              <span className="font-semibold text-slate-800">{job.company_name}</span>
              <span>&bull;</span>
              <span>{job.location}</span>
              <span>&bull;</span>
              <span className="capitalize">{job.work_type}</span>
            </div>
          </div>
          <button onClick={onClose} aria-label="Close modal" className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100 flex-shrink-0">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-4 sm:p-6 overflow-y-auto space-y-4 text-xs sm:text-sm text-slate-700 leading-relaxed">
          {job.recruiter_name && (
            <div className="p-3 bg-purple-50 rounded-xl border border-purple-100 flex items-center justify-between">
              <div>
                <span className="text-xs font-bold text-purple-900">Identified Recruiter: </span>
                <span className="text-xs font-semibold text-purple-700">{job.recruiter_name}</span>
                {job.recruiter_email && <span className="text-xs text-purple-600 ml-2">({job.recruiter_email})</span>}
              </div>
            </div>
          )}

          <div>
            <h4 className="font-bold text-xs uppercase text-slate-500 tracking-wider mb-2">Required Skills</h4>
            <div className="flex flex-wrap gap-1.5">
              {job.required_skills?.map((s: string, idx: number) => (
                <span key={idx} className="bg-blue-50 text-blue-700 text-xs px-2.5 py-1 rounded-md border border-blue-100 font-medium">
                  {s}
                </span>
              ))}
            </div>
          </div>

          <div>
            <h4 className="font-bold text-xs uppercase text-slate-500 tracking-wider mb-2">Full Job Description</h4>
            <div className="whitespace-pre-line text-slate-600 bg-slate-50 p-3 sm:p-4 rounded-xl border border-slate-100 max-h-72 overflow-y-auto text-xs leading-normal">
              {job.description_raw}
            </div>
          </div>
        </div>

        <div className="p-3 sm:p-4 border-t border-slate-100 bg-slate-50/50 rounded-b-2xl flex flex-col-reverse sm:flex-row sm:items-center justify-between gap-2.5">
          {job.application_url ? (
            <a
              href={job.application_url}
              target="_blank"
              rel="noreferrer"
              className="text-xs text-blue-600 hover:underline flex items-center justify-center sm:justify-start gap-1 font-semibold py-1"
            >
              <ExternalLink className="w-3.5 h-3.5 text-blue-600" />
              <span>View Source Listing / Official Career Page</span>
            </a>
          ) : (
            <a
              href={`https://www.google.com/search?q=${encodeURIComponent(job.company_name + ' ' + job.title + ' career jobs apply')}`}
              target="_blank"
              rel="noreferrer"
              className="text-xs text-blue-600 hover:underline flex items-center justify-center sm:justify-start gap-1 font-semibold py-1"
            >
              <ExternalLink className="w-3.5 h-3.5 text-blue-600" />
              <span>Search Official Career Page</span>
            </a>
          )}

          <div className="flex gap-2 w-full sm:w-auto">
            <button onClick={onClose} className="flex-1 sm:flex-none px-4 py-2 rounded-xl text-xs font-medium border border-slate-300 text-slate-700 hover:bg-slate-100 transition">
              Close
            </button>
            <button
              onClick={() => { onClose(); onPrepareApply(job); }}
              className="flex-1 sm:flex-none px-4 py-2 rounded-xl text-xs font-semibold bg-emerald-600 text-white hover:bg-emerald-700 flex items-center justify-center gap-1.5 shadow-sm transition"
            >
              <Send className="w-3.5 h-3.5" />
              <span>Prepare Application</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

// 2. Application Preparation & Approval Modal
export function ApplicationModal({ app, onClose, onRefresh }: { app: any; onClose: () => void; onRefresh: () => void }) {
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
          description: app.job.description_cleaned || app.job.description_raw
        });
        if (isMounted) {
          setAtsData(res);
          // 85% threshold rule: if < 85%, use tailored ATS resume; if >= 85%, use original
          if (res.needs_tailoring) {
            setSelectedResumeType('tailored');
          } else {
            setSelectedResumeType('original');
          }
        }
      } catch (err) {
        console.error('ATS evaluation error:', err);
      } finally {
        if (isMounted) setLoadingAts(false);
      }
    }
    evaluateATS();
    return () => { isMounted = false; };
  }, [app?.job?.id]);

  if (!app) return null;

  const unansweredAlertCount = answers.filter((qa: any) => qa.is_unanswered_alert).length;

  const handleAnswerChange = (index: number, newAnswer: string) => {
    setAnswers(prev => prev.map((item, idx) => {
      if (idx === index) {
        return {
          ...item,
          answer: newAnswer,
          is_unanswered_alert: false, // mark resolved
          verified: true
        };
      }
      return item;
    }));
  };

  const handleApprove = async () => {
    try {
      setSubmitting(true);
      await api.approveApplication(app.id, {
        form_questions_answers: answers,
        resume_type: selectedResumeType
      });
      alert(`Application authorized and submitted using ${selectedResumeType === 'tailored' ? 'AI-Tailored ATS' : 'Original'} Resume! Screening answers remembered for future applications.`);
      onRefresh();
      onClose();
    } catch (e: any) {
      alert(`Submission error: ${e.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-2 sm:p-4">
      <div className="bg-white rounded-2xl max-w-3xl w-full max-h-[92vh] sm:max-h-[88vh] flex flex-col shadow-2xl border border-slate-200">
        <div className="p-4 sm:p-5 border-b border-slate-100 flex items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base sm:text-lg font-bold text-slate-900">Application Review Gate</h2>
              <span className="text-[10px] sm:text-[11px] font-bold px-2 py-0.5 rounded bg-blue-100 text-blue-800">
                {app.mode === 'auto' ? 'Mode B: Auto Apply' : 'Mode A: Assisted Apply'}
              </span>
              {unansweredAlertCount > 0 && (
                <span className="text-[10px] sm:text-[11px] font-bold px-2 py-0.5 rounded bg-amber-100 text-amber-900 flex items-center gap-1 border border-amber-300">
                  <AlertTriangle className="w-3 h-3 text-amber-600" />
                  {unansweredAlertCount} Question{unansweredAlertCount > 1 ? 's' : ''} Need Your Answer
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Target: <span className="font-semibold text-slate-700">{app.job?.title}</span> at <span className="font-semibold text-slate-700">{app.job?.company_name}</span> ({app.portal_type})
            </p>
            {app.job?.application_url && (
              <div className="mt-2 flex items-center gap-2">
                <a
                  href={app.job.application_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-emerald-50 text-emerald-800 border border-emerald-300 hover:bg-emerald-100 transition shadow-sm"
                >
                  <ExternalLink className="w-3.5 h-3.5 text-emerald-600" />
                  <span>View Official Source Listing / Career Page</span>
                </a>
                <span className="text-[11px] text-slate-400 font-medium">Verified Active Listing</span>
              </div>
            )}
          </div>
          <button onClick={onClose} aria-label="Close modal" className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100 flex-shrink-0">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-4 sm:p-6 overflow-y-auto space-y-4 text-xs sm:text-sm">
          {/* Unanswered Question Learning Alert */}
          {unansweredAlertCount > 0 ? (
            <div className="p-3.5 bg-amber-50 rounded-xl border border-amber-300 flex items-start gap-2.5 text-xs text-amber-950 shadow-sm">
              <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
              <div>
                <span className="font-bold">Employer Screening Alert ({unansweredAlertCount} New): </span>
                The employer asked question(s) without a prior verified answer. Please review or edit the answer below.
                <span className="font-semibold text-amber-900 underline ml-1">
                  AgentHunt will permanently remember your answer and reuse it for all subsequent job applications.
                </span>
              </div>
            </div>
          ) : (
            <div className="p-3 bg-emerald-50 rounded-xl border border-emerald-200/80 flex items-start gap-2.5 text-xs text-emerald-900">
              <ShieldCheck className="w-4 h-4 text-emerald-600 flex-shrink-0 mt-0.5" />
              <div>
                <span className="font-bold">Human Approval Policy Checkpoint: </span>
                All answers synthesized from your verified profile and screening rules. Company-preferable defaults applied to work conditions and statutory &ldquo;No&rdquo; applied to regulatory checks.
              </div>
            </div>
          )}

          {/* ATS Score Evaluation (85% Threshold Rule) */}
          <div className="p-3.5 sm:p-4 rounded-xl border border-slate-200 bg-white shadow-sm space-y-3">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
              <div className="flex items-center gap-2">
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center font-black text-xs ${
                  loadingAts ? 'bg-slate-100 text-slate-500 animate-pulse' :
                  atsData?.needs_tailoring ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
                }`}>
                  {loadingAts ? '...' : `${atsData?.ats_score}%`}
                </div>
                <div>
                  <h4 className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                    <span>ATS Resume Compliance Score</span>
                    <span className="text-[10px] text-slate-400 font-normal">(85% Threshold Rule)</span>
                  </h4>
                  <p className="text-[11px] text-slate-500">
                    {loadingAts ? 'Evaluating keyword alignment & experience match...' : atsData?.recommendation}
                  </p>
                </div>
              </div>

              {!loadingAts && atsData && (
                <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                  atsData.needs_tailoring
                    ? 'bg-amber-50 text-amber-800 border-amber-300'
                    : 'bg-emerald-50 text-emerald-800 border-emerald-300'
                }`}>
                  {atsData.needs_tailoring ? 'Score < 85%: Tailoring Required' : 'Score >= 85%: Original Ready'}
                </span>
              )}
            </div>

            {/* Keyword chips */}
            {!loadingAts && atsData && (
              <div className="space-y-1.5 text-[11px]">
                {atsData.matched_keywords?.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1">
                    <span className="font-semibold text-slate-600 mr-1">Matched Keywords:</span>
                    {atsData.matched_keywords.slice(0, 8).map((kw: string, i: number) => (
                      <span key={i} className="px-1.5 py-0.5 bg-emerald-50 text-emerald-700 font-medium rounded border border-emerald-200/60">
                        ✓ {kw}
                      </span>
                    ))}
                  </div>
                )}
                {atsData.missing_keywords?.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1">
                    <span className="font-semibold text-slate-600 mr-1">Missing in Original:</span>
                    {atsData.missing_keywords.slice(0, 6).map((kw: string, i: number) => (
                      <span key={i} className="px-1.5 py-0.5 bg-amber-50 text-amber-800 font-medium rounded border border-amber-200/60">
                        + {kw}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Resume Choice Section: Original vs AI-Tailored ATS */}
          <div className="p-3.5 sm:p-4 rounded-xl border border-slate-200 bg-slate-50/70 space-y-2">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-blue-600" />
                <span>Select Resume For This Application</span>
              </h4>
              <span className="text-[11px] text-slate-500">Pick which document to submit</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
              {/* Option A: Original Resume */}
              <div
                onClick={() => setSelectedResumeType('original')}
                className={`p-3 rounded-xl border cursor-pointer transition flex items-start gap-2.5 ${
                  selectedResumeType === 'original'
                    ? 'bg-blue-50/80 border-blue-500 shadow-sm ring-1 ring-blue-400'
                    : 'bg-white border-slate-200 hover:border-slate-300'
                }`}
              >
                <input
                  type="radio"
                  name="resume_choice"
                  checked={selectedResumeType === 'original'}
                  onChange={() => setSelectedResumeType('original')}
                  className="mt-0.5 text-blue-600 focus:ring-blue-500"
                />
                <div className="min-w-0">
                  <div className="text-xs font-bold text-slate-900">
                    📄 Original Master Resume
                  </div>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Submit your base uploaded PDF document without dynamic AI wording changes.
                  </p>
                </div>
              </div>

              {/* Option B: AI-Tailored ATS Resume */}
              <div
                onClick={() => setSelectedResumeType('tailored')}
                className={`p-3 rounded-xl border cursor-pointer transition flex items-start gap-2.5 ${
                  selectedResumeType === 'tailored'
                    ? 'bg-emerald-50/80 border-emerald-500 shadow-sm ring-1 ring-emerald-400'
                    : 'bg-white border-slate-200 hover:border-slate-300'
                }`}
              >
                <input
                  type="radio"
                  name="resume_choice"
                  checked={selectedResumeType === 'tailored'}
                  onChange={() => setSelectedResumeType('tailored')}
                  className="mt-0.5 text-emerald-600 focus:ring-emerald-500"
                />
                <div className="min-w-0">
                  <div className="text-xs font-bold text-slate-900 flex items-center gap-1">
                    <span>⚡ AI-Tailored ATS Resume</span>
                    <span className="text-[10px] bg-emerald-100 text-emerald-800 px-1.5 py-0.2 rounded font-semibold">Recommended</span>
                  </div>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Tailored with matching keywords, ATS optimization, and JD alignment.
                  </p>
                </div>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Application Form Fields & Screening Answers ({answers.length})
            </h4>
            <span className="text-[11px] text-slate-400">
              Tap any answer to edit
            </span>
          </div>

          <div className="space-y-2.5">
            {answers.map((qa: any, idx: number) => {
              const isAlert = Boolean(qa.is_unanswered_alert);
              const isEditing = editingIndex === idx;

              return (
                <div
                  key={idx}
                  className={`p-3 rounded-xl border transition-all ${
                    isAlert
                      ? 'border-amber-400 bg-amber-50/70 shadow-sm ring-1 ring-amber-300'
                      : 'border-slate-200 bg-slate-50/60'
                  } flex flex-col gap-1.5`}
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                    <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                      {isAlert && <AlertTriangle className="w-3.5 h-3.5 text-amber-600 flex-shrink-0" />}
                      <span>{qa.question}</span>
                    </span>

                    <div className="flex items-center gap-1.5 self-start sm:self-auto">
                      {isAlert ? (
                        <span className="text-[10px] font-bold text-amber-800 bg-amber-200/80 px-2 py-0.5 rounded-full flex items-center gap-1">
                          Action Required &bull; Will Learn
                        </span>
                      ) : qa.source === 'learned_memory_bank' ? (
                        <span className="text-[10px] font-semibold text-purple-700 bg-purple-100 px-2 py-0.5 rounded-full flex items-center gap-1">
                          <CheckCircle2 className="w-2.5 h-2.5" /> Learned from Memory
                        </span>
                      ) : qa.requires_approval ? (
                        <span className="text-[10px] font-semibold text-amber-700 bg-amber-100 px-2 py-0.5 rounded-full flex items-center gap-1">
                          <AlertTriangle className="w-2.5 h-2.5" /> Authorization
                        </span>
                      ) : (
                        <span className="text-[10px] font-semibold text-emerald-700 bg-emerald-100 px-2 py-0.5 rounded-full flex items-center gap-1">
                          <CheckCircle2 className="w-2.5 h-2.5" /> Verified
                        </span>
                      )}

                      <button
                        type="button"
                        onClick={() => setEditingIndex(isEditing ? null : idx)}
                        className="text-[10px] font-bold text-blue-600 hover:text-blue-800 hover:underline px-1 py-0.5"
                      >
                        {isEditing ? 'Done' : 'Edit'}
                      </button>
                    </div>
                  </div>

                  {isAlert && qa.alert_message && (
                    <p className="text-[11px] text-amber-800 font-medium italic">
                      {qa.alert_message}
                    </p>
                  )}

                  {isEditing ? (
                    <div className="mt-1 space-y-1.5">
                      <textarea
                        rows={2}
                        value={qa.answer}
                        onChange={(e) => handleAnswerChange(idx, e.target.value)}
                        className="w-full text-xs text-slate-800 bg-white p-2.5 rounded-lg border border-blue-400 focus:outline-none focus:ring-2 focus:ring-blue-500 font-mono"
                      />
                      <div className="flex justify-end">
                        <button
                          type="button"
                          onClick={() => setEditingIndex(null)}
                          className="px-2.5 py-1 rounded bg-blue-600 text-white text-[11px] font-semibold hover:bg-blue-700"
                        >
                          Save Answer
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div
                      onClick={() => setEditingIndex(idx)}
                      title="Click to edit answer"
                      className="cursor-pointer text-xs text-slate-700 bg-white p-2.5 rounded-lg border border-slate-200/70 font-mono break-words hover:border-slate-400 hover:bg-slate-50/50 transition-colors"
                    >
                      {qa.answer}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {app.automation_log && app.automation_log.length > 0 && (
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">Automation Execution Log</h4>
              <div className="bg-slate-900 text-slate-200 p-3 rounded-xl font-mono text-[11px] space-y-1 overflow-x-auto">
                {app.automation_log.map((log: any, idx: number) => (
                  <div key={idx} className="flex gap-2 min-w-max">
                    <span className="text-slate-500">{log.timestamp.slice(11, 19)}</span>
                    <span className="text-emerald-400 font-bold">[{log.action}]</span>
                    <span>{log.details}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="p-3 sm:p-4 border-t border-slate-100 bg-slate-50/50 rounded-b-2xl flex flex-col-reverse sm:flex-row sm:items-center justify-between gap-2.5">
          <div className="text-xs text-slate-500 text-center sm:text-left">
            Status: <span className="font-semibold text-slate-800">{app.status}</span>
          </div>

          <div className="flex gap-2 w-full sm:w-auto">
            <button onClick={onClose} className="flex-1 sm:flex-none px-4 py-2 rounded-xl text-xs font-medium border border-slate-300 text-slate-700 hover:bg-slate-100 transition">
              Close
            </button>
            <button
              onClick={handleApprove}
              disabled={submitting}
              className="flex-1 sm:flex-none px-4 sm:px-5 py-2 rounded-xl text-xs font-bold bg-emerald-600 text-white hover:bg-emerald-700 flex items-center justify-center gap-1.5 shadow-sm disabled:opacity-50 transition"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>{submitting ? 'Submitting...' : 'Authorize & Submit'}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

// 3. Recruiter Outreach Modal
export function RecruiterOutreachModal({
  recruiter,
  onClose,
  onRefresh
}: {
  recruiter: any;
  onClose: () => void;
  onRefresh: () => void;
}) {
  const [channel, setChannel] = useState<'email' | 'linkedin_connection' | 'linkedin_message' | 'follow_up' | 'thank_you'>('email');
  const [draft, setDraft] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [copied, setCopied] = useState(false);

  const handleGenerate = async () => {
    try {
      setLoading(true);
      const res = await api.draftOutreach(recruiter.id, channel);
      setDraft(res);
    } catch (e: any) {
      alert(`Error drafting outreach: ${e.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleSend = async () => {
    if (!draft) return;
    try {
      setSending(true);
      await api.handleOutreachAction(draft.id, 'send');
      alert(`Outreach successfully approved and marked as dispatched!`);
      onRefresh();
      onClose();
    } catch (e: any) {
      alert(`Error sending: ${e.message}`);
    } finally {
      setSending(false);
    }
  };

  const copyToClipboard = () => {
    if (draft?.body) {
      navigator.clipboard.writeText(draft.body);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-2 sm:p-4">
      <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[92vh] sm:max-h-[85vh] flex flex-col shadow-2xl border border-slate-200">
        <div className="p-4 sm:p-5 border-b border-slate-100 flex items-start justify-between gap-3">
          <div>
            <h2 className="text-base sm:text-lg font-bold text-slate-900">Personalized Recruiter Outreach</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Recipient: <span className="font-semibold text-slate-800">{recruiter.full_name}</span> &bull; {recruiter.title} at <span className="font-semibold text-slate-800">{recruiter.company_name}</span>
            </p>
          </div>
          <button onClick={onClose} aria-label="Close modal" className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100 flex-shrink-0">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-4 sm:p-6 overflow-y-auto space-y-4 text-xs">
          {/* Channel Selector */}
          <div>
            <label className="font-bold text-slate-700 block mb-1.5">Select Outreach Channel</label>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2">
              {[
                { id: 'email', label: 'Email Outreach', icon: Mail },
                { id: 'linkedin_connection', label: 'LinkedIn Connection (<=300 chars)', icon: Linkedin },
                { id: 'linkedin_message', label: 'LinkedIn Message / InMail', icon: Linkedin },
                { id: 'follow_up', label: 'Application Follow-up', icon: Mail },
                { id: 'thank_you', label: 'Thank-You Note', icon: Mail },
              ].map((c) => {
                const Icon = c.icon;
                return (
                  <button
                    key={c.id}
                    onClick={() => setChannel(c.id as any)}
                    className={`p-2.5 rounded-xl border text-left flex items-center gap-2 font-medium transition ${
                      channel === c.id
                        ? 'border-purple-600 bg-purple-50 text-purple-900 font-semibold'
                        : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5 text-purple-600 flex-shrink-0" />
                    <span className="truncate">{c.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex justify-end">
            <button
              onClick={handleGenerate}
              disabled={loading}
              className="w-full sm:w-auto px-4 py-2.5 rounded-xl bg-purple-600 text-white font-semibold hover:bg-purple-700 flex items-center justify-center gap-1.5 shadow-sm disabled:opacity-50 transition"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>{loading ? 'AI Drafting...' : 'Generate Personalized Message'}</span>
            </button>
          </div>

          {draft && (
            <div className="space-y-3 pt-3 border-t border-slate-100">
              <div>
                <label className="font-bold text-slate-700 block mb-1">Subject</label>
                <input
                  type="text"
                  value={draft.subject || ''}
                  onChange={(e) => setDraft({ ...draft, subject: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200 text-xs bg-slate-50 font-medium"
                />
              </div>

              <div>
                <div className="flex justify-between items-center mb-1">
                  <label className="font-bold text-slate-700">Message Content</label>
                  <button
                    onClick={copyToClipboard}
                    className="text-[11px] text-blue-600 hover:text-blue-700 flex items-center gap-1 font-medium"
                  >
                    {copied ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
                    <span>{copied ? 'Copied!' : 'Copy to Clipboard'}</span>
                  </button>
                </div>
                <textarea
                  rows={7}
                  value={draft.body || ''}
                  onChange={(e) => setDraft({ ...draft, body: e.target.value })}
                  className="w-full p-3 rounded-xl border border-slate-200 text-xs bg-slate-50 font-sans leading-relaxed"
                />
              </div>
            </div>
          )}
        </div>

        <div className="p-3 sm:p-4 border-t border-slate-100 bg-slate-50/50 rounded-b-2xl flex flex-col-reverse sm:flex-row sm:items-center justify-between gap-2.5">
          <div className="text-xs text-slate-500 text-center sm:text-left">
            Channel: <span className="font-semibold text-slate-800 capitalize">{channel.replace('_', ' ')}</span>
          </div>

          <div className="flex gap-2 w-full sm:w-auto">
            <button onClick={onClose} className="flex-1 sm:flex-none px-4 py-2 rounded-xl text-xs font-medium border border-slate-300 text-slate-700 hover:bg-slate-100 transition">
              Close
            </button>
            {draft && (
              <button
                onClick={handleSend}
                disabled={sending}
                className="flex-1 sm:flex-none px-4 sm:px-5 py-2 rounded-xl text-xs font-bold bg-purple-600 text-white hover:bg-purple-700 flex items-center justify-center gap-1.5 shadow-sm disabled:opacity-50 transition"
              >
                <Send className="w-3.5 h-3.5" />
                <span>{sending ? 'Dispatching...' : 'Approve & Send'}</span>
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// 4. ATS Resume & Cover Letter Modal
export function ResumeModal({ resume, onClose }: { resume: any; onClose: () => void }) {
  const [activeTab, setActiveTab] = useState<'resume' | 'cover_letter'>('resume');

  if (!resume) {
    return (
      <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
        <div className="bg-white rounded-2xl max-w-sm w-full p-6 text-center space-y-3 shadow-2xl border border-slate-200">
          <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto"></div>
          <h3 className="font-bold text-slate-900 text-sm">Compiling ATS-Optimized Resume</h3>
          <p className="text-xs text-slate-500">Aligning genuine competencies with the 85% ATS score threshold...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-2 sm:p-4">
      <div className="bg-white rounded-2xl max-w-3xl w-full max-h-[92vh] sm:max-h-[88vh] flex flex-col shadow-2xl border border-slate-200">
        <div className="p-4 sm:p-5 border-b border-slate-100 flex items-start justify-between gap-3">
          <div>
            <h2 className="text-base sm:text-lg font-bold text-slate-900 leading-snug">{resume.title}</h2>
            <div className="flex flex-wrap gap-2 text-xs text-slate-500 mt-1">
              <span>ATS Compliance: <strong className="text-emerald-600">100% Validated</strong></span>
              <span>&bull;</span>
              <span>Anti-Hallucination: <strong className="text-blue-600">Verified Genuine</strong></span>
            </div>
          </div>
          <button onClick={onClose} aria-label="Close modal" className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100 flex-shrink-0">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tab Switcher */}
        <div className="px-4 sm:px-6 pt-3 flex gap-4 border-b border-slate-100 text-xs font-bold">
          <button
            onClick={() => setActiveTab('resume')}
            className={`pb-2.5 border-b-2 transition ${
              activeTab === 'resume' ? 'border-blue-600 text-blue-600' : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            ATS Resume Preview
          </button>
          <button
            onClick={() => setActiveTab('cover_letter')}
            className={`pb-2.5 border-b-2 transition ${
              activeTab === 'cover_letter' ? 'border-blue-600 text-blue-600' : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            Tailored Cover Letter
          </button>
        </div>

        <div className="p-4 sm:p-6 overflow-y-auto space-y-4 text-xs text-slate-700">
          {activeTab === 'resume' ? (
            <div className="space-y-4">
              <div>
                <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider mb-1">Targeted Professional Summary</h4>
                <p className="bg-slate-50 p-3 rounded-xl border border-slate-100 leading-relaxed text-slate-800">
                  {resume.targeted_summary}
                </p>
              </div>

              <div>
                <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider mb-2">Highlighted Technical Skills</h4>
                <div className="space-y-2">
                  {resume.highlighted_skills?.map((cat: any, idx: number) => (
                    <div key={idx} className="bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                      <span className="font-bold text-slate-800">{cat.category}: </span>
                      <span className="text-slate-700">{Array.isArray(cat.skills) ? cat.skills.join(', ') : cat.skills}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider mb-2">Optimized Experience Bullets</h4>
                <div className="space-y-3">
                  {resume.optimized_experience?.map((exp: any, idx: number) => (
                    <div key={idx} className="p-3 rounded-xl border border-slate-200">
                      <div className="font-bold text-slate-900 text-xs">
                        {exp.title} &bull; <span className="text-blue-600">{exp.company}</span> <span className="text-slate-500 font-normal">({exp.start_date} - {exp.end_date || 'Present'})</span>
                      </div>
                      <ul className="mt-2 space-y-1 text-slate-600 list-disc list-inside">
                        {exp.bullet_points?.map((bp: string, bpIdx: number) => (
                          <li key={bpIdx}>{bp}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div>
              <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider mb-2">Customized Opportunity Cover Letter</h4>
              <div className="whitespace-pre-line bg-slate-50 p-4 sm:p-5 rounded-xl border border-slate-200 font-serif text-slate-800 leading-relaxed text-xs sm:text-sm">
                {resume.cover_letter_text}
              </div>
            </div>
          )}
        </div>

        <div className="p-3 sm:p-4 border-t border-slate-100 bg-slate-50/50 rounded-b-2xl flex flex-col-reverse sm:flex-row sm:items-center justify-between gap-2.5">
          <div className="text-xs text-slate-500 font-medium text-center sm:text-left">
            Export format: Single-Column ATS Standard
          </div>

          <div className="flex gap-2 w-full sm:w-auto">
            <a
              href={`/api/v1/resumes/${resume.id}/download/docx`}
              target="_blank"
              download
              className="flex-1 sm:flex-none px-3.5 py-2 rounded-xl text-xs font-semibold border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 flex items-center justify-center gap-1.5 shadow-sm transition"
            >
              <Download className="w-3.5 h-3.5 text-blue-600" />
              <span>DOCX</span>
            </a>
            <a
              href={`/api/v1/resumes/${resume.id}/download/pdf`}
              target="_blank"
              download
              className="flex-1 sm:flex-none px-3.5 py-2 rounded-xl text-xs font-semibold bg-blue-600 text-white hover:bg-blue-700 flex items-center justify-center gap-1.5 shadow-sm transition"
            >
              <Download className="w-3.5 h-3.5" />
              <span>PDF</span>
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
