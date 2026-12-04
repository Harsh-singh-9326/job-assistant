'use client';

import React, { useEffect, useState } from 'react';
import { Sparkles, RotateCw } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import JobCard from '@/components/JobCard';
import {
  JobDetailModal,
  ApplicationModal,
  RecruiterOutreachModal,
  ResumeModal,
} from '@/components/Modals';
import {
  PageContainer,
  PageHeader,
  Button,
  EmptyState,
  Skeleton,
} from '@/components/ui';

export default function RecommendedPage() {
  const [matches, setMatches] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [category, setCategory] = useState('');
  const [evaluating, setEvaluating] = useState(false);

  const [activeModal, setActiveModal] = useState<string | null>(null);
  const [selectedJob, setSelectedJob] = useState<any>(null);
  const [selectedApp, setSelectedApp] = useState<any>(null);
  const [selectedRecruiter, setSelectedRecruiter] = useState<any>(null);
  const [selectedResume, setSelectedResume] = useState<any>(null);

  const loadMatches = async () => {
    try {
      setLoading(true);
      const res = await api.getMatches({ category });
      setMatches(res.items || []);
      setTotal(res.total || 0);
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMatches();
  }, [category]);

  const handleEvaluateAll = async () => {
    try {
      setEvaluating(true);
      const evalRes = await fetch('/api/v1/matches/evaluate-all', {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${localStorage.getItem('token') || ''}`,
        },
      }).then((r) => r.json());
      toast.success(
        `Evaluated ${evalRes.evaluated_count ?? 0} active jobs against your profile`
      );
      loadMatches();
    } catch (e: any) {
      toast.error('Evaluation failed', { description: e.message });
    } finally {
      setEvaluating(false);
    }
  };

  const handleAction = async (action: string, job: any) => {
    setSelectedJob(job);
    if (action === 'view') {
      setActiveModal('job_detail');
    } else if (action === 'optimize' || action === 'cover_letter') {
      try {
        setSelectedResume(null);
        setActiveModal('resume');
        const resumeRes = await api.optimizeResume(job.id);
        setSelectedResume(resumeRes);
        loadMatches();
      } catch (e: any) {
        toast.error('Resume tailoring failed', { description: e.message });
        setActiveModal(null);
      }
    } else if (action === 'prepare') {
      try {
        const appRes = await api.prepareApplication(job.id, 'assisted');
        setSelectedApp(appRes);
        setActiveModal('application');
        loadMatches();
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

  return (
    <PageContainer>
      <PageHeader
        eyebrow="Compatibility Matrix"
        title="Recommended Matches"
        description="Semantic 0–100 compatibility scoring across technical stack, cloud infrastructure, and seniority fit."
        actions={
          <>
            <Button
              variant="outline"
              size="icon"
              onClick={loadMatches}
              aria-label="Refresh matches"
            >
              <RotateCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={handleEvaluateAll}
              disabled={evaluating}
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>{evaluating ? 'Scoring Jobs…' : 'Evaluate All Active Jobs'}</span>
            </Button>
          </>
        }
      />

      {/* Category Filter */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex flex-wrap gap-1 rounded-md border border-line bg-surface-subtle p-1">
          {[
            { id: '', label: 'All Tiers' },
            { id: 'Excellent', label: 'Excellent (90–100)' },
            { id: 'Strong', label: 'Strong (75–89)' },
            { id: 'Potential', label: 'Potential (60–74)' },
          ].map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setCategory(item.id)}
              className={`rounded px-3 py-1 text-xs font-medium transition-colors ${
                category === item.id
                  ? 'bg-surface text-ink shadow-card'
                  : 'text-ink-secondary hover:text-ink'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
        <span className="font-mono text-xs text-ink-muted tabular-nums">
          {matches.length} of {total} scored
        </span>
      </div>

      {loading && matches.length === 0 ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-36 w-full" />
          ))}
        </div>
      ) : matches.length === 0 ? (
        <EmptyState
          icon={<Sparkles className="h-5 w-5" />}
          title="No scored matches in this tier"
          description="Click Evaluate All Active Jobs to score discovered opportunities against your profile."
          action={
            <Button variant="primary" size="sm" onClick={handleEvaluateAll}>
              Evaluate All Active Jobs
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {matches.map((matchItem) => (
            <JobCard
              key={matchItem.id}
              job={matchItem.job}
              matchScore={matchItem.overall_score}
              matchCategory={matchItem.category}
              onViewJob={(j) => handleAction('view', j)}
              onOptimizeResume={(j) => handleAction('optimize', j)}
              onPrepareApplication={(j) => handleAction('prepare', j)}
              onFindRecruiter={(j) => handleAction('find_recruiter', j)}
            />
          ))}
        </div>
      )}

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
          onRefresh={loadMatches}
        />
      )}
      {activeModal === 'outreach' && (
        <RecruiterOutreachModal
          recruiter={selectedRecruiter}
          onClose={() => setActiveModal(null)}
          onRefresh={loadMatches}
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
