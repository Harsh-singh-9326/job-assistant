'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  TrendingUp,
  Users,
  CheckCircle2,
  Clock,
  RotateCw,
  Search,
  ChevronRight,
  ShieldAlert,
  IndianRupee,
  Edit3,
  LayoutGrid,
  Layers,
} from 'lucide-react';
import { toast } from 'sonner';
import { api, getToken } from '@/lib/api';
import JobCard from '@/components/JobCard';
import TinderJobSwiper from '@/components/TinderJobSwiper';
import FieldOnboardingFlow from '@/components/FieldOnboardingFlow';
import {
  CareerPreferences,
  EXPERIENCE_LABELS,
  loadCareerPreferences,
  syncPreferencesFromProfile,
} from '@/lib/preferences';
import {
  JobDetailModal,
  ApplicationModal,
  RecruiterOutreachModal,
  ResumeModal,
} from '@/components/Modals';
import {
  PageContainer,
  PageHeader,
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Badge,
  Button,
  EmptyState,
  Skeleton,
  AnimatedNumber,
  TransitionPanel,
} from '@/components/ui';

export default function Dashboard() {
  const [data, setData] = useState<any>(null);
  const [userProfile, setUserProfile] = useState<any>(null);
  const [prefs, setPrefs] = useState<CareerPreferences>(() => loadCareerPreferences());
  const [showOnboarding, setShowOnboarding] = useState(false);
  const [loading, setLoading] = useState(true);
  const [discovering, setDiscovering] = useState(false);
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
        api.getJobs({ page_size: 50 }).catch(() => null),
      ]);
      setData(dashRes);
      setUserProfile(profileRes);

      const best = (dashRes?.best_matching_jobs || []).map((m: any) => ({
        ...m.job,
        match_score: m.overall_score,
        match_category: m.category,
      }));
      const general = (jobsRes?.items || []).filter(
        (j: any) => !best.some((b: any) => b.id === j.id)
      );
      setTinderJobs([...best, ...general]);

      const syncedPrefs = profileRes
        ? syncPreferencesFromProfile(profileRes)
        : loadCareerPreferences();
      setPrefs(syncedPrefs);
      if (
        !syncedPrefs.onboardingCompleted &&
        syncedPrefs.favoriteFields.length === 0 &&
        (!profileRes || !profileRes.onboarding_completed)
      ) {
        setShowOnboarding(true);
      }
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    
    loadData();
  }, []);

  const handleDiscoverNow = async () => {
    try {
      setDiscovering(true);
      await api.triggerDiscovery({
        keywords: prefs.favoriteFields.length > 0 ? prefs.favoriteFields : undefined,
        location: prefs.preferredLocation || 'India / Remote',
      });
      toast.success('Job discovery cycle started', {
        description:
          prefs.favoriteFields.length > 0
            ? `Scanning LinkedIn, Naukri & ATS boards for: ${prefs.favoriteFields.join(', ')}`
            : 'Scanning configured job streams and ATS boards.',
      });
      loadData();
    } catch (e: any) {
      toast.error('Discovery failed', { description: e.message });
    } finally {
      setDiscovering(false);
    }
  };

  const handleAction = async (action: string, job: any) => {
    setSelectedJob(job);
    if (action === 'view') {
      setActiveModal('job_detail');
    } else if (action === 'analyze') {
      try {
        const evalRes = await api.evaluateJob(job.id);
        toast.success(`Match score: ${Math.round(evalRes.overall_score)}% (${evalRes.category})`, {
          description: evalRes.match_rationale,
        });
        loadData();
      } catch (e: any) {
        toast.error('Evaluation failed', { description: e.message });
      }
    } else if (action === 'optimize' || action === 'cover_letter') {
      try {
        setSelectedResume(null);
        setActiveModal('resume');
        const resumeRes = await api.optimizeResume(job.id);
        setSelectedResume(resumeRes);
        loadData();
      } catch (e: any) {
        toast.error('Resume tailoring failed', { description: e.message });
        setActiveModal(null);
      }
    } else if (action === 'prepare') {
      try {
        const appRes = await api.prepareApplication(job.id, 'assisted');
        setSelectedApp(appRes);
        setActiveModal('application');
        loadData();
      } catch (e: any) {
        toast.error('Could not prepare application', { description: e.message });
      }
    } else if (action === 'find_recruiter' || action === 'contact') {
      try {
        const recs = await api.findRecruitersForJob(job.id);
        if (recs && recs.length > 0) {
          setSelectedRecruiter(recs[0]);
          setActiveModal('outreach');
        } else {
          toast.info('No recruiters found for this posting yet.');
        }
      } catch (e: any) {
        toast.error('Recruiter lookup failed', { description: e.message });
      }
    }
  };

  const m = data?.metrics || {};
  const completionPct = data?.profile_completion_percentage ?? 100;

  if (showOnboarding) {
    return (
      <FieldOnboardingFlow
        initialProfile={userProfile}
        onComplete={(savedPrefs) => {
          setPrefs(savedPrefs);
          setShowOnboarding(false);
          loadData();
        }}
      />
    );
  }

  const activeFields =
    Array.isArray(userProfile?.target_roles) && userProfile.target_roles.length > 0
      ? userProfile.target_roles.slice(0, 3)
      : prefs.favoriteFields.length > 0
      ? prefs.favoriteFields
      : data?.recommended_job_categories || [];

  const activeLocation =
    userProfile?.location || prefs.preferredLocation || 'Mumbai';

  return (
    <PageContainer>
      {/* 1. Command Center Header */}
      <PageHeader
        eyebrow={
          activeFields.length > 0
            ? `From Your Resume Profile · ${activeFields.join(' · ')}`
            : 'Operations Overview'
        }
        title={
          userProfile?.full_name
            ? `Welcome back, ${userProfile.full_name}`
            : data?.welcome_message || 'JobOrbit Command Center'
        }
        description={
          userProfile?.headline
            ? `${userProfile.headline} · ${activeLocation}`
            : `Autonomous job discovery, 5-check verification, and ATS tailoring (${EXPERIENCE_LABELS[prefs.experienceLevel]} · ${activeLocation}).`
        }
        actions={
          <>
            <Button
              variant="outline"
              size="sm"
              onClick={loadData}
              disabled={loading}
              aria-label="Refresh metrics"
            >
              <RotateCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setShowOnboarding(true)}
            >
              <Edit3 className="h-3.5 w-3.5" />
              <span>Profile Setup</span>
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={handleDiscoverNow}
              disabled={discovering}
            >
              <Search className="h-3.5 w-3.5" />
              <span>{discovering ? 'Scanning…' : 'Run Discovery'}</span>
            </Button>
          </>
        }
      />

      {/* 2. Compact Profile Readiness Strip */}
      <Card>
        <div className="grid grid-cols-1 divide-y divide-line sm:grid-cols-2 sm:divide-y-0 lg:grid-cols-4 lg:divide-x">
          <div className="p-4">
            <div className="flex items-center justify-between text-xs text-ink-muted">
              <span>Profile Completion</span>
              <span className="font-mono font-semibold text-emerald-700 tabular-nums">
                {completionPct}%
              </span>
            </div>
            <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-surface-muted">
              <div
                className="h-full rounded-full bg-emerald-600 transition-all duration-300"
                style={{ width: `${completionPct}%` }}
              />
            </div>
          </div>

          <div className="flex items-center justify-between p-4">
            <div className="min-w-0">
              <div className="text-xs text-ink-muted">Active Resume</div>
              <div className="mt-0.5 truncate text-sm font-medium text-ink">
                {data?.resume_status || 'Primary Active'}
              </div>
            </div>
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
          </div>

          <div className="flex items-center justify-between p-4">
            <div className="min-w-0">
              <div className="text-xs text-ink-muted">Profile Analysis</div>
              <div className="mt-0.5 truncate text-sm font-medium text-ink">
                {data?.ai_profile_analysis_status || 'Verified'}
              </div>
            </div>
            <Badge variant="brand">Active</Badge>
          </div>

          <div className="flex items-center justify-between p-4">
            <div className="min-w-0">
              <div className="text-xs text-ink-muted">Region & Currency</div>
              <div className="mt-0.5 flex items-center gap-1 text-sm font-medium text-ink">
                <IndianRupee className="h-3.5 w-3.5 text-ink-muted" />
                <span>INR (India Default)</span>
              </div>
            </div>
            <Badge variant="neutral" className="font-mono">
              ISO 4217
            </Badge>
          </div>
        </div>

        {activeFields.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 border-t border-line bg-surface-subtle/50 px-4 py-2.5 text-xs">
              <span className="mr-1 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                Your Favorite Fields:
              </span>
              {activeFields.map((cat: string, idx: number) => (
                <Badge key={idx} variant="brand">
                  {cat}
                </Badge>
              ))}
              <Link
                href="/resume"
                className="ml-auto text-xs font-medium text-brand-600 hover:underline"
              >
                Edit on Resume Profile →
              </Link>
            </div>
          )}
      </Card>

      {/* 3. Primary KPI Row + Secondary Metrics Strip */}
      {loading && !data ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
      ) : (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              {
                label: 'Discovered Jobs',
                value: m.total_jobs_discovered ?? 0,
                delta: `+${m.new_jobs_today ?? 0} today`,
                accent: 'text-ink',
              },
              {
                label: 'Strong / Excellent Matches',
                value: m.excellent_matches ?? 0,
                delta: `${m.jobs_matching_profile ?? 0} total matching`,
                accent: 'text-brand-600',
              },
              {
                label: 'Applications Submitted',
                value: m.applications_submitted ?? 0,
                delta: `${m.applications_prepared ?? 0} prepared`,
                accent: 'text-emerald-700',
              },
              {
                label: 'Interviews Scheduled',
                value: m.interviews_scheduled ?? 0,
                delta: `${m.responses_received ?? 0} responses`,
                accent: 'text-amber-700',
              },
            ].map((stat, idx) => (
              <Card key={idx} className="p-4">
                <div className="text-xs font-medium text-ink-muted">
                  {stat.label}
                </div>
                <div className={`mt-2 text-2xl font-semibold tracking-tight ${stat.accent}`}>
                  <AnimatedNumber value={stat.value} />
                </div>
                <div className="mt-1 font-mono text-[11px] text-ink-muted">
                  {stat.delta}
                </div>
              </Card>
            ))}
          </div>

          <Card className="px-4 py-3">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              {[
                { label: 'Recruiters Found', value: m.recruiters_identified ?? 0 },
                { label: 'Recruiters Contacted', value: m.recruiters_contacted ?? 0 },
                { label: 'Pending Follow-ups', value: m.pending_follow_ups ?? 0 },
                { label: 'Rejections Logged', value: m.rejections ?? 0 },
              ].map((item, idx) => (
                <div key={idx} className="flex items-baseline justify-between gap-2">
                  <span className="text-xs text-ink-secondary">{item.label}</span>
                  <span className="font-mono text-sm font-semibold text-ink tabular-nums">
                    {item.value}
                  </span>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {/* 4. Pipeline Progression */}
      {data?.pipeline && data.pipeline.length > 0 && (
        <Card>
          <CardHeader className="flex-row items-center justify-between py-3.5">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-ink-muted" />
              <CardTitle>Pipeline Stages</CardTitle>
            </div>
            <Link
              href="/applications"
              className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline"
            >
              <span>Manage Pipeline</span>
              <ChevronRight className="h-3.5 w-3.5" />
            </Link>
          </CardHeader>
          <CardContent className="p-4">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-5 lg:grid-cols-10">
              {data.pipeline.map((p: any, idx: number) => (
                <div
                  key={idx}
                  className={`flex flex-col justify-between rounded-md border px-2.5 py-2.5 text-center transition-colors ${
                    p.count > 0
                      ? 'border-brand-200 bg-brand-50/60 text-brand-900'
                      : 'border-line bg-surface-subtle/50 text-ink-muted'
                  }`}
                >
                  <span className="truncate text-[10px] font-medium uppercase tracking-wider">
                    {p.stage.replace(/_/g, ' ')}
                  </span>
                  <span className="mt-1 font-mono text-base font-semibold tabular-nums">
                    {p.count}
                  </span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* 5. Human-in-the-Loop Approval Queues */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex-row items-center justify-between py-3.5">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-amber-600" />
              <CardTitle>Applications Awaiting Approval</CardTitle>
            </div>
            <Badge variant="warning" className="font-mono tabular-nums">
              {data?.pending_application_approvals?.length || 0} Ready
            </Badge>
          </CardHeader>
          <CardContent className="p-4">
            {!data?.pending_application_approvals?.length ? (
              <EmptyState
                title="No pending applications"
                description="Prepared applications requiring review will appear here."
                className="py-8"
              />
            ) : (
              <div className="divide-y divide-line rounded-md border border-line">
                {data.pending_application_approvals.map((app: any) => (
                  <div
                    key={app.id}
                    className="flex flex-col gap-2 p-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0">
                      <div className="truncate text-sm font-medium text-ink">
                        {app.job?.title}
                      </div>
                      <div className="text-xs text-ink-muted">
                        {app.job?.company_name} · {app.mode} mode
                      </div>
                    </div>
                    <Button
                      variant="success"
                      size="xs"
                      onClick={() => {
                        setSelectedApp(app);
                        setActiveModal('application');
                      }}
                    >
                      Review & Submit
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between py-3.5">
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-brand-600" />
              <CardTitle>Outreach Drafts Awaiting Approval</CardTitle>
            </div>
            <Badge variant="brand" className="font-mono tabular-nums">
              {data?.pending_outreach_approvals?.length || 0} Drafts
            </Badge>
          </CardHeader>
          <CardContent className="p-4">
            {!data?.pending_outreach_approvals?.length ? (
              <EmptyState
                title="No outreach drafts queued"
                description="Drafted recruiter and founder messages awaiting approval appear here."
                className="py-8"
              />
            ) : (
              <div className="divide-y divide-line rounded-md border border-line">
                {data.pending_outreach_approvals.map((out: any) => (
                  <div
                    key={out.id}
                    className="flex flex-col gap-2 p-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0">
                      <div className="truncate text-sm font-medium text-ink">
                        {out.recruiter?.full_name}
                      </div>
                      <div className="text-xs text-ink-muted">
                        {out.recruiter?.company_name} · {out.channel}
                      </div>
                    </div>
                    <Button
                      variant="primary"
                      size="xs"
                      onClick={() => {
                        setSelectedRecruiter(out.recruiter);
                        setActiveModal('outreach');
                      }}
                    >
                      Review & Send
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* 6. Job Match Stream (Grid / Rapid Triage) */}
      <section className="space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold tracking-tight text-ink">
              Top Matching Opportunities
            </h2>
            <p className="text-xs text-ink-muted">
              Curated from Greenhouse, Lever, Ashby, and verified India tech streams.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <div className="inline-flex rounded-md border border-line bg-surface-subtle p-0.5">
              <button
                type="button"
                onClick={() => setViewMode('grid')}
                className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                  viewMode === 'grid'
                    ? 'bg-surface text-ink shadow-card'
                    : 'text-ink-secondary hover:text-ink'
                }`}
              >
                <LayoutGrid className="h-3.5 w-3.5" />
                <span>Grid</span>
              </button>
              <button
                type="button"
                onClick={() => setViewMode('tinder')}
                className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                  viewMode === 'tinder'
                    ? 'bg-surface text-ink shadow-card'
                    : 'text-ink-secondary hover:text-ink'
                }`}
              >
                <Layers className="h-3.5 w-3.5" />
                <span>Swipe Triage</span>
              </button>
            </div>

            <Link
              href="/recommended"
              className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline"
            >
              <span>All Matches</span>
              <ChevronRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>

        <TransitionPanel activeKey={viewMode}>
          {viewMode === 'tinder' ? (
            <div className="py-2">
              <TinderJobSwiper
                jobs={
                  tinderJobs.length > 0
                    ? tinderJobs
                    : (data?.best_matching_jobs || []).map((mItem: any) => ({
                        ...mItem.job,
                        match_score: mItem.overall_score,
                        match_category: mItem.category,
                      }))
                }
                onApply={(j) => handleAction('prepare', j)}
                onSuperLike={(j) => handleAction('prepare', j)}
                onReject={() => {}}
                onViewDetails={(j) => handleAction('view', j)}
              />
            </div>
          ) : !data?.best_matching_jobs?.length ? (
            <EmptyState
              title="No matched jobs yet"
              description="Run discovery to pull fresh listings and score them against your profile."
              action={
                <Button variant="primary" size="sm" onClick={handleDiscoverNow}>
                  <Search className="h-3.5 w-3.5" />
                  <span>Run Discovery</span>
                </Button>
              }
            />
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {data.best_matching_jobs.map((mItem: any) => (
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
        </TransitionPanel>
      </section>

      {/* 7. Daily Autonomous Activity Log */}
      {data?.daily_activity && data.daily_activity.length > 0 && (
        <Card>
          <CardHeader className="flex-row items-center justify-between py-3.5">
            <div className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-ink-muted" />
              <CardTitle>Autonomous Activity Log</CardTitle>
            </div>
            <span className="font-mono text-[11px] text-ink-muted">24/7 Schedule</span>
          </CardHeader>
          <CardContent className="p-0">
            <div className="divide-y divide-line">
              {data.daily_activity.map((act: any, idx: number) => (
                <div
                  key={idx}
                  className="flex flex-col gap-1.5 px-5 py-3 text-xs sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="font-mono text-ink-muted tabular-nums">
                      {act.time}
                    </span>
                    <Badge
                      variant={
                        act.phase === 'Morning'
                          ? 'warning'
                          : act.phase === 'Afternoon'
                          ? 'brand'
                          : 'neutral'
                      }
                    >
                      {act.phase}
                    </Badge>
                    <span className="font-medium text-ink">{act.action}</span>
                    {act.details && (
                      <span className="hidden text-ink-secondary sm:inline">
                        — {act.details}
                      </span>
                    )}
                  </div>
                  <span className="font-mono text-[11px] text-emerald-700">
                    Completed
                  </span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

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
    </PageContainer>
  );
}
