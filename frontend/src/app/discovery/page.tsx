'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Search, Play, RotateCw, Radar, Mail } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import {
  INDIAN_CITIES,
  loadCareerPreferences,
  syncPreferencesFromProfile,
} from '@/lib/preferences';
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
  Card,
  Button,
  Input,
  Select,
  EmptyState,
  Skeleton,
} from '@/components/ui';

export default function JobDiscoveryPage() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [source, setSource] = useState('');
  const [workType, setWorkType] = useState('');
  const [discovering, setDiscovering] = useState(false);
  const [crawlingAts, setCrawlingAts] = useState(false);
  const [ingestingAlerts, setIngestingAlerts] = useState(false);
  const [favoriteFields, setFavoriteFields] = useState<string[]>([]);
  const [preferredLocation, setPreferredLocation] = useState('Mumbai');
  const [cityFilter, setCityFilter] = useState('');

  useEffect(() => {
    const local = loadCareerPreferences();
    setFavoriteFields(local.favoriteFields);
    if (local.preferredLocation) setPreferredLocation(local.preferredLocation);

    // Pull live /resume profile as the authoritative source of truth
    api
      .getProfile()
      .then((prof) => {
        if (!prof) return;
        const synced = syncPreferencesFromProfile(prof);
        setFavoriteFields(synced.favoriteFields);
        if (synced.preferredLocation) setPreferredLocation(synced.preferredLocation);
      })
      .catch(() => null);
  }, []);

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
      const targetCity = cityFilter || preferredLocation || 'India';
      const res = await api.triggerDiscovery({
        keywords: favoriteFields.length > 0 ? favoriteFields : undefined,
        location: targetCity,
      });
      toast.success(`Discovery complete (${targetCity}): ${res.discovered_count} new jobs`, {
        description: `${res.duplicate_count} duplicate listings skipped.`,
      });
      loadJobs();
    } catch (e: any) {
      toast.error('Discovery failed', { description: e.message });
    } finally {
      setDiscovering(false);
    }
  };

  const triggerAlertIngest = async () => {
    try {
      setIngestingAlerts(true);
      const res = await api.ingestJobAlerts();
      toast.success(res.message || 'Email job alerts ingested');
      loadJobs();
    } catch (e: any) {
      toast.error('Alert ingestion failed', { description: e.message });
    } finally {
      setIngestingAlerts(false);
    }
  };

  const triggerAtsCrawl = async () => {
    try {
      setCrawlingAts(true);
      const res = await api.crawlJobs();
      toast.success(`ATS crawl complete: ${res.new_jobs_added} added`, {
        description: `Checked ${res.total_crawled} listings, refreshed ${res.jobs_refreshed}.`,
      });
      loadJobs();
    } catch (e: any) {
      toast.error('ATS crawl failed', { description: e.message });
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
        toast.success(
          `Compatibility: ${Math.round(evalRes.overall_score)}% (${evalRes.category})`,
          { description: evalRes.match_rationale }
        );
        loadJobs();
      } catch (e: any) {
        toast.error('Evaluation failed', { description: e.message });
      }
    } else if (action === 'optimize' || action === 'cover_letter') {
      try {
        setSelectedResume(null);
        setActiveModal('resume');
        const resumeRes = await api.optimizeResume(job.id);
        setSelectedResume(resumeRes);
        loadJobs();
      } catch (e: any) {
        toast.error('Resume optimization failed', { description: e.message });
        setActiveModal(null);
      }
    } else if (action === 'prepare') {
      try {
        const appRes = await api.prepareApplication(job.id, 'assisted');
        setSelectedApp(appRes);
        setActiveModal('application');
        loadJobs();
      } catch (e: any) {
        toast.error('Failed to prepare application', { description: e.message });
      }
    } else if (action === 'find_recruiter' || action === 'contact') {
      try {
        const recs = await api.findRecruitersForJob(job.id);
        if (recs && recs.length > 0) {
          setSelectedRecruiter(recs[0]);
          setActiveModal('outreach');
        } else {
          toast.info('No recruiter contacts found for this posting yet.');
        }
      } catch (e: any) {
        toast.error('Recruiter lookup failed', { description: e.message });
      }
    }
  };

  return (
    <PageContainer>
      <PageHeader
        eyebrow={
          favoriteFields.length > 0
            ? `Tailored Stream · ${favoriteFields.join(' · ')}`
            : 'Discovery Engine'
        }
        title="Job Stream"
        description="Ban-safe aggregation across LinkedIn, Naukri, Indeed (via JSearch/SerpAPI), direct ATS boards, and your job-alert emails."
        actions={
          <>
            <Button
              variant="outline"
              size="sm"
              onClick={triggerAlertIngest}
              disabled={ingestingAlerts}
            >
              <Mail className={`h-3.5 w-3.5 ${ingestingAlerts ? 'animate-spin' : ''}`} />
              <span>{ingestingAlerts ? 'Syncing Alerts…' : 'Sync Email Alerts'}</span>
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={triggerAtsCrawl}
              disabled={crawlingAts}
            >
              <Radar className={`h-3.5 w-3.5 ${crawlingAts ? 'animate-spin' : ''}`} />
              <span>{crawlingAts ? 'Crawling ATS…' : 'Crawl ATS Boards'}</span>
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={triggerDiscovery}
              disabled={discovering}
            >
              <Play className={`h-3.5 w-3.5 ${discovering ? 'animate-spin' : ''}`} />
              <span>{discovering ? 'Scanning…' : 'Run Discovery'}</span>
            </Button>
          </>
        }
      />

      {favoriteFields.length === 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-brand-200 bg-brand-50/50 px-4 py-2.5 text-xs text-brand-900">
          <span>
            Add your target job roles and city on your Resume Profile to personalize this Job Stream.
          </span>
          <Link href="/resume" className="font-semibold text-brand-700 hover:underline">
            Edit Resume Profile →
          </Link>
        </div>
      )}

      {/* Filter Bar */}
      <Card className="p-3.5">
        <div className="flex flex-col gap-2.5 md:flex-row md:items-center">
          <form onSubmit={handleSearchSubmit} className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
            <Input
              type="text"
              placeholder="Search by role, skill, or company…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </form>

          <div className="flex flex-wrap items-center gap-2 sm:flex-nowrap">
            <Select
              value={source}
              onChange={(e) => setSource(e.target.value)}
              aria-label="Filter by source"
              className="flex-1 sm:w-44"
            >
              <option value="">All Sources</option>
              <option value="linkedin">LinkedIn</option>
              <option value="naukri">Naukri</option>
              <option value="indeed">Indeed</option>
              <option value="google_jobs">Google Jobs / JSearch</option>
              <option value="career_pages">Direct ATS Boards</option>
              <option value="wellfound">Wellfound</option>
            </Select>

            <Select
              value={cityFilter}
              onChange={(e) => setCityFilter(e.target.value)}
              aria-label="Filter by Indian city"
              className="flex-1 sm:w-44"
            >
              <option value="">My City ({preferredLocation})</option>
              {INDIAN_CITIES.map((city) => (
                <option key={city} value={city}>
                  {city}
                </option>
              ))}
            </Select>

            <Select
              value={workType}
              onChange={(e) => setWorkType(e.target.value)}
              aria-label="Filter by work type"
              className="flex-1 sm:w-36"
            >
              <option value="">All Work Modes</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="on-site">On-site</option>
            </Select>

            <Button
              variant="outline"
              size="icon"
              onClick={loadJobs}
              title="Refresh listings"
              aria-label="Refresh listings"
            >
              <RotateCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </Button>
          </div>
        </div>
      </Card>

      {/* Results Count */}
      <div className="text-xs text-ink-muted font-mono tabular-nums">
        Showing <strong className="text-ink">{jobs.length}</strong> of{' '}
        <strong className="text-ink">{total}</strong> opportunities
      </div>

      {/* Results Grid */}
      {loading && jobs.length === 0 ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-36 w-full" />
          ))}
        </div>
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={<Search className="h-5 w-5" />}
          title="No jobs match your filters"
          description="Try clearing your search filters or run a fresh discovery cycle."
          action={
            <Button variant="primary" size="sm" onClick={triggerDiscovery}>
              Run Discovery
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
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
    </PageContainer>
  );
}
