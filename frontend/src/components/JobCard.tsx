'use client';

import React from 'react';
import {
  Building2,
  MapPin,
  Briefcase,
  IndianRupee,
  Globe,
  Sparkles,
  FileCheck2,
  Send,
  Users,
  Eye,
  Mail,
  ExternalLink
} from 'lucide-react';

interface JobCardProps {
  job: any;
  matchScore?: number;
  matchCategory?: string;
  onViewJob: (job: any) => void;
  onAnalyzeJob: (job: any) => void;
  onOptimizeResume: (job: any) => void;
  onGenerateCoverLetter: (job: any) => void;
  onPrepareApplication: (job: any) => void;
  onFindRecruiter: (job: any) => void;
  onContactRecruiter: (job: any) => void;
}

export default function JobCard({
  job,
  matchScore,
  matchCategory,
  onViewJob,
  onAnalyzeJob,
  onOptimizeResume,
  onGenerateCoverLetter,
  onPrepareApplication,
  onFindRecruiter,
  onContactRecruiter,
}: JobCardProps) {
  // Score badge color
  const getScoreBadge = (score: number) => {
    if (score >= 90) return 'bg-emerald-50 text-emerald-700 border-emerald-200';
    if (score >= 75) return 'bg-blue-50 text-blue-700 border-blue-200';
    if (score >= 60) return 'bg-amber-50 text-amber-700 border-amber-200';
    return 'bg-slate-50 text-slate-600 border-slate-200';
  };

  const score = matchScore ?? (job.matches && job.matches[0]?.overall_score);
  const category = matchCategory ?? (job.matches && job.matches[0]?.category) ?? 'Unanalyzed';

  return (
    <div className="bg-white rounded-xl border border-slate-200/80 p-4 sm:p-5 shadow-sm hover:shadow-md transition-all duration-200 flex flex-col justify-between">
      <div>
        {/* Header: Title & Match Score Badge */}
        <div className="flex items-start justify-between gap-2.5 mb-2">
          <div className="min-w-0 flex-1">
            <h3 className="font-bold text-slate-900 text-sm sm:text-base leading-snug hover:text-blue-600 transition break-words">
              {job.title}
            </h3>
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 mt-1 truncate">
              <Building2 className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
              <span className="truncate">{job.company_name}</span>
            </div>
          </div>

          {score !== undefined && (
            <div className={`px-2.5 py-1 rounded-full border text-xs font-bold flex items-center gap-1 ${getScoreBadge(score)} flex-shrink-0`}>
              <Sparkles className="w-3 h-3" />
              <span>{score}%</span>
              <span className="text-[10px] font-normal opacity-90 hidden sm:inline">({category})</span>
            </div>
          )}
        </div>

        {/* Key Attributes Line */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px] text-slate-600 my-3 bg-slate-50/80 p-2.5 rounded-lg border border-slate-100">
          <div className="flex items-center gap-1">
            <MapPin className="w-3 h-3 text-slate-400 flex-shrink-0" />
            <span className="truncate">{job.location || 'Remote'}</span>
          </div>
          <div className="flex items-center gap-1">
            <Briefcase className="w-3 h-3 text-slate-400 flex-shrink-0" />
            <span className="capitalize">{job.work_type} &bull; {job.experience_min ? `${job.experience_min}+ yrs` : 'Entry / Any'}</span>
          </div>
          <div className="flex items-center gap-1">
            <IndianRupee className="w-3 h-3 text-emerald-600 flex-shrink-0" />
            <span className="truncate text-emerald-700 font-semibold" title={job.salary_display_inr || 'Competitive / Not Disclosed'}>
              {job.salary_display_inr || (job.salary_min ? `₹${(job.salary_min * 85.5).toLocaleString('en-IN', { maximumFractionDigits: 0 })} / yr` : 'Competitive')}
            </span>
          </div>
          <div className="flex items-center gap-1">
            <Globe className="w-3 h-3 text-slate-400 flex-shrink-0" />
            <span className="capitalize font-medium text-blue-600">{job.source}</span>
          </div>
        </div>

        {/* Required Skills Badges */}
        {job.required_skills && job.required_skills.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mb-4">
            {job.required_skills.slice(0, 6).map((skill: string, idx: number) => (
              <span
                key={idx}
                className="text-[10px] font-medium bg-slate-100 text-slate-700 px-2 py-0.5 rounded-md border border-slate-200"
              >
                {skill}
              </span>
            ))}
            {job.required_skills.length > 6 && (
              <span className="text-[10px] text-slate-500 self-center">
                +{job.required_skills.length - 6} more
              </span>
            )}
          </div>
        )}
      </div>

      {/* Required Action Buttons */}
      <div className="pt-3 border-t border-slate-100 flex flex-wrap items-center gap-1.5 sm:gap-2">
        <button
          onClick={() => onViewJob(job)}
          className="text-xs font-medium px-2.5 py-1.5 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-50 flex items-center gap-1 transition active:bg-slate-100"
        >
          <Eye className="w-3.5 h-3.5 text-slate-500" />
          <span>View</span>
        </button>

        <button
          onClick={() => onAnalyzeJob(job)}
          className="text-xs font-medium px-2.5 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100 flex items-center gap-1 transition active:bg-indigo-200"
        >
          <Sparkles className="w-3.5 h-3.5 text-indigo-500" />
          <span>Analyze</span>
        </button>

        <button
          onClick={() => onOptimizeResume(job)}
          className="text-xs font-medium px-2.5 py-1.5 rounded-lg bg-blue-50 text-blue-700 hover:bg-blue-100 flex items-center gap-1 transition active:bg-blue-200"
        >
          <FileCheck2 className="w-3.5 h-3.5 text-blue-500" />
          <span>Optimize Resume</span>
        </button>

        <button
          onClick={() => onGenerateCoverLetter(job)}
          className="text-xs font-medium px-2.5 py-1.5 rounded-lg bg-slate-100 text-slate-700 hover:bg-slate-200 flex items-center gap-1 transition active:bg-slate-300"
        >
          <Mail className="w-3.5 h-3.5 text-slate-500" />
          <span>Cover Letter</span>
        </button>

        <button
          onClick={() => onPrepareApplication(job)}
          className="text-xs font-medium px-2.5 py-1.5 rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 flex items-center gap-1 transition shadow-sm active:bg-emerald-800"
        >
          <Send className="w-3.5 h-3.5" />
          <span>Prepare Apply</span>
        </button>

        <button
          onClick={() => onFindRecruiter(job)}
          className="text-xs font-medium px-2.5 py-1.5 rounded-lg border border-purple-200 bg-purple-50 text-purple-700 hover:bg-purple-100 flex items-center gap-1 transition active:bg-purple-200"
        >
          <Users className="w-3.5 h-3.5 text-purple-600" />
          <span>Recruiter</span>
        </button>

        {job.recruiter_name && (
          <button
            onClick={() => onContactRecruiter(job)}
            className="text-xs font-medium px-2.5 py-1.5 rounded-lg bg-purple-600 text-white hover:bg-purple-700 flex items-center gap-1 transition active:bg-purple-800"
          >
            <Mail className="w-3.5 h-3.5" />
            <span>Contact</span>
          </button>
        )}
      </div>
    </div>
  );
}
