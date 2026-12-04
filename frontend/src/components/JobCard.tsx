'use client';

import React from 'react';
import {
  Building2,
  MapPin,
  FileText,
  Send,
  Users,
  Eye,
  Sparkles,
  ExternalLink,
} from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';

interface JobCardProps {
  job: any;
  matchScore?: number;
  matchCategory?: string;
  onViewJob?: (job: any) => void;
  onAnalyzeJob?: (job: any) => void;
  onOptimizeResume?: (job: any) => void;
  onGenerateCoverLetter?: (job: any) => void;
  onPrepareApplication?: (job: any) => void;
  onFindRecruiter?: (job: any) => void;
  onContactRecruiter?: (job: any) => void;
}

export default function JobCard({
  job,
  matchScore,
  matchCategory,
  onViewJob,
  onAnalyzeJob,
  onOptimizeResume,
  onPrepareApplication,
  onFindRecruiter,
}: JobCardProps) {
  const score =
    typeof matchScore === 'number'
      ? Math.round(matchScore)
      : typeof job?.match_score === 'number'
      ? Math.round(job.match_score)
      : null;

  const scoreVariant =
    score === null
      ? 'neutral'
      : score >= 85
      ? 'success'
      : score >= 70
      ? 'brand'
      : 'warning';

  const hasActions =
    onViewJob ||
    onAnalyzeJob ||
    onOptimizeResume ||
    onPrepareApplication ||
    onFindRecruiter;

  return (
    <article className="group flex flex-col justify-between rounded-lg border border-line bg-surface p-4 shadow-card transition-all duration-150 hover:border-line-strong hover:shadow-card-hover">
      <div>
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <h3
              className="truncate text-sm font-semibold text-ink group-hover:text-brand-600 transition-colors"
              title={job?.title}
            >
              {job?.title || 'Untitled Role'}
            </h3>
            <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-secondary">
              <span className="inline-flex items-center gap-1 font-medium text-ink">
                <Building2 className="h-3.5 w-3.5 text-ink-muted shrink-0" />
                <span className="truncate max-w-[180px]">
                  {job?.company_name || 'Company'}
                </span>
              </span>
              {job?.location && (
                <span className="inline-flex items-center gap-1 text-ink-muted">
                  <MapPin className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate max-w-[150px]">{job.location}</span>
                </span>
              )}
            </div>
          </div>

          {score !== null && (
            <div className="flex shrink-0 flex-col items-end gap-1">
              <Badge variant={scoreVariant} className="font-mono tabular-nums">
                {score}% fit
              </Badge>
              {matchCategory && (
                <span className="text-[11px] text-ink-muted">{matchCategory}</span>
              )}
            </div>
          )}
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          {job?.source_platform && (
            <Badge variant="neutral" className="capitalize">
              {job.source_platform}
            </Badge>
          )}
          {job?.work_mode && (
            <Badge variant="outline" className="capitalize">
              {job.work_mode}
            </Badge>
          )}
          {job?.salary_display && (
            <Badge variant="neutral" className="font-mono tabular-nums">
              {job.salary_display}
            </Badge>
          )}
          {job?.application_url && (
            <a
              href={job.application_url}
              target="_blank"
              rel="noreferrer"
              className="ml-auto inline-flex items-center gap-1 text-xs text-ink-muted hover:text-brand-600 transition-colors"
            >
              <span>Listing</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>
      </div>

      {hasActions && (
        <div className="mt-4 flex flex-wrap items-center gap-1.5 border-t border-line pt-3">
          {onViewJob && (
            <Button variant="outline" size="xs" onClick={() => onViewJob(job)}>
              <Eye className="h-3.5 w-3.5" />
              <span>Details</span>
            </Button>
          )}
          {onAnalyzeJob && (
            <Button variant="ghost" size="xs" onClick={() => onAnalyzeJob(job)}>
              <Sparkles className="h-3.5 w-3.5" />
              <span>Score</span>
            </Button>
          )}
          {onOptimizeResume && (
            <Button
              variant="ghost"
              size="xs"
              onClick={() => onOptimizeResume(job)}
            >
              <FileText className="h-3.5 w-3.5" />
              <span>Tailor CV</span>
            </Button>
          )}
          {onFindRecruiter && (
            <Button
              variant="ghost"
              size="xs"
              onClick={() => onFindRecruiter(job)}
            >
              <Users className="h-3.5 w-3.5" />
              <span>Recruiter</span>
            </Button>
          )}
          {onPrepareApplication && (
            <Button
              variant="primary"
              size="xs"
              className="ml-auto"
              onClick={() => onPrepareApplication(job)}
            >
              <Send className="h-3.5 w-3.5" />
              <span>Prepare</span>
            </Button>
          )}
        </div>
      )}
    </article>
  );
}
