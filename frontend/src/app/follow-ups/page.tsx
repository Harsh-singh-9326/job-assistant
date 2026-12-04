'use client';

import React, { useEffect, useState } from 'react';
import { CalendarClock, Calendar, RotateCw } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import {
  PageContainer,
  PageHeader,
  Card,
  Badge,
  Button,
  EmptyState,
  Skeleton,
} from '@/components/ui';

export default function FollowupsPage() {
  const [apps, setApps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const loadApps = async () => {
    try {
      setLoading(true);
      const res = await api.getApplications();
      const activeApps = (res.items || []).filter((a: any) =>
        ['Applied', 'Recruiter_Contacted', 'Interview'].includes(a.status)
      );
      setApps(activeApps);
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadApps();
  }, []);

  const handleScheduleFollowup = async (appId: string, daysFromNow: number) => {
    const d = new Date();
    d.setDate(d.getDate() + daysFromNow);
    try {
      await api.takeApplicationAction(
        appId,
        'schedule_followup',
        undefined,
        d.toISOString()
      );
      toast.success(`Follow-up scheduled for ${d.toLocaleDateString()}`);
      loadApps();
    } catch (e: any) {
      toast.error('Failed to schedule follow-up', { description: e.message });
    }
  };

  return (
    <PageContainer>
      <PageHeader
        eyebrow="Pipeline Cadence"
        title="Follow-ups & Reminders"
        description="Schedule structured 3-day and 7-day follow-ups on active applications to improve response rates."
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={loadApps}
            disabled={loading}
          >
            <RotateCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </Button>
        }
      />

      {loading && apps.length === 0 ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
      ) : apps.length === 0 ? (
        <EmptyState
          icon={<CalendarClock className="h-5 w-5" />}
          title="No active applications to follow up on"
          description="Applications in Applied, Recruiter Contacted, or Interview stage appear here."
        />
      ) : (
        <Card className="divide-y divide-line overflow-hidden">
          {apps.map((app) => (
            <div
              key={app.id}
              className="flex flex-col gap-4 p-4 md:flex-row md:items-center md:justify-between"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-sm font-semibold text-ink">
                    {app.job?.title}
                  </h3>
                  <Badge variant="brand">{app.status.replace(/_/g, ' ')}</Badge>
                </div>
                <p className="text-xs text-ink-secondary">
                  <strong className="text-ink">{app.job?.company_name}</strong>
                  {app.submitted_at && (
                    <span className="font-mono text-ink-muted">
                      {' '}
                      · Submitted {new Date(app.submitted_at).toLocaleDateString()}
                    </span>
                  )}
                </p>
                {app.follow_up_date && (
                  <div className="pt-1">
                    <Badge variant="warning">
                      <Calendar className="h-3 w-3" />
                      Follow-up: {new Date(app.follow_up_date).toLocaleDateString()}
                    </Badge>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleScheduleFollowup(app.id, 3)}
                >
                  +3 Days
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleScheduleFollowup(app.id, 7)}
                >
                  +7 Days
                </Button>
              </div>
            </div>
          ))}
        </Card>
      )}
    </PageContainer>
  );
}
