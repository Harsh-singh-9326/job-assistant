'use client';

import React, { useEffect, useState } from 'react';
import { Sparkles, Filter, RotateCw, CheckCircle2 } from 'lucide-react';
import { api } from '@/lib/api';
import JobCard from '@/components/JobCard';
import {
  JobDetailModal,
  ApplicationModal,
  RecruiterOutreachModal,
  ResumeModal
} from '@/components/Modals';

export default function RecommendedPage() {
  const [matches, setMatches] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [category, setCategory] = useState('');
  const [evaluating, setEvaluating] = useState(false);

  // Modals state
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
      const res = await api.evaluateJob(''); // triggers evaluate-all in backend
      const evalRes = await fetch('/api/v1/matches/evaluate-all', {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${localStorage.getItem('token') || ''}` }
      }).then(r => r.json());
      alert(`AI Match Evaluation complete across ${evalRes.evaluated_count} active jobs!`);
      loadMatches();
    } catch (e: any) {
      alert(`Evaluation error: ${e.message}`);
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
        const resumeRes = await api.optimizeResume(job.id);
        setSelectedResume(resumeRes);
        setActiveModal('resume');
        loadMatches();
      } catch (e: any) {
        alert(e.message);
      }
    } else if (action === 'prepare') {
      try {
        const appRes = await api.prepareApplication(job.id, 'assisted');
        setSelectedApp(appRes);
        setActiveModal('application');
        loadMatches();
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

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-7xl mx-auto w-full">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
            <Sparkles className="w-5 sm:w-6 h-5 sm:h-6 text-amber-500" />
            <span>AI Job Compatibility Matching Engine</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Semantic compatibility scoring (0–100) evaluating technical skills, AWS, Linux, containerization, and transferable domain experience.
          </p>
        </div>

        <button
          onClick={handleEvaluateAll}
          disabled={evaluating}
          className="w-full sm:w-auto justify-center px-4 py-2.5 rounded-xl bg-indigo-600 text-white font-bold text-xs hover:bg-indigo-700 transition flex items-center gap-2 shadow-sm disabled:opacity-50"
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>{evaluating ? 'Analyzing Matrix...' : 'Evaluate All Active Jobs'}</span>
        </button>
      </div>

      {/* Category Filter Pills */}
      <div className="flex flex-wrap items-center gap-2 text-xs">
        {[
          { id: '', label: 'All Opportunities' },
          { id: 'Excellent', label: 'Excellent Match (90-100)' },
          { id: 'Strong', label: 'Strong Match (75-89)' },
          { id: 'Potential', label: 'Potential Match (60-74)' },
        ].map((pill) => (
          <button
            key={pill.id}
            onClick={() => setCategory(pill.id)}
            className={`px-3 py-1.5 rounded-xl font-semibold transition ${
              category === pill.id
                ? 'bg-blue-600 text-white shadow-sm'
                : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'
            }`}
          >
            {pill.label}
          </button>
        ))}
      </div>

      {/* Matches Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {matches.map((matchItem) => (
          <div key={matchItem.id} className="space-y-2">
            <JobCard
              job={matchItem.job}
              matchScore={matchItem.overall_score}
              matchCategory={matchItem.category}
              onViewJob={(j) => handleAction('view', j)}
              onAnalyzeJob={() => {}}
              onOptimizeResume={(j) => handleAction('optimize', j)}
              onGenerateCoverLetter={(j) => handleAction('cover_letter', j)}
              onPrepareApplication={(j) => handleAction('prepare', j)}
              onFindRecruiter={(j) => handleAction('find_recruiter', j)}
              onContactRecruiter={(j) => handleAction('contact', j)}
            />
            {/* Rationale Snippet */}
            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/60 text-xs text-slate-600 space-y-1">
              <div className="font-bold text-slate-800 flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 text-blue-600" />
                <span>AI Matching Rationale:</span>
              </div>
              <p className="leading-relaxed">{matchItem.match_rationale}</p>
              {matchItem.transferable_skills?.length > 0 && (
                <div className="text-[11px] text-indigo-700 font-medium">
                  Transferable: {matchItem.transferable_skills.join(' &bull; ')}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Modals */}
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
    </div>
  );
}
