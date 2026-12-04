'use client';

import React, { useEffect, useState } from 'react';
import { Send, ExternalLink, AlertTriangle, RotateCw } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import { ApplicationModal } from '@/components/Modals';
import {
  PageContainer,
  PageHeader,
  Card,
  Badge,
  Button,
  Select,
  EmptyState,
  Skeleton,
} from '@/components/ui';

export default function ApplicationsPage() {
  const [apps, setApps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterStatus, setFilterStatus] = useState('');
  const [selectedApp, setSelectedApp] = useState<any>(null);

  const loadApps = async () => {
    try {
      setLoading(true);
      const res = await api.getApplications({ status: filterStatus });
      setApps(res.items || []);
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadApps();
  }, [filterStatus]);

  const handleApprove = async (appId: string) => {
    try {
      await api.approveApplication(appId);
      toast.success('Application approved and marked as Applied');
      loadApps();
    } catch (e: any) {
      toast.error('Approval failed', { description: e.message });
    }
  };

  const handleStatusChange = async (appId: string, newStatus: string) => {
    try {
      await api.takeApplicationAction(appId, 'set_status', newStatus);
      toast.success(`Stage updated to ${newStatus.replace(/_/g, ' ')}`);
      loadApps();
    } catch (e: any) {
      toast.error('Update failed', { description: e.message });
    }
  };

  return (
    <PageContainer>
      <PageHeader
        eyebrow="Pipeline"
        title="Applications"
        description="Track prepared and submitted applications with human-in-the-loop review gates."
        actions={
          <>
            <Select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              aria-label="Filter pipeline stage"
              className="w-48"
            >
              <option value="">All Pipeline Stages</option>
              <option value="Ready_For_Approval">Ready for Approval</option>
              <option value="Applied">Applied</option>
              <option value="Recruiter_Contacted">Recruiter Contacted</option>
              <option value="Interview">Interview</option>
              <option value="Offer">Offer</option>
              <option value="Rejected">Rejected</option>
            </Select>
            <Button
              variant="outline"
              size="icon"
              onClick={loadApps}
              title="Refresh applications"
              aria-label="Refresh applications"
            >
              <RotateCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </Button>
          </>
        }
      />

      {loading && apps.length === 0 ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
      ) : apps.length === 0 ? (
        <EmptyState
          icon={<Send className="h-5 w-5" />}
          title="No applications in this stage"
          description="Opportunities prepared from the Job Stream or Recommended Matches will appear here."
        />
      ) : (
        <Card className="divide-y divide-line overflow-hidden">
          {apps.map((app) => {
            const hasUnanswered = app.form_questions_answers?.some(
              (qa: any) => qa.is_unanswered_alert
            );
            return (
              <div
                key={app.id}
                className="flex flex-col gap-4 p-4 transition-colors hover:bg-surface-subtle/40 md:flex-row md:items-center md:justify-between"
              >
                <div className="min-w-0 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold text-ink">
                      {app.job?.title}
                    </h3>
                    <Badge
                      variant={
                        app.approval_status === 'approved' ? 'success' : 'warning'
                      }
                    >
                      {app.approval_status}
                    </Badge>
                    {hasUnanswered && (
                      <Badge variant="danger">
                        <AlertTriangle className="h-3 w-3" />
                        Needs Answer
                      </Badge>
                    )}
                    <Badge variant="neutral" className="uppercase font-mono text-[10px]">
                      {app.mode}
                    </Badge>
                  </div>

                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-secondary">
                    <span className="font-medium text-ink">
                      {app.job?.company_name}
                    </span>
                    {app.job?.location && (
                      <>
                        <span>·</span>
                        <span>{app.job.location}</span>
                      </>
                    )}
                    {app.portal_type && (
                      <>
                        <span>·</span>
                        <span className="capitalize text-brand-600">
                          {app.portal_type}
                        </span>
                      </>
                    )}
                    {app.job?.application_url && (
                      <>
                        <span>·</span>
                        <a
                          href={app.job.application_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-medium text-emerald-700 hover:underline"
                        >
                          <span>Career Page</span>
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      </>
                    )}
                  </div>

                  {app.notes && (
                    <p className="text-xs italic text-ink-muted">{app.notes}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <Select
                    value={app.status}
                    onChange={(e) => handleStatusChange(app.id, e.target.value)}
                    aria-label="Change pipeline stage"
                    className="h-8 text-xs"
                  >
                    <option value="Shortlisted">Shortlisted</option>
                    <option value="Resume_Customized">Resume Customized</option>
                    <option value="Ready_For_Approval">Ready for Approval</option>
                    <option value="Applied">Applied</option>
                    <option value="Recruiter_Contacted">Recruiter Contacted</option>
                    <option value="Interview">Interview</option>
                    <option value="Offer">Offer</option>
                    <option value="Rejected">Rejected</option>
                  </Select>

                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setSelectedApp(app)}
                  >
                    Review Q&amp;A
                  </Button>

                  {app.approval_status === 'pending_review' && (
                    <Button
                      variant="success"
                      size="sm"
                      onClick={() => handleApprove(app.id)}
                    >
                      Authorize Submit
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </Card>
      )}

      {selectedApp && (
        <ApplicationModal
          app={selectedApp}
          onClose={() => setSelectedApp(null)}
          onRefresh={loadApps}
        />
      )}
    </PageContainer>
  );
}
