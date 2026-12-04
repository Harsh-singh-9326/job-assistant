'use client';

import React, { useEffect, useState } from 'react';
import { Target } from 'lucide-react';
import { api } from '@/lib/api';
import {
  PageContainer,
  PageHeader,
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Skeleton,
  EmptyState,
} from '@/components/ui';

export default function AnalyticsPage() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getDashboardOverview()
      .then((res) => setData(res))
      .catch(() => null)
      .finally(() => setLoading(false));
  }, []);

  const m = data?.metrics || {};
  const maxVal = Math.max(
    ...(data?.pipeline?.map((x: any) => x.count) || [1]),
    1
  );

  return (
    <PageContainer>
      <PageHeader
        eyebrow="Performance"
        title="Search Analytics"
        description="Conversion rates across discovery, profile compatibility, application submission, outreach, and interviews."
      />

      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            {
              label: 'Discovery → Match',
              value: m.total_jobs_discovered
                ? `${((m.jobs_matching_profile / m.total_jobs_discovered) * 100).toFixed(0)}%`
                : '0%',
              desc: 'Profile compatibility qualification',
            },
            {
              label: 'Match → Application',
              value: m.jobs_matching_profile
                ? `${((m.applications_submitted / m.jobs_matching_profile) * 100).toFixed(0)}%`
                : '0%',
              desc: 'Shortlisted execution rate',
            },
            {
              label: 'Recruiter Response',
              value: m.recruiters_contacted
                ? `${((m.responses_received / m.recruiters_contacted) * 100).toFixed(0)}%`
                : '0%',
              desc: 'Outreach reply effectiveness',
            },
            {
              label: 'Interview Conversion',
              value: m.applications_submitted
                ? `${((m.interviews_scheduled / m.applications_submitted) * 100).toFixed(0)}%`
                : '0%',
              desc: 'Submitted to interview invite',
            },
          ].map((funnel, idx) => (
            <Card key={idx} className="p-5">
              <div className="text-xs font-medium text-ink-muted">{funnel.label}</div>
              <div className="my-2 font-mono text-3xl font-semibold tracking-tight text-ink tabular-nums">
                {funnel.value}
              </div>
              <div className="text-xs text-ink-secondary">{funnel.desc}</div>
            </Card>
          ))}
        </div>
      )}

      <Card>
        <CardHeader className="flex-row items-center gap-2 py-3.5">
          <Target className="h-4 w-4 text-ink-muted" />
          <CardTitle>Pipeline Stage Volume</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {!data?.pipeline?.length ? (
            <EmptyState
              title="No pipeline data yet"
              description="Run discovery and prepare applications to populate funnel metrics."
              className="py-8"
            />
          ) : (
            data.pipeline.map((p: any, idx: number) => {
              const pct = p.count > 0 ? Math.max(4, (p.count / maxVal) * 100) : 0;
              return (
                <div
                  key={idx}
                  className="flex flex-col gap-1.5 text-xs sm:flex-row sm:items-center sm:gap-4"
                >
                  <div className="flex items-center justify-between sm:w-40">
                    <span className="truncate font-medium text-ink">
                      {p.stage.replace(/_/g, ' ')}
                    </span>
                    <span className="font-mono font-semibold text-ink sm:hidden tabular-nums">
                      {p.count}
                    </span>
                  </div>
                  <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-surface-muted">
                    <div
                      className="h-full rounded-full bg-brand-600 transition-all duration-300"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <span className="hidden w-12 text-right font-mono font-semibold text-ink sm:inline tabular-nums">
                    {p.count}
                  </span>
                </div>
              );
            })
          )}
        </CardContent>
      </Card>
    </PageContainer>
  );
}
