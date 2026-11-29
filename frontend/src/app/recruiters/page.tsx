'use client';

import React, { useEffect, useState } from 'react';
import { Users, Mail, Linkedin, ExternalLink, Search } from 'lucide-react';
import { api } from '@/lib/api';
import { RecruiterOutreachModal } from '@/components/Modals';

export default function RecruitersPage() {
  const [recruiters, setRecruiters] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [selectedRecruiter, setSelectedRecruiter] = useState<any>(null);

  const loadRecruiters = async () => {
    try {
      setLoading(true);
      const res = await api.getRecruiters(search);
      setRecruiters(res.items || []);
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRecruiters();
  }, []);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadRecruiters();
  };

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-7xl mx-auto w-full">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
            <Users className="w-5 sm:w-6 h-5 sm:h-6 text-purple-600" />
            <span>Recruiter Intelligence & Finder</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Discovering technical recruiters, talent acquisition partners, and cloud hiring managers for targeted outreach.
          </p>
        </div>
      </div>

      {/* Search Bar */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-sm">
        <form onSubmit={handleSearch} className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by recruiter name, company, or title..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-purple-500"
          />
        </form>
      </div>

      {/* Recruiters Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {recruiters.map((r) => (
          <div key={r.id} className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col justify-between space-y-4">
            <div>
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-bold text-sm text-slate-900">{r.full_name}</h3>
                  <p className="text-xs text-purple-700 font-semibold mt-0.5">{r.title || 'Technical Recruiter'}</p>
                  <p className="text-xs text-slate-500">{r.company_name}</p>
                </div>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-purple-50 text-purple-800 border border-purple-100">
                  {r.source.replace('_', ' ')}
                </span>
              </div>

              <div className="mt-3 space-y-1 text-xs text-slate-600">
                {r.email && (
                  <div className="flex items-center gap-1.5 truncate">
                    <Mail className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
                    <span className="truncate">{r.email}</span>
                  </div>
                )}
                {r.linkedin_url && (
                  <div className="flex items-center gap-1.5 truncate">
                    <Linkedin className="w-3.5 h-3.5 text-blue-600 flex-shrink-0" />
                    <a href={r.linkedin_url} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline truncate">
                      LinkedIn Profile
                    </a>
                  </div>
                )}
              </div>
            </div>

            <button
              onClick={() => setSelectedRecruiter(r)}
              className="w-full py-2 rounded-xl bg-purple-600 text-white text-xs font-bold hover:bg-purple-700 transition flex items-center justify-center gap-1.5 shadow-sm"
            >
              <Mail className="w-3.5 h-3.5" />
              <span>Draft Personalized Outreach</span>
            </button>
          </div>
        ))}
      </div>

      {selectedRecruiter && (
        <RecruiterOutreachModal
          recruiter={selectedRecruiter}
          onClose={() => setSelectedRecruiter(null)}
          onRefresh={loadRecruiters}
        />
      )}
    </div>
  );
}
