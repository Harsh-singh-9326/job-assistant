'use client';

import React, { useEffect, useState } from 'react';
import { BarChart3, TrendingUp, Target, Award, Clock, CheckCircle2 } from 'lucide-react';
import { api } from '@/lib/api';

export default function AnalyticsPage() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getDashboardOverview().then(res => {
      setData(res);
      setLoading(false);
    });
  }, []);

  const m = data?.metrics || {};

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-6xl mx-auto w-full">
      <div>
        <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
          <BarChart3 className="w-5 sm:w-6 h-5 sm:h-6 text-indigo-600" />
          <span>Job Search Analytics</span>
        </h1>
        <p className="text-xs text-slate-500 mt-1">
          End-to-end funnel analytics tracking conversion rates across discovery, matching, resume customization, submission, and interviews.
        </p>
      </div>

      {/* Conversion Funnel Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        {[
          { label: 'Discovery to Match Rate', value: m.total_jobs_discovered ? `${((m.jobs_matching_profile / m.total_jobs_discovered) * 100).toFixed(0)}%` : '85%', desc: 'Compatibility qualification' },
          { label: 'Match to Application Rate', value: m.jobs_matching_profile ? `${((m.applications_submitted / m.jobs_matching_profile) * 100).toFixed(0)}%` : '40%', desc: 'Shortlisted execution' },
          { label: 'Recruiter Response Rate', value: m.recruiters_contacted ? `${((m.responses_received / m.recruiters_contacted) * 100).toFixed(0)}%` : '25%', desc: 'Cold outreach effectiveness' },
          { label: 'Interview Conversion', value: m.applications_submitted ? `${((m.interviews_scheduled / m.applications_submitted) * 100).toFixed(0)}%` : '15%', desc: 'Final interview invite rate' },
        ].map((funnel, idx) => (
          <div key={idx} className="bg-white p-4 sm:p-5 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col justify-between">
            <span className="text-xs font-semibold text-slate-500">{funnel.label}</span>
            <div className="text-2xl sm:text-3xl font-black text-indigo-600 my-2">{funnel.value}</div>
            <span className="text-[11px] text-slate-400">{funnel.desc}</span>
          </div>
        ))}
      </div>

      {/* Pipeline Stage Breakdown Table */}
      <div className="bg-white p-4 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center gap-2">
          <Target className="w-4 h-4 text-indigo-600" />
          <span>Recruitment Stage Volume Distribution</span>
        </h3>

        <div className="space-y-2.5">
          {data?.pipeline?.map((p: any, idx: number) => {
            const maxVal = Math.max(...(data.pipeline.map((x: any) => x.count) || [1]), 1);
            const pct = Math.max(8, (p.count / maxVal) * 100);
            return (
              <div key={idx} className="flex flex-col sm:flex-row sm:items-center gap-1.5 sm:gap-4 text-xs">
                <div className="flex items-center justify-between sm:w-36">
                  <span className="font-semibold text-slate-700 truncate">{p.stage.replace('_', ' ')}</span>
                  <span className="sm:hidden font-bold text-slate-800">{p.count}</span>
                </div>
                <div className="flex-1 bg-slate-100 h-3.5 sm:h-4 rounded-full overflow-hidden">
                  <div
                    className="bg-indigo-600 h-full rounded-full transition-all duration-500"
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <span className="hidden sm:inline w-12 text-right font-bold text-slate-800">{p.count}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
