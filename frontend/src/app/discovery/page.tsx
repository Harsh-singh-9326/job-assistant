'use client';

import React, { useEffect, useState } from 'react';
import { Search, Filter, Play, RotateCw, Globe, Sparkles } from 'lucide-react';
import { api } from '@/lib/api';
import JobCard from '@/components/JobCard';
import {
  JobDetailModal,
  ApplicationModal,
  RecruiterOutreachModal,
  ResumeModal
} from '@/components/Modals';

export default function JobDiscoveryPage() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [source, setSource] = useState('');
  const [workType, setWorkType] = useState('');
  const [discovering, setDiscovering] = useState(false);
  const [crawlingAts, setCrawlingAts] = useState(false);
  const [optimizing, setOptimizing] = useState(false);

  // Modals state
  const [activeModal, setActiveModal] = useState<string | null>(null);
  const [selectedJob, setSelectedJob] = useState<any>(null);
  const [selectedApp, setSelectedApp] = useState<any>(null);
  const [selectedRecruiter, setSelectedRecruiter] = useState<any>(null);
  const [selectedResume, setSelectedResume] = useState<any>(null);

  const loadJobs = async () => {
    try {
      setLoading(true);
      const res = await api.getJobs({ search, source, work_type: workType });
      setJobs(res.items || []);
      setTotal(res.total || 0);
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
  }, [source, workType]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadJobs();
  };

  const triggerDiscovery = async () => {
    try {
      setDiscovering(true);
      const res = await api.triggerDiscovery();
      alert(`Autonomous Job Discovery complete! Found ${res.discovered_count} new opportunities (${res.duplicate_count} duplicates skipped).`);
      loadJobs();
    } catch (e: any) {
      alert(`Discovery error: ${e.message}`);
    } finally {
      setDiscovering(false);
    }
  };

  const triggerAtsCrawl = async () => {
    try {
      setCrawlingAts(true);
      const res = await api.crawlJobs();
      alert(`Multi-source ATS Crawl complete!\nTotal jobs checked: ${res.total_crawled}\nNew 0-2y DevOps jobs added: ${res.new_jobs_added}\nRefreshed: ${res.jobs_refreshed}`);
      loadJobs();
    } catch (e: any) {
      alert(`Crawl error: ${e.message}`);
    } finally {
      setCrawlingAts(false);
    }
  };

  const handleAction = async (action: string, job: any) => {
    setSelectedJob(job);
    if (action === 'view') {
      setActiveModal('job_detail');
    } else if (action === 'analyze') {
      try {
        const evalRes = await api.evaluateJob(job.id);
        alert(`Compatibility Score: ${evalRes.overall_score}% (${evalRes.category})\nRationale: ${evalRes.match_rationale}`);
        loadJobs();
      } catch (e: any) {
        alert(e.message);
      }
    } else if (action === 'optimize' || action === 'cover_letter') {
      try {
        setOptimizing(true);
        setActiveModal('resume');
        const resumeRes = await api.optimizeResume(job.id);
        setSelectedResume(resumeRes);
        loadJobs();
      } catch (e: any) {
        alert(e.message);
        setActiveModal(null);
      } finally {
        setOptimizing(false);
      }
    } else if (action === 'prepare') {
      try {
        const appRes = await api.prepareApplication(job.id, 'assisted');
        setSelectedApp(appRes);
        setActiveModal('application');
        loadJobs();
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
          <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">Autonomous Job Discovery Engine</h1>
          <p className="text-xs text-slate-500 mt-1">
            Aggregating jobs across LinkedIn, Indeed, Naukri, Foundit, Wellfound, and Career Pages with SHA-256 deduplication.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={triggerAtsCrawl}
            disabled={crawlingAts}
            className="w-full sm:w-auto justify-center px-4 py-2.5 rounded-xl bg-emerald-600 text-white font-bold text-xs hover:bg-emerald-700 transition flex items-center gap-2 shadow-sm disabled:opacity-50"
          >
            <Sparkles className={`w-3.5 h-3.5 ${crawlingAts ? 'animate-spin' : ''}`} />
            <span>{crawlingAts ? 'Crawling ATS & Streams...' : 'Crawl 0-2y India & Remote DevOps'}</span>
          </button>
          <button
            onClick={triggerDiscovery}
            disabled={discovering}
            className="w-full sm:w-auto justify-center px-4 py-2.5 rounded-xl bg-blue-600 text-white font-bold text-xs hover:bg-blue-700 transition flex items-center gap-2 shadow-sm disabled:opacity-50"
          >
            <Play className={`w-3.5 h-3.5 ${discovering ? 'animate-spin' : ''}`} />
            <span>{discovering ? 'Crawling Portals...' : 'Run Discovery Cycle'}</span>
          </button>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col md:flex-row items-stretch md:items-center gap-3">
        <form onSubmit={handleSearchSubmit} className="flex-1 w-full relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by title, AWS, Linux, Kubernetes, or company..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </form>

        <div className="flex flex-wrap sm:flex-nowrap items-center gap-2 w-full md:w-auto">
          <select
            value={source}
            onChange={(e) => setSource(e.target.value)}
            className="flex-1 sm:flex-none p-2 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-700 font-medium"
          >
            <option value="">All Sources</option>
            <option value="linkedin">LinkedIn</option>
            <option value="indeed">Indeed</option>
            <option value="career_pages">Career Pages</option>
            <option value="wellfound">Wellfound</option>
          </select>

          <select
            value={workType}
            onChange={(e) => setWorkType(e.target.value)}
            className="flex-1 sm:flex-none p-2 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-700 font-medium"
          >
            <option value="">All Work Types</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="on-site">On-site</option>
          </select>

          <button
            onClick={loadJobs}
            className="p-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl transition flex-shrink-0"
            title="Refresh"
          >
            <RotateCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Results Header */}
      <div className="text-xs text-slate-500 font-medium">
        Showing <strong className="text-slate-800">{jobs.length}</strong> of <strong className="text-slate-800">{total}</strong> discovered jobs
      </div>

      {/* Job Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {jobs.map((job) => (
          <JobCard
            key={job.id}
            job={job}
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
          onRefresh={loadJobs}
        />
      )}
      {activeModal === 'outreach' && (
        <RecruiterOutreachModal
          recruiter={selectedRecruiter}
          onClose={() => setActiveModal(null)}
          onRefresh={loadJobs}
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
