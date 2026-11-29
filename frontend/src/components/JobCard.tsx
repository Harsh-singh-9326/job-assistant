'use client';

import React from 'react';
import { Briefcase, Building2 } from 'lucide-react';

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

export default function JobCard({ job }: JobCardProps) {
  return (
    <div className="bg-white rounded-xl border border-slate-200/90 p-3.5 sm:p-4 shadow-sm hover:border-blue-400 hover:shadow-md transition-all flex items-center justify-between gap-3">
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <Briefcase className="w-4 h-4 text-blue-600 flex-shrink-0" />
          <h3 className="font-bold text-slate-900 text-sm sm:text-base leading-snug truncate" title={job.title}>
            {job.title}
          </h3>
        </div>
        <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-600 mt-1 pl-6 truncate">
          <Building2 className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
          <span className="truncate" title={job.company_name}>{job.company_name}</span>
        </div>
      </div>
    </div>
  );
}
