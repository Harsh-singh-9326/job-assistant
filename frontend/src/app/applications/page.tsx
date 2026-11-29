'use client';

import React, { useEffect, useState } from 'react';
import { Send, CheckCircle2, AlertTriangle, ShieldCheck, Clock, ExternalLink, Calendar } from 'lucide-react';
import { api } from '@/lib/api';
import { ApplicationModal } from '@/components/Modals';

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
      alert('Application approved and marked as Applied!');
      loadApps();
    } catch (e: any) {
      alert(e.message);
    }
  };

  const handleStatusChange = async (appId: string, newStatus: string) => {
    try {
      await api.takeApplicationAction(appId, 'set_status', newStatus);
      loadApps();
    } catch (e: any) {
      alert(e.message);
    }
  };

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-7xl mx-auto w-full">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
            <Send className="w-5 sm:w-6 h-5 sm:h-6 text-emerald-600" />
            <span>Job Application Management & Pipeline</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Assisted and Auto Apply workflows with Playwright browser form-filling and strict human review checkpoints.
          </p>
        </div>

        <div className="flex gap-2 w-full sm:w-auto">
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="w-full sm:w-auto p-2 bg-white border border-slate-200 rounded-xl text-xs font-semibold text-slate-700 shadow-sm"
          >
            <option value="">All Pipeline Stages</option>
            <option value="Ready_For_Approval">Ready for Approval</option>
            <option value="Applied">Applied</option>
            <option value="Recruiter_Contacted">Recruiter Contacted</option>
            <option value="Interview">Interview</option>
            <option value="Offer">Offer</option>
            <option value="Rejected">Rejected</option>
          </select>
        </div>
      </div>

      {/* Applications Table / Cards */}
      <div className="space-y-3">
        {apps.length === 0 ? (
          <div className="bg-white p-6 sm:p-8 rounded-2xl border border-slate-200 text-center text-xs text-slate-500">
            No applications found in this stage. Opportunities shortlisted from recommendations will appear here.
          </div>
        ) : (
          apps.map((app) => (
            <div
              key={app.id}
              className="bg-white p-4 sm:p-5 rounded-2xl border border-slate-200/80 shadow-sm hover:shadow-md transition flex flex-col md:flex-row md:items-center justify-between gap-4"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-bold text-sm text-slate-900">{app.job?.title}</h3>
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    app.approval_status === 'approved' ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
                  }`}>
                    {app.approval_status}
                  </span>
                  {app.form_questions_answers?.some((qa: any) => qa.is_unanswered_alert) && (
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 border border-amber-300 animate-pulse">
                      ⚠️ Needs Answer
                    </span>
                  )}
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 uppercase">
                    {app.mode} Mode
                  </span>
                </div>
                <div className="text-xs text-slate-600 flex flex-wrap items-center gap-1.5 sm:gap-2">
                  <span className="font-semibold text-slate-800">{app.job?.company_name}</span>
                  <span>&bull;</span>
                  <span>{app.job?.location}</span>
                  <span>&bull;</span>
                  <span className="capitalize text-blue-600 font-medium">Portal: {app.portal_type}</span>
                  {app.job?.application_url && (
                    <>
                      <span>&bull;</span>
                      <a
                        href={app.job.application_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-emerald-700 bg-emerald-50 hover:bg-emerald-100 px-2 py-0.5 rounded border border-emerald-200 font-bold transition"
                      >
                        <span>Verified Career Page</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    </>
                  )}
                </div>
                {app.notes && (
                  <p className="text-[11px] text-slate-500 italic mt-1">{app.notes}</p>
                )}
              </div>

              {/* Status & Actions */}
              <div className="flex flex-wrap items-center gap-2">
                {app.job?.application_url && (
                  <a
                    href={app.job.application_url}
                    target="_blank"
                    rel="noreferrer"
                    className="px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-300 text-xs font-bold hover:bg-emerald-100 flex items-center gap-1 transition shadow-sm"
                  >
                    <span>Career Page</span>
                    <ExternalLink className="w-3 h-3 text-emerald-600" />
                  </a>
                )}
                <select
                  value={app.status}
                  onChange={(e) => handleStatusChange(app.id, e.target.value)}
                  className="p-1.5 bg-slate-50 border border-slate-200 rounded-lg text-xs font-semibold text-slate-800"
                >
                  <option value="Shortlisted">Shortlisted</option>
                  <option value="Resume_Customized">Resume Customized</option>
                  <option value="Ready_For_Approval">Ready for Approval</option>
                  <option value="Applied">Applied</option>
                  <option value="Recruiter_Contacted">Recruiter Contacted</option>
                  <option value="Interview">Interview</option>
                  <option value="Offer">Offer</option>
                  <option value="Rejected">Rejected</option>
                </select>

                <button
                  onClick={() => setSelectedApp(app)}
                  className="px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  View Details & Q&A
                </button>

                {app.approval_status === 'pending_review' && (
                  <button
                    onClick={() => handleApprove(app.id)}
                    className="px-3.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-bold hover:bg-emerald-700 shadow-sm"
                  >
                    Authorize Submit
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      {selectedApp && (
        <ApplicationModal
          app={selectedApp}
          onClose={() => setSelectedApp(null)}
          onRefresh={loadApps}
        />
      )}
    </div>
  );
}
