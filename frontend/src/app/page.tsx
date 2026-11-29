'use client';

import React, { useEffect, useState } from 'react';
import {
  Sparkles,
  TrendingUp,
  FileCheck2,
  Send,
  Users,
  CheckCircle2,
  Clock,
  AlertCircle,
  Briefcase,
  Play,
  RotateCw,
  Search,
  ExternalLink,
  ChevronRight,
  ShieldAlert,
  UserCheck,
  IndianRupee,
  Layers,
  Edit3
} from 'lucide-react';
import { api, getToken } from '@/lib/api';
import JobCard from '@/components/JobCard';
import TinderJobSwiper from '@/components/TinderJobSwiper';
import ResumeConfirmationWizard from '@/components/ResumeConfirmationWizard';
import {
  JobDetailModal,
  ApplicationModal,
  RecruiterOutreachModal,
  ResumeModal
} from '@/components/Modals';

export default function Dashboard() {
  const [data, setData] = useState<any>(null);
  const [userProfile, setUserProfile] = useState<any>(null);
  const [showOnboarding, setShowOnboarding] = useState(false);
  const [loading, setLoading] = useState(true);
  const [activeModal, setActiveModal] = useState<string | null>(null);
  const [selectedJob, setSelectedJob] = useState<any>(null);
  const [selectedApp, setSelectedApp] = useState<any>(null);
  const [selectedRecruiter, setSelectedRecruiter] = useState<any>(null);
  const [selectedResume, setSelectedResume] = useState<any>(null);
  const [viewMode, setViewMode] = useState<'tinder' | 'grid'>('grid');
  const [tinderJobs, setTinderJobs] = useState<any[]>([]);

  const loadData = async () => {
    try {
      setLoading(true);
      const [dashRes, profileRes, jobsRes] = await Promise.all([
        api.getDashboardOverview(),
        api.getProfile().catch(() => null),
        api.getJobs({ page_size: 50 }).catch(() => null)
      ]);
      setData(dashRes);
      setUserProfile(profileRes);
      
      const best = (dashRes?.best_matching_jobs || []).map((m: any) => ({
        ...m.job,
        match_score: m.overall_score,
        match_category: m.category
      }));
      const general = (jobsRes?.items || []).filter((j: any) => !best.some((b: any) => b.id === j.id));
      setTinderJobs([...best, ...general]);
      
      // If first-time user and onboarding not completed, show onboarding wizard
      if (profileRes && !profileRes.onboarding_completed) {
        setShowOnboarding(true);
      }
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (typeof window !== 'undefined' && !getToken()) {
      window.location.href = '/login';
      return;
    }
    loadData();
  }, []);

  const handleAction = async (action: string, job: any) => {
    setSelectedJob(job);
    if (action === 'view') {
      setActiveModal('job_detail');
    } else if (action === 'analyze') {
      try {
        const evalRes = await api.evaluateJob(job.id);
        alert(`AI Evaluation complete! Overall Score: ${evalRes.overall_score}% (${evalRes.category})\nRationale: ${evalRes.match_rationale}`);
        loadData();
      } catch (e: any) {
        alert(e.message);
      }
    } else if (action === 'optimize' || action === 'cover_letter') {
      try {
        setSelectedResume(null);
        setActiveModal('resume');
        const resumeRes = await api.optimizeResume(job.id);
        setSelectedResume(resumeRes);
        loadData();
      } catch (e: any) {
        alert(e.message);
        setActiveModal(null);
      }
    } else if (action === 'prepare') {
      try {
        const appRes = await api.prepareApplication(job.id, 'assisted');
        setSelectedApp(appRes);
        setActiveModal('application');
        loadData();
      } catch (e: any) {
        alert(e.message);
      }
    } else if (action === 'find_recruiter' || action === 'contact') {
      try {
        const recs = await api.findRecruitersForJob(job.id);
        if (recs && recs.length > 0) {
          setSelectedRecruiter(recs[0]);
          setActiveModal('outreach');
        } else {
          alert('No recruiter contacts discovered for this specific posting yet.');
        }
      } catch (e: any) {
        alert(e.message);
      }
    }
  };

  const m = data?.metrics || {};

  if (showOnboarding) {
    return (
      <ResumeConfirmationWizard
        initialProfile={userProfile}
        onComplete={() => {
          setShowOnboarding(false);
          loadData();
        }}
      />
    );
  }

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 md:space-y-8 max-w-7xl mx-auto w-full">
      {/* 0. Enhanced Welcome & Profile Status Banner */}
      <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 rounded-2xl p-4 sm:p-6 text-white shadow-lg border border-slate-800">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-4">
          <div>
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-blue-500/20 text-blue-300 text-xs font-semibold mb-2">
              <Sparkles className="w-3.5 h-3.5" />
              <span>AI Autonomous Career Engine Active</span>
            </div>
            <h1 className="text-xl sm:text-2xl font-bold tracking-tight">
              {data?.welcome_message || 'Welcome to your Recruitment Command Center'}
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Autonomous multi-source job hunting across AWS, DevOps, and Linux infrastructure &bull; All salaries in INR (₹).
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => setShowOnboarding(true)}
              className="flex-1 sm:flex-none justify-center inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-slate-200 transition shadow-sm"
            >
              <Edit3 className="w-3.5 h-3.5 text-blue-400" />
              <span>Edit Onboarding</span>
            </button>
            <button
              onClick={() => api.triggerDiscovery().then(() => { alert('Job discovery initiated!'); loadData(); })}
              className="flex-1 sm:flex-none justify-center px-4 py-2 rounded-xl bg-blue-600 text-white font-semibold text-xs hover:bg-blue-500 transition flex items-center gap-1.5 shadow-md"
            >
              <Search className="w-3.5 h-3.5" />
              <span>Discover Jobs Now</span>
            </button>
          </div>
        </div>

        {/* Profile Completion & Metadata Bar */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-4 border-t border-slate-800/80 text-xs">
          <div className="bg-slate-900/60 p-3 rounded-xl border border-slate-800">
            <div className="flex justify-between items-center mb-1.5 text-slate-400">
              <span>Profile Completion</span>
              <span className="font-bold text-emerald-400">{data?.profile_completion_percentage || 100}%</span>
            </div>
            <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
              <div
                className="bg-emerald-500 h-1.5 rounded-full"
                style={{ width: `${data?.profile_completion_percentage || 100}%` }}
              />
            </div>
          </div>

          <div className="bg-slate-900/60 p-3 rounded-xl border border-slate-800 flex items-center justify-between">
            <div>
              <span className="text-slate-400 block text-2xs uppercase tracking-wider">Resume Status</span>
              <span className="font-semibold text-slate-200 truncate block max-w-[170px]">
                {data?.resume_status || 'Primary Active'}
              </span>
            </div>
            <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
          </div>

          <div className="bg-slate-900/60 p-3 rounded-xl border border-slate-800 flex items-center justify-between">
            <div>
              <span className="text-slate-400 block text-2xs uppercase tracking-wider">AI Profile Analysis</span>
              <span className="font-semibold text-indigo-300">
                {data?.ai_profile_analysis_status || 'Approved'}
              </span>
            </div>
            <Sparkles className="w-4 h-4 text-indigo-400 flex-shrink-0" />
          </div>

          <div className="bg-slate-900/60 p-3 rounded-xl border border-slate-800 flex items-center justify-between">
            <div>
              <span className="text-slate-400 block text-2xs uppercase tracking-wider">Currency & Region</span>
              <span className="font-semibold text-emerald-400 flex items-center gap-1">
                <IndianRupee className="w-3.5 h-3.5" />
                <span>INR (India Default)</span>
              </span>
            </div>
            <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 text-2xs font-bold">
              ISO 4217
            </span>
          </div>
        </div>

        {/* Recommended Job Categories Chips */}
        {data?.recommended_job_categories && data.recommended_job_categories.length > 0 && (
          <div className="mt-4 pt-3 border-t border-slate-800/80 flex flex-wrap items-center gap-2 text-xs">
            <span className="text-slate-400 font-semibold text-2xs uppercase tracking-wider mr-1">
              Target Roles:
            </span>
            {data.recommended_job_categories.map((cat: string, idx: number) => (
              <span
                key={idx}
                className="px-2.5 py-1 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-300 text-2xs font-medium"
              >
                {cat}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Top Banner / Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-slate-900 tracking-tight">Pipeline & Application Metrics</h2>
          <p className="text-xs text-slate-500">Live analytics across scrapers, match scores, and outreach cycles.</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={loadData}
            className="p-2 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 transition"
            title="Refresh Metrics"
          >
            <RotateCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* 1. Job Statistics Grid (12 key metrics) */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {[
          { label: 'Total Discovered', value: m.total_jobs_discovered ?? 0, color: 'text-slate-900', bg: 'bg-slate-50' },
          { label: 'New Today', value: m.new_jobs_today ?? 0, color: 'text-blue-600', bg: 'bg-blue-50' },
          { label: 'Profile Matches', value: m.jobs_matching_profile ?? 0, color: 'text-indigo-600', bg: 'bg-indigo-50' },
          { label: 'Excellent Matches', value: m.excellent_matches ?? 0, color: 'text-emerald-600', bg: 'bg-emerald-50' },
          { label: 'Apps Prepared', value: m.applications_prepared ?? 0, color: 'text-cyan-600', bg: 'bg-cyan-50' },
          { label: 'Apps Submitted', value: m.applications_submitted ?? 0, color: 'text-emerald-700', bg: 'bg-emerald-50' },
          { label: 'Recruiters Found', value: m.recruiters_identified ?? 0, color: 'text-purple-600', bg: 'bg-purple-50' },
          { label: 'Recruiters Contacted', value: m.recruiters_contacted ?? 0, color: 'text-purple-700', bg: 'bg-purple-50' },
          { label: 'Responses Received', value: m.responses_received ?? 0, color: 'text-teal-600', bg: 'bg-teal-50' },
          { label: 'Interviews Scheduled', value: m.interviews_scheduled ?? 0, color: 'text-amber-600', bg: 'bg-amber-50' },
          { label: 'Rejections Logged', value: m.rejections ?? 0, color: 'text-rose-600', bg: 'bg-rose-50' },
          { label: 'Pending Follow-ups', value: m.pending_follow_ups ?? 0, color: 'text-orange-600', bg: 'bg-orange-50' },
        ].map((stat, idx) => (
          <div key={idx} className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm flex flex-col justify-between">
            <span className="text-[11px] font-semibold text-slate-500 truncate">{stat.label}</span>
            <div className={`text-2xl font-black mt-2 ${stat.color}`}>{stat.value}</div>
          </div>
        ))}
      </div>

      {/* 2. Visual Application Pipeline Flow */}
      <div className="bg-white p-4 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-blue-600" />
            <span>Autonomous Pipeline</span>
          </h2>
          <span className="text-xs text-slate-500 font-medium">Stage progression</span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 lg:grid-cols-10 gap-2">
          {data?.pipeline?.map((p: any, idx: number) => (
            <div
              key={idx}
              className={`p-3 rounded-xl border text-center transition flex flex-col justify-between ${
                p.count > 0 ? 'bg-blue-50/70 border-blue-200 text-blue-950 font-bold' : 'bg-slate-50 border-slate-100 text-slate-400'
              }`}
            >
              <span className="text-[10px] font-medium uppercase tracking-tight truncate block mb-1">
                {p.stage.replace('_', ' ')}
              </span>
              <span className="text-lg font-black">{p.count}</span>
            </div>
          ))}
        </div>
      </div>

      {/* 3. Pending Approvals Section (Applications & Recruiter Outreach) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Pending Applications Review */}
        <div className="bg-white p-4 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-500" />
              <h3 className="font-bold text-sm text-slate-900">Applications Awaiting Approval</h3>
            </div>
            <span className="text-xs bg-amber-100 text-amber-800 px-2 py-0.5 rounded-full font-bold">
              {data?.pending_application_approvals?.length || 0} Ready
            </span>
          </div>

          <div className="space-y-2.5">
            {data?.pending_application_approvals?.length === 0 ? (
              <div className="text-xs text-slate-400 text-center py-6 bg-slate-50 rounded-xl">
                No applications pending approval. High-scoring matches will appear here.
              </div>
            ) : (
              data?.pending_application_approvals?.map((app: any) => (
                <div key={app.id} className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
                  <div>
                    <h4 className="text-xs font-bold text-slate-900">{app.job?.title}</h4>
                    <p className="text-[11px] text-slate-500">{app.job?.company_name} &bull; Mode: {app.mode}</p>
                  </div>
                  <button
                    onClick={() => { setSelectedApp(app); setActiveModal('application'); }}
                    className="text-xs font-bold px-3 py-1.5 rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 transition self-end sm:self-auto"
                  >
                    Review & Submit
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Pending Outreach Review */}
        <div className="bg-white p-4 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Users className="w-4 h-4 text-purple-600" />
              <h3 className="font-bold text-sm text-slate-900">Recruiter Outreach Awaiting Approval</h3>
            </div>
            <span className="text-xs bg-purple-100 text-purple-800 px-2 py-0.5 rounded-full font-bold">
              {data?.pending_outreach_approvals?.length || 0} Drafts
            </span>
          </div>

          <div className="space-y-2.5">
            {data?.pending_outreach_approvals?.length === 0 ? (
              <div className="text-xs text-slate-400 text-center py-6 bg-slate-50 rounded-xl">
                No recruiter outreach drafts pending review.
              </div>
            ) : (
              data?.pending_outreach_approvals?.map((out: any) => (
                <div key={out.id} className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
                  <div>
                    <h4 className="text-xs font-bold text-slate-900">{out.recruiter?.full_name}</h4>
                    <p className="text-[11px] text-slate-500">{out.recruiter?.company_name} &bull; {out.channel}</p>
                  </div>
                  <button
                    onClick={() => { setSelectedRecruiter(out.recruiter); setActiveModal('outreach'); }}
                    className="text-xs font-bold px-3 py-1.5 rounded-lg bg-purple-600 text-white hover:bg-purple-700 transition self-end sm:self-auto"
                  >
                    Review & Send
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* 4. Best Matching Jobs Grid & Tinder Swipe Mode */}
      <div className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-amber-500" />
              <span>Job Match Stream & Application Engine</span>
            </h2>
            <p className="text-xs text-slate-500">Curated from Greenhouse, Lever, Ashby, and verified India tech streams.</p>
          </div>

          <div className="flex items-center gap-2">
            {/* View Mode Toggle */}
            <div className="flex bg-slate-100 p-1 rounded-xl border border-slate-200 text-xs font-semibold">
              <button
                type="button"
                onClick={() => setViewMode('tinder')}
                className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${
                  viewMode === 'tinder'
                    ? 'bg-blue-600 text-white shadow-sm font-bold'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <span>⚡ Tinder Mode</span>
              </button>
              <button
                type="button"
                onClick={() => setViewMode('grid')}
                className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${
                  viewMode === 'grid'
                    ? 'bg-blue-600 text-white shadow-sm font-bold'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <span>📑 Grid Mode</span>
              </button>
            </div>

            <a href="/recommended" className="text-xs font-semibold text-blue-600 hover:underline flex items-center gap-1">
              <span>All Jobs</span>
              <ChevronRight className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>

        {viewMode === 'tinder' ? (
          <div className="py-2">
            <TinderJobSwiper
              jobs={tinderJobs.length > 0 ? tinderJobs : (data?.best_matching_jobs || []).map((m: any) => ({ ...m.job, match_score: m.overall_score, match_category: m.category }))}
              onApply={(j) => handleAction('prepare', j)}
              onSuperLike={(j) => handleAction('prepare', j)}
              onReject={(j) => {
                console.log('Skipped job', j.id);
              }}
              onViewDetails={(j) => handleAction('view', j)}
            />
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data?.best_matching_jobs?.map((mItem: any) => (
              <JobCard
                key={mItem.id}
                job={mItem.job}
                matchScore={mItem.overall_score}
                matchCategory={mItem.category}
                onViewJob={(j) => handleAction('view', j)}
                onAnalyzeJob={(j) => handleAction('analyze', j)}
                onOptimizeResume={(j) => handleAction('optimize', j)}
                onGenerateCoverLetter={(j) => handleAction('cover_letter', j)}
                onPrepareApplication={(j) => handleAction('prepare', j)}
                onFindRecruiter={(j) => handleAction('find_recruiter', j)}
                onContactRecruiter={(j) => handleAction('contact', j)}
              />
            ))}
          </div>
        )}
      </div>

      {/* 5. Daily AI Autonomous Workflow Activity Timeline */}
      <div className="bg-white p-4 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center gap-2">
            <Clock className="w-4 h-4 text-blue-600" />
            <span>Autonomous Daily Activity</span>
          </h3>
          <span className="text-xs text-slate-500">24/7 Logs</span>
        </div>

        <div className="space-y-2">
          {data?.daily_activity?.map((act: any, idx: number) => (
            <div key={idx} className="p-3 bg-slate-50 rounded-xl border border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between text-xs gap-1.5 sm:gap-2">
              <div className="flex flex-wrap items-center gap-2 sm:gap-3">
                <span className="font-mono text-slate-400 text-[11px]">{act.time}</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  act.phase === 'Morning' ? 'bg-amber-100 text-amber-800' :
                  act.phase === 'Afternoon' ? 'bg-blue-100 text-blue-800' : 'bg-purple-100 text-purple-800'
                }`}>
                  {act.phase}
                </span>
                <span className="font-semibold text-slate-800">{act.action}</span>
                <span className="text-slate-600 hidden sm:inline">&bull; {act.details}</span>
              </div>
              <span className="text-emerald-600 font-semibold text-[11px] self-end sm:self-auto">Completed</span>
            </div>
          ))}
        </div>
      </div>

      {/* Interactive Modals */}
      {activeModal === 'job_detail' && (
        <JobDetailModal
          job={selectedJob}
          onClose={() => setActiveModal(null)}
          onPrepareApply={(j) => handleAction('prepare', j)}
        />
      )}

      {activeModal === 'application' && (
        <ApplicationModal
          app={selectedApp}
          onClose={() => setActiveModal(null)}
          onRefresh={loadData}
        />
      )}

      {activeModal === 'outreach' && (
        <RecruiterOutreachModal
          recruiter={selectedRecruiter}
          onClose={() => setActiveModal(null)}
          onRefresh={loadData}
        />
      )}

      {activeModal === 'resume' && (
        <ResumeModal
          resume={selectedResume}
          onClose={() => setActiveModal(null)}
        />
      )}
    </div>
  );
}
