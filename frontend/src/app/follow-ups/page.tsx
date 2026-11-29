'use client';

import React, { useEffect, useState } from 'react';
import { CalendarClock, CheckCircle2, Clock, Calendar, Mail } from 'lucide-react';
import { api } from '@/lib/api';

export default function FollowupsPage() {
  const [apps, setApps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const loadApps = async () => {
    try {
      setLoading(true);
      const res = await api.getApplications();
      // Filter applied or recruiter contacted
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
      await api.takeApplicationAction(appId, 'schedule_followup', undefined, d.toISOString());
      alert(`Follow-up scheduled for ${d.toLocaleDateString()}!`);
      loadApps();
    } catch (e: any) {
      alert(e.message);
    }
  };

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-6xl mx-auto w-full">
      <div>
        <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
          <CalendarClock className="w-5 sm:w-6 h-5 sm:h-6 text-orange-500" />
          <span>Follow-ups & Reminders</span>
        </h1>
        <p className="text-xs text-slate-500 mt-1">
          Automated reminders to follow up with hiring managers 3 to 7 days post-submission to maximize response rates.
        </p>
      </div>

      <div className="space-y-4">
        {apps.length === 0 ? (
          <div className="bg-white p-8 rounded-2xl border border-slate-200 text-center text-xs text-slate-500">
            No active applications in Applied or Interview status yet. Submitted applications will be tracked here.
          </div>
        ) : (
          apps.map((app) => (
            <div key={app.id} className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div>
                <h3 className="font-bold text-sm text-slate-900">{app.job?.title}</h3>
                <p className="text-xs text-slate-600">
                  <strong className="text-slate-800">{app.job?.company_name}</strong> &bull; Status: <span className="font-semibold text-blue-600">{app.status}</span>
                </p>
                {app.submitted_at && (
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Submitted: {new Date(app.submitted_at).toLocaleDateString()}
                  </p>
                )}
                {app.follow_up_date && (
                  <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-orange-50 text-orange-800 border border-orange-200 text-[11px] font-bold mt-2">
                    <Calendar className="w-3 h-3" />
                    <span>Follow-up scheduled: {new Date(app.follow_up_date).toLocaleDateString()}</span>
                  </div>
                )}
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleScheduleFollowup(app.id, 3)}
                  className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Follow up in 3 Days
                </button>
                <button
                  onClick={() => handleScheduleFollowup(app.id, 7)}
                  className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Follow up in 7 Days
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
