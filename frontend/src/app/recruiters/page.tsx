'use client';

import React, { useEffect, useState } from 'react';
import {
  Users,
  Mail,
  Linkedin,
  ExternalLink,
  Search,
  Rocket,
  Sparkles,
  CheckCircle2,
  AlertCircle,
  FileText,
  Send,
  X,
  Eye,
  Building2,
  TrendingUp,
  ShieldCheck,
  RotateCw
} from 'lucide-react';
import { api } from '@/lib/api';
import { RecruiterOutreachModal } from '@/components/Modals';

export default function RecruitersPage() {
  const [tab, setTab] = useState<'founders' | 'recruiters'>('founders');

  // Founders (Backdoor Mode) state
  const [founders, setFounders] = useState<any[]>([]);
  const [foundersLoading, setFoundersLoading] = useState(true);
  const [harvesting, setHarvesting] = useState(false);
  const [selectedFounder, setSelectedFounder] = useState<any | null>(null);
  const [customSubject, setCustomSubject] = useState('');
  const [customBody, setCustomBody] = useState('');
  const [dispatching, setDispatching] = useState(false);
  const [dispatchSuccess, setDispatchSuccess] = useState<string | null>(null);

  // General Recruiters state
  const [recruiters, setRecruiters] = useState<any[]>([]);
  const [recruitersLoading, setRecruitersLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [selectedRecruiter, setSelectedRecruiter] = useState<any>(null);

  const loadFounders = async () => {
    try {
      setFoundersLoading(true);
      const res = await api.getStartupFounders();
      setFounders(res || []);
    } catch (e: any) {
      console.error('Failed to load startup founders:', e);
    } finally {
      setFoundersLoading(false);
    }
  };

  const loadRecruiters = async () => {
    try {
      setRecruitersLoading(true);
      const res = await api.getRecruiters(search);
      setRecruiters(res.items || []);
    } catch (e: any) {
      console.error('Failed to load recruiters:', e);
    } finally {
      setRecruitersLoading(false);
    }
  };

  useEffect(() => {
    loadFounders();
    loadRecruiters();
  }, []);

  const handleHarvestFounders = async () => {
    try {
      setHarvesting(true);
      const res = await api.harvestStartupFounders();
      alert(`Backdoor Discovery Complete: ${res.message || 'Harvested fresh startup founders!'}`);
      loadFounders();
    } catch (e: any) {
      alert(`Harvest error: ${e.message}`);
    } finally {
      setHarvesting(false);
    }
  };

  const openFounderModal = (f: any) => {
    setSelectedFounder(f);
    setCustomSubject(f.subject || `Regarding ${f.company_name} Infrastructure - Harsh Singh`);
    setCustomBody(f.body || '');
    setDispatchSuccess(null);
  };

  const handleDispatchFounderEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFounder) return;
    try {
      setDispatching(true);
      const res = await api.dispatchFounderEmail(selectedFounder.id, {
        subject: customSubject,
        body: customBody
      });
      setDispatchSuccess(res.message || `Outreach email with 1-page ATS resume successfully dispatched to ${selectedFounder.founder_name}!`);
      setTimeout(() => {
        setSelectedFounder(null);
        loadFounders();
      }, 2000);
    } catch (e: any) {
      alert(`SMTP Dispatch Failed: ${e.message}`);
    } finally {
      setDispatching(false);
    }
  };

  const handlePreviewResume = async (f: any) => {
    try {
      await api.downloadFounderResume(f.id, `Harsh_Singh_${f.company_name.replace(/[^a-zA-Z0-9]+/g, '_')}_Resume.pdf`);
    } catch (e: any) {
      alert(`Failed to preview resume: ${e.message}`);
    }
  };

  const handleRecruiterSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadRecruiters();
  };

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-7xl mx-auto w-full">
      {/* Top Banner / Hero */}
      <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-purple-950 p-6 rounded-2xl text-white shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-5 border border-indigo-900/50">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="p-2 bg-indigo-500/20 border border-indigo-400/30 rounded-xl">
              <Rocket className="w-6 h-6 text-indigo-400" />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-black tracking-tight flex items-center gap-2">
                <span>Startup Founder Intelligence</span>
                <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 uppercase tracking-wider font-bold">
                  Backdoor Mode
                </span>
              </h1>
              <p className="text-xs sm:text-sm text-slate-300 mt-1 max-w-2xl leading-relaxed">
                Autonomous engine discovering early-stage funded startups (Seed & Series A/B). 
                Bypasses generic HR catch-alls to find verified direct emails of Founders, CEOs & CTOs, 
                drafts high-converting cold pitches, and dispatches via authenticated SMTP with tailored 1-page ATS resumes.
              </p>
            </div>
          </div>
        </div>

        <button
          onClick={handleHarvestFounders}
          disabled={harvesting}
          className="px-5 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs flex items-center gap-2.5 shadow-lg shadow-indigo-600/30 active:scale-95 transition disabled:opacity-50 self-start md:self-auto flex-shrink-0"
        >
          <RotateCw className={`w-4 h-4 ${harvesting ? 'animate-spin' : ''}`} />
          <span>{harvesting ? 'Harvesting Startup Signals...' : 'Harvest Startup Founders'}</span>
        </button>
      </div>

      {/* Tabs */}
      <div className="flex items-center justify-between border-b border-slate-200 pb-2">
        <div className="flex bg-slate-100 p-1 rounded-xl border border-slate-200 text-xs font-semibold">
          <button
            onClick={() => setTab('founders')}
            className={`px-4 py-2 rounded-lg transition-all flex items-center gap-2 ${
              tab === 'founders'
                ? 'bg-white text-indigo-700 shadow-sm font-bold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Rocket className="w-4 h-4 text-indigo-600" />
            <span>Startup Founders ({founders.length})</span>
          </button>
          <button
            onClick={() => setTab('recruiters')}
            className={`px-4 py-2 rounded-lg transition-all flex items-center gap-2 ${
              tab === 'recruiters'
                ? 'bg-white text-purple-700 shadow-sm font-bold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Users className="w-4 h-4 text-purple-600" />
            <span>Recruiter Intelligence ({recruiters.length})</span>
          </button>
        </div>

        <div className="text-xs text-slate-500 font-medium hidden sm:block">
          Candidate Profile: <strong className="text-slate-800">Harsh Singh (Linux & Cloud Infrastructure)</strong>
        </div>
      </div>

      {/* TAB 1: FOUNDERS (BACKDOOR MODE) */}
      {tab === 'founders' && (
        <div className="space-y-4">
          <div className="bg-indigo-50 border border-indigo-200 rounded-xl p-3.5 flex items-center justify-between gap-3 text-xs text-indigo-900">
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-indigo-600 flex-shrink-0" />
              <span>
                <strong>Backdoor Rule Active:</strong> All emails are addressed directly to the founder’s personal inbox. Resumes are formatted without random hashes (<code>Harsh_Singh_Company_Resume.pdf</code>).
              </span>
            </div>
            <span className="text-[11px] font-mono text-indigo-700 bg-white px-2 py-0.5 rounded border border-indigo-200 flex-shrink-0">
              {founders.length} Active Signals
            </span>
          </div>

          {foundersLoading ? (
            <div className="p-12 text-center text-slate-500 bg-white rounded-2xl border border-slate-200 space-y-3">
              <RotateCw className="w-6 h-6 animate-spin text-indigo-600 mx-auto" />
              <p className="text-xs font-semibold">Scanning startup registries and founder signals...</p>
            </div>
          ) : founders.length === 0 ? (
            <div className="p-12 text-center bg-white rounded-2xl border border-slate-200 space-y-3">
              <p className="text-xs text-slate-500">No startup founders discovered yet.</p>
              <button
                onClick={handleHarvestFounders}
                className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold inline-flex items-center gap-1.5"
              >
                <Rocket className="w-4 h-4" />
                <span>Harvest Startup Founders Now</span>
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {founders.map((f) => {
                const isSent = f.status === 'sent';

                return (
                  <div
                    key={f.id}
                    className="bg-white rounded-2xl border border-slate-200 hover:border-indigo-300 transition-all p-5 sm:p-6 space-y-4 shadow-sm hover:shadow-md flex flex-col justify-between"
                  >
                    <div>
                      {/* Card Header: Startup & Stage */}
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <div className="flex items-center gap-2 flex-wrap">
                            <h3 className="font-bold text-base text-slate-900 flex items-center gap-1.5">
                              <Building2 className="w-4 h-4 text-indigo-600" />
                              <span>{f.company_name}</span>
                            </h3>
                            <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-indigo-100 text-indigo-800 border border-indigo-200">
                              {f.stage}
                            </span>
                          </div>
                          <p className="text-xs text-slate-500 mt-0.5 font-medium">{f.domain}</p>
                        </div>

                        {/* Founder Badge */}
                        <div className="text-right">
                          <span className="text-xs font-bold text-slate-900 block">{f.founder_name}</span>
                          <span className="text-[11px] text-purple-700 font-semibold block">{f.founder_title}</span>
                        </div>
                      </div>

                      {/* Fit Score & Rationale */}
                      <div className="mt-3.5 p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                        <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-700">
                          <Sparkles className="w-3.5 h-3.5 text-emerald-600" />
                          <span>{f.fit_headline}</span>
                        </div>
                        <p className="text-[11px] text-slate-600 leading-relaxed font-sans">
                          {f.fit_rationale}
                        </p>
                      </div>

                      {/* Recent Signal */}
                      <div className="mt-2 text-[11px] text-slate-500 flex items-start gap-1.5">
                        <TrendingUp className="w-3.5 h-3.5 text-amber-500 flex-shrink-0 mt-0.5" />
                        <span><strong>Funding / Growth Signal:</strong> {f.recent_signal}</span>
                      </div>

                      {/* Contact Channels */}
                      <div className="mt-3 pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 text-xs">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-slate-700 flex items-center gap-1">
                            <Mail className="w-3.5 h-3.5 text-indigo-600" />
                            <code className="text-indigo-900 font-mono bg-indigo-50 px-1.5 py-0.5 rounded text-[11px]">{f.founder_email}</code>
                          </span>
                        </div>
                        {f.linkedin_url && (
                          <a
                            href={f.linkedin_url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-blue-600 hover:underline flex items-center gap-1 font-semibold text-[11px]"
                          >
                            <Linkedin className="w-3.5 h-3.5" />
                            <span>Founder LinkedIn</span>
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        )}
                      </div>
                    </div>

                    {/* Action Bar */}
                    <div className="pt-2 flex items-center gap-2">
                      <button
                        onClick={() => handlePreviewResume(f)}
                        className="px-3 py-2 rounded-xl border border-slate-300 hover:bg-slate-50 text-xs font-semibold text-slate-700 flex items-center gap-1.5 transition"
                      >
                        <FileText className="w-3.5 h-3.5 text-blue-600" />
                        <span>Preview 1-Page Resume</span>
                      </button>

                      <button
                        onClick={() => openFounderModal(f)}
                        className={`flex-1 py-2 rounded-xl text-xs font-bold transition flex items-center justify-center gap-1.5 shadow-sm active:scale-95 ${
                          isSent
                            ? 'bg-slate-100 text-slate-600 border border-slate-300 hover:bg-slate-200'
                            : 'bg-emerald-600 hover:bg-emerald-700 text-white shadow-emerald-600/20'
                        }`}
                      >
                        {isSent ? (
                          <>
                            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                            <span>Sent to Founder (Resend Pitch)</span>
                          </>
                        ) : (
                          <>
                            <Send className="w-4 h-4" />
                            <span>Review & Send to Founder via SMTP</span>
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: GENERAL RECRUITERS */}
      {tab === 'recruiters' && (
        <div className="space-y-4">
          {/* Search Bar */}
          <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-sm">
            <form onSubmit={handleRecruiterSearch} className="relative">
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
        </div>
      )}

      {/* FOUNDER OUTREACH & SMTP DISPATCH MODAL */}
      {selectedFounder && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-3 sm:p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[92vh] flex flex-col shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95 duration-150">
            <div className="p-4 sm:p-5 border-b border-slate-100 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
                  <Rocket className="w-5 h-5 text-indigo-600" />
                  <span>Dispatch Cold Pitch to Startup Founder</span>
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Founder: <strong className="text-slate-800">{selectedFounder.founder_name}</strong> ({selectedFounder.founder_title}) &bull; Direct Email:{' '}
                  <strong className="text-indigo-700">{selectedFounder.founder_email}</strong>
                </p>
              </div>
              <button
                onClick={() => setSelectedFounder(null)}
                className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleDispatchFounderEmail} className="p-4 sm:p-6 overflow-y-auto space-y-4 text-xs sm:text-sm">
              {dispatchSuccess && (
                <div className="p-3 bg-emerald-50 rounded-xl border border-emerald-300 text-emerald-900 font-semibold flex items-center gap-2 text-xs">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
                  <span>{dispatchSuccess}</span>
                </div>
              )}

              {/* Resume Info Strip */}
              <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <FileText className="w-5 h-5 text-indigo-600 flex-shrink-0" />
                  <div>
                    <div className="text-xs font-bold text-slate-800">
                      Tailored 1-Page ATS Resume Attached (No Hashes)
                    </div>
                    <div className="text-[11px] text-slate-500">
                      <code>Harsh_Singh_{selectedFounder.company_name.replace(/[^a-zA-Z0-9]+/g, '_')}_Resume.pdf</code>
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => handlePreviewResume(selectedFounder)}
                  className="px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-white text-xs font-semibold text-slate-700 flex items-center gap-1"
                >
                  <Eye className="w-3.5 h-3.5 text-indigo-600" />
                  <span>Preview PDF</span>
                </button>
              </div>

              {/* Subject */}
              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                  Email Subject Line
                </label>
                <input
                  type="text"
                  required
                  value={customSubject}
                  onChange={(e) => setCustomSubject(e.target.value)}
                  className="w-full px-3 py-2 bg-white border border-slate-300 rounded-xl text-xs text-slate-800 font-mono focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              {/* Body */}
              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                  Personalized Founder Cold Pitch
                </label>
                <textarea
                  rows={9}
                  required
                  value={customBody}
                  onChange={(e) => setCustomBody(e.target.value)}
                  className="w-full px-3 py-2 bg-white border border-slate-300 rounded-xl text-xs text-slate-800 font-sans leading-relaxed focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              {/* Actions */}
              <div className="pt-3 border-t border-slate-100 flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => setSelectedFounder(null)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold border border-slate-300 text-slate-700 hover:bg-slate-100 transition"
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  disabled={dispatching}
                  className="px-5 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white flex items-center gap-1.5 shadow-md shadow-emerald-600/20 disabled:opacity-50 transition active:scale-95"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>{dispatching ? 'Dispatching via SMTP...' : 'Dispatch Email to Founder via SMTP'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* RECRUITER OUTREACH MODAL */}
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
