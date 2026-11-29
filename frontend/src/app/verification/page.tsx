'use client';

import React, { useEffect, useState } from 'react';
import {
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Clock,
  RotateCw,
  Search,
  Filter,
  ExternalLink,
  Building2,
  MapPin,
  FileCheck2,
  Link2,
  Mail,
  UserCheck,
  Eye,
  Info,
  ChevronDown,
  Sparkles,
  RefreshCw,
  SlidersHorizontal,
  Briefcase
} from 'lucide-react';
import { api } from '@/lib/api';

export default function VerificationPage() {
  const [opportunities, setOpportunities] = useState<any[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [verifyingId, setVerifyingId] = useState<string | null>(null);
  const [findingReplacementId, setFindingReplacementId] = useState<string | null>(null);

  // Filters
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [locationFilter, setLocationFilter] = useState<string>('all');
  const [categoryFilter, setCategoryFilter] = useState<string>('all');
  const [eligibleOnly, setEligibleOnly] = useState<boolean>(false);
  const [searchQuery, setSearchQuery] = useState<string>('');

  // Selected for Evidence Modal
  const [selectedOppForEvidence, setSelectedOppForEvidence] = useState<any | null>(null);
  const [evidenceDetails, setEvidenceDetails] = useState<any | null>(null);
  const [loadingEvidence, setLoadingEvidence] = useState(false);

  const loadData = async () => {
    try {
      setLoading(true);
      const params: any = {};
      if (statusFilter !== 'ALL') params.status = statusFilter;
      if (locationFilter !== 'all') params.location = locationFilter;
      if (categoryFilter !== 'all') params.category = categoryFilter;
      if (eligibleOnly) params.eligible_only = true;
      if (searchQuery.trim()) params.search = searchQuery.trim();

      const [sumRes, oppRes] = await Promise.all([
        api.getVerificationSummary().catch(() => null),
        api.getDiscoveredOpportunities(params).catch(() => ({ opportunities: [] }))
      ]);

      setSummary(sumRes);
      setOpportunities(oppRes.opportunities || []);
    } catch (err) {
      console.error('Error loading verification data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [statusFilter, locationFilter, categoryFilter, eligibleOnly]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadData();
  };

  const handleSyncAll = async () => {
    try {
      setSyncing(true);
      await api.syncDiscoveredOpportunities();
      await loadData();
    } catch (err: any) {
      alert(`Sync failed: ${err.message}`);
    } finally {
      setSyncing(false);
    }
  };

  const handleVerifySingle = async (id: string) => {
    try {
      setVerifyingId(id);
      await api.verifyOpportunity(id);
      await loadData();
    } catch (err: any) {
      alert(`Verification failed: ${err.message}`);
    } finally {
      setVerifyingId(null);
    }
  };

  const handleFindReplacement = async (id: string) => {
    try {
      setFindingReplacementId(id);
      const res = await api.findReplacementLink(id);
      if (res.found) {
        alert(`Replacement link found and verified!\nNew URL: ${res.replacement_url}`);
      } else {
        alert(res.message || 'No replacement listing found.');
      }
      await loadData();
    } catch (err: any) {
      alert(`Error searching replacement: ${err.message}`);
    } finally {
      setFindingReplacementId(null);
    }
  };

  const handleOpenEvidence = async (opp: any) => {
    setSelectedOppForEvidence(opp);
    setLoadingEvidence(true);
    try {
      const details = await api.getOpportunityDetails(opp.id);
      setEvidenceDetails(details);
    } catch (err) {
      console.error('Error loading evidence details:', err);
    } finally {
      setLoadingEvidence(false);
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'VERIFIED_ACTIVE':
        return (
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
            <CheckCircle2 className="w-3.5 h-3.5" />
            Verified Active (Official Open)
          </span>
        );
      case 'VERIFIED_POST_ONLY':
        return (
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-blue-500/10 text-blue-400 border border-blue-500/30">
            <Info className="w-3.5 h-3.5" />
            Genuine Recruiter Post (Direct)
          </span>
        );
      case 'VERIFIED_CLOSED':
        return (
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/30">
            <AlertTriangle className="w-3.5 h-3.5" />
            Position Closed (Reject)
          </span>
        );
      case 'VERIFIED_EXPIRED':
        return (
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-zinc-500/10 text-zinc-400 border border-zinc-500/30">
            <Clock className="w-3.5 h-3.5" />
            Expired / Post Removed
          </span>
        );
      case 'LINK_BROKEN':
        return (
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-red-500/10 text-red-400 border border-red-500/30">
            <XCircle className="w-3.5 h-3.5" />
            Broken Application Link
          </span>
        );
      case 'FALSE_OR_SUSPICIOUS':
        return (
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/30">
            <AlertTriangle className="w-3.5 h-3.5" />
            Suspicious / Headline Error
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-zinc-700/30 text-zinc-300 border border-zinc-600/30">
            <Clock className="w-3.5 h-3.5" />
            Unverified (On Hold)
          </span>
        );
    }
  };

  return (
    <div className="min-h-screen bg-[#0d1117] text-zinc-100 p-4 md:p-8">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8 border-b border-zinc-800 pb-6">
        <div>
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
              <ShieldCheck className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-white tracking-tight">
                Job Verification & Application Filter
              </h1>
              <p className="text-sm text-zinc-400">
                5-Check Verification Engine: Official ATS verification, destination link testing, email MX checks, and candidate fit.
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={handleSyncAll}
            disabled={syncing}
            className="flex items-center gap-2 px-4 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:bg-zinc-800 text-white font-medium text-sm transition shadow-lg shadow-emerald-950/40"
          >
            <RefreshCw className={`w-4 h-4 ${syncing ? 'animate-spin' : ''}`} />
            {syncing ? 'Verifying All...' : 'Re-Verify & Sync All'}
          </button>
        </div>
      </div>

      {/* Metrics Summary Strip */}
      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3 mb-8">
          <div className="bg-[#161b22] border border-zinc-800/80 rounded-xl p-4">
            <span className="text-xs text-zinc-400 font-medium uppercase tracking-wider block">Total Tracked</span>
            <span className="text-2xl font-bold text-white mt-1 block">{summary.total_opportunities}</span>
            <span className="text-[11px] text-zinc-500 mt-0.5 block">Discovered vacancies</span>
          </div>

          <div className="bg-[#161b22] border border-emerald-500/30 rounded-xl p-4 bg-gradient-to-b from-emerald-950/10 to-transparent">
            <span className="text-xs text-emerald-400 font-medium uppercase tracking-wider block">Verified Active</span>
            <span className="text-2xl font-bold text-emerald-400 mt-1 block">{summary.verified_active}</span>
            <span className="text-[11px] text-emerald-500/80 mt-0.5 block">Official ATS open</span>
          </div>

          <div className="bg-[#161b22] border border-amber-500/20 rounded-xl p-4">
            <span className="text-xs text-amber-400 font-medium uppercase tracking-wider block">Closed / Expired</span>
            <span className="text-2xl font-bold text-amber-400 mt-1 block">{summary.verified_closed}</span>
            <span className="text-[11px] text-amber-500/70 mt-0.5 block">Applications rejected</span>
          </div>

          <div className="bg-[#161b22] border border-red-500/20 rounded-xl p-4">
            <span className="text-xs text-red-400 font-medium uppercase tracking-wider block">Broken Links</span>
            <span className="text-2xl font-bold text-red-400 mt-1 block">{summary.broken_links}</span>
            <span className="text-[11px] text-red-400/70 mt-0.5 block">Triggered auto-lookup</span>
          </div>

          <div className="bg-[#161b22] border border-cyan-500/30 rounded-xl p-4 bg-gradient-to-b from-cyan-950/10 to-transparent">
            <span className="text-xs text-cyan-400 font-medium uppercase tracking-wider block">Candidate Fit</span>
            <span className="text-2xl font-bold text-cyan-400 mt-1 block">{summary.eligible_for_application}</span>
            <span className="text-[11px] text-cyan-500/80 mt-0.5 block">0–2 Yrs, Score &ge; 70%</span>
          </div>

          <div className="bg-[#161b22] border border-purple-500/20 rounded-xl p-4">
            <span className="text-xs text-purple-400 font-medium uppercase tracking-wider block">Avg Match Fit</span>
            <span className="text-2xl font-bold text-purple-400 mt-1 block">{summary.average_match_score}%</span>
            <span className="text-[11px] text-purple-400/70 mt-0.5 block">5-Factor algorithm</span>
          </div>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="bg-[#161b22] border border-zinc-800 rounded-xl p-4 mb-6 shadow-sm">
        <div className="flex flex-col lg:flex-row items-stretch lg:items-center justify-between gap-4">
          {/* Search Input */}
          <form onSubmit={handleSearchSubmit} className="flex-1 relative">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              placeholder="Search by job title, company name, recruiter, or domain..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-[#0d1117] border border-zinc-700/80 rounded-lg pl-9 pr-4 py-2 text-sm text-zinc-100 placeholder-zinc-500 focus:outline-none focus:border-emerald-500"
            />
          </form>

          {/* Filters */}
          <div className="flex flex-wrap items-center gap-2.5">
            {/* Status Select */}
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="bg-[#0d1117] border border-zinc-700/80 rounded-lg px-3 py-2 text-xs text-zinc-200 focus:outline-none focus:border-emerald-500"
            >
              <option value="ALL">All Verification Statuses</option>
              <option value="VERIFIED_ACTIVE">Verified Active</option>
              <option value="VERIFIED_POST_ONLY">Recruiter Post Only</option>
              <option value="VERIFIED_CLOSED">Verified Closed</option>
              <option value="VERIFIED_EXPIRED">Expired / Removed</option>
              <option value="LINK_BROKEN">Broken Links</option>
              <option value="UNVERIFIED">Unverified / On Hold</option>
              <option value="FALSE_OR_SUSPICIOUS">Suspicious / Headline</option>
            </select>

            {/* Location Select */}
            <select
              value={locationFilter}
              onChange={(e) => setLocationFilter(e.target.value)}
              className="bg-[#0d1117] border border-zinc-700/80 rounded-lg px-3 py-2 text-xs text-zinc-200 focus:outline-none focus:border-emerald-500"
            >
              <option value="all">All Locations</option>
              <option value="india">India Opportunities</option>
              <option value="remote">Remote (Open to India)</option>
            </select>

            {/* Role Select */}
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="bg-[#0d1117] border border-zinc-700/80 rounded-lg px-3 py-2 text-xs text-zinc-200 focus:outline-none focus:border-emerald-500"
            >
              <option value="all">All Roles</option>
              <option value="devops">DevOps Engineer</option>
              <option value="cloud">Cloud Engineer</option>
              <option value="sre">Site Reliability Engineer (SRE)</option>
              <option value="linux">Linux Administrator / Infra</option>
              <option value="platform">Platform Engineer</option>
            </select>

            {/* Candidate Match Toggle */}
            <button
              onClick={() => setEligibleOnly(!eligibleOnly)}
              className={`flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border transition ${
                eligibleOnly
                  ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-300'
                  : 'bg-[#0d1117] border-zinc-700 text-zinc-400 hover:text-zinc-200'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Harsh Fit Only (&ge;70%, 0-2 yrs)</span>
            </button>
          </div>
        </div>
      </div>

      {/* Opportunities List */}
      {loading ? (
        <div className="flex flex-col items-center justify-center py-24 text-zinc-500">
          <RotateCw className="w-8 h-8 animate-spin text-emerald-500 mb-3" />
          <p className="text-sm">Evaluating vacancies with 5-check verification engine...</p>
        </div>
      ) : opportunities.length === 0 ? (
        <div className="bg-[#161b22] border border-zinc-800 rounded-xl p-12 text-center">
          <ShieldCheck className="w-12 h-12 text-zinc-600 mx-auto mb-3" />
          <h3 className="text-lg font-semibold text-zinc-200">No opportunities match the selected filters</h3>
          <p className="text-sm text-zinc-500 mt-1 max-w-md mx-auto">
            Try adjusting your verification status, location, or match score filters, or click 'Re-Verify & Sync All'.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {opportunities.map((opp) => (
            <div
              key={opp.id}
              className={`bg-[#161b22] border rounded-xl p-5 transition shadow-sm hover:border-zinc-700 ${
                opp.verification_status === 'VERIFIED_ACTIVE'
                  ? 'border-emerald-500/30 bg-gradient-to-r from-emerald-950/10 via-transparent to-transparent'
                  : opp.verification_status === 'LINK_BROKEN'
                  ? 'border-red-500/30'
                  : 'border-zinc-800'
              }`}
            >
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                {/* Job & Company Info */}
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2 mb-2">
                    {getStatusBadge(opp.verification_status)}

                    {opp.is_eligible ? (
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-cyan-500/10 text-cyan-400 border border-cyan-500/30">
                        {opp.match_score}% Fit (0-2 Yrs Compatible)
                      </span>
                    ) : (
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-zinc-800 text-zinc-400 border border-zinc-700">
                        {opp.match_score}% Match ({opp.ineligibility_reason ? opp.ineligibility_reason.split(';')[0] : 'Incompatible'})
                      </span>
                    )}

                    {opp.ats_provider && opp.ats_provider !== 'generic' && opp.ats_provider !== 'none' && (
                      <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-purple-500/10 text-purple-400 border border-purple-500/20 uppercase">
                        ATS: {opp.ats_provider}
                      </span>
                    )}
                  </div>

                  <h3 className="text-lg font-bold text-white tracking-tight flex items-center gap-2">
                    {opp.job_title}
                  </h3>

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-1 text-xs text-zinc-400">
                    <span className="flex items-center gap-1 font-medium text-zinc-200">
                      <Building2 className="w-3.5 h-3.5 text-zinc-400" />
                      {opp.company_name}
                      {opp.company_domain && <span className="text-zinc-500 font-normal">({opp.company_domain})</span>}
                    </span>

                    <span className="flex items-center gap-1">
                      <MapPin className="w-3.5 h-3.5 text-zinc-500" />
                      {opp.location}
                    </span>

                    <span className="flex items-center gap-1">
                      <Briefcase className="w-3.5 h-3.5 text-zinc-500" />
                      {opp.experience_min}–{opp.experience_max} yrs required
                    </span>

                    {opp.recruiter_name && (
                      <span className="flex items-center gap-1 text-zinc-300">
                        <UserCheck className="w-3.5 h-3.5 text-emerald-400" />
                        Recruiter: {opp.recruiter_name} {opp.recruiter_title ? `(${opp.recruiter_title})` : ''}
                      </span>
                    )}
                  </div>

                  {opp.application_email && (
                    <div className="mt-2 text-xs text-zinc-400 flex items-center gap-1.5">
                      <Mail className="w-3.5 h-3.5 text-zinc-500" />
                      <span>Application Email: <code className="bg-zinc-800/80 px-1.5 py-0.5 rounded text-zinc-200">{opp.application_email}</code></span>
                    </div>
                  )}

                  {opp.job_description_snippet && (
                    <p className="mt-2.5 text-xs text-zinc-400 line-clamp-2 leading-relaxed">
                      {opp.job_description_snippet}...
                    </p>
                  )}
                </div>

                {/* Action Buttons */}
                <div className="flex flex-wrap lg:flex-col items-stretch justify-end gap-2 shrink-0 lg:w-48">
                  {opp.application_url && (
                    <a
                      href={opp.application_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-xs text-zinc-200 font-medium transition"
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                      <span>Open Destination</span>
                    </a>
                  )}

                  <button
                    onClick={() => handleOpenEvidence(opp)}
                    className="flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-xs text-zinc-200 font-medium transition"
                  >
                    <Eye className="w-3.5 h-3.5" />
                    <span>View Evidence</span>
                  </button>

                  <button
                    onClick={() => handleVerifySingle(opp.id)}
                    disabled={verifyingId === opp.id}
                    className="flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30 text-xs font-medium transition"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${verifyingId === opp.id ? 'animate-spin' : ''}`} />
                    <span>{verifyingId === opp.id ? 'Verifying...' : 'Recheck Job'}</span>
                  </button>

                  {opp.verification_status === 'LINK_BROKEN' && (
                    <button
                      onClick={() => handleFindReplacement(opp.id)}
                      disabled={findingReplacementId === opp.id}
                      className="flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/30 text-xs font-medium transition"
                    >
                      <Link2 className="w-3.5 h-3.5" />
                      <span>{findingReplacementId === opp.id ? 'Searching...' : 'Find New Link'}</span>
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Verification Evidence Modal */}
      {selectedOppForEvidence && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="bg-[#161b22] border border-zinc-800 rounded-2xl max-w-2xl w-full max-h-[85vh] overflow-y-auto p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-zinc-800 pb-4 mb-4">
              <div>
                <h3 className="text-lg font-bold text-white flex items-center gap-2">
                  <ShieldCheck className="w-5 h-5 text-emerald-400" />
                  Verification Evidence & Audit Trail
                </h3>
                <p className="text-xs text-zinc-400 mt-0.5">
                  {selectedOppForEvidence.job_title} @ {selectedOppForEvidence.company_name}
                </p>
              </div>
              <button
                onClick={() => {
                  setSelectedOppForEvidence(null);
                  setEvidenceDetails(null);
                }}
                className="text-zinc-400 hover:text-white p-1 rounded-lg hover:bg-zinc-800"
              >
                ✕
              </button>
            </div>

            {loadingEvidence ? (
              <div className="py-12 text-center text-zinc-500">
                <RotateCw className="w-6 h-6 animate-spin mx-auto text-emerald-500 mb-2" />
                <p className="text-xs">Loading verification records...</p>
              </div>
            ) : evidenceDetails ? (
              <div className="space-y-4">
                {/* 5-Check Step Summary */}
                <div className="bg-[#0d1117] border border-zinc-800 rounded-xl p-4">
                  <h4 className="text-xs font-bold text-zinc-300 uppercase tracking-wider mb-3">
                    5-Check Verification Sequence Results
                  </h4>

                  {evidenceDetails.verification_records?.[0]?.evidence ? (
                    <div className="space-y-3 text-xs">
                      {/* Check 1 */}
                      <div className="flex items-start gap-2.5">
                        <span className="w-5 h-5 rounded-full bg-zinc-800 text-zinc-300 font-bold flex items-center justify-center text-[10px] shrink-0 mt-0.5">
                          1
                        </span>
                        <div>
                          <span className="font-semibold text-zinc-200">Source Accessibility: </span>
                          <span className="text-zinc-400">
                            {evidenceDetails.verification_records[0].evidence.check_1_source?.reason || 'Verified'}
                          </span>
                        </div>
                      </div>

                      {/* Check 2 */}
                      <div className="flex items-start gap-2.5">
                        <span className="w-5 h-5 rounded-full bg-zinc-800 text-zinc-300 font-bold flex items-center justify-center text-[10px] shrink-0 mt-0.5">
                          2
                        </span>
                        <div>
                          <span className="font-semibold text-zinc-200">Company Identity & Domain: </span>
                          <span className="text-zinc-400">
                            {evidenceDetails.verification_records[0].evidence.check_2_company?.reason || 'Verified'}
                          </span>
                        </div>
                      </div>

                      {/* Check 3 */}
                      <div className="flex items-start gap-2.5">
                        <span className="w-5 h-5 rounded-full bg-zinc-800 text-zinc-300 font-bold flex items-center justify-center text-[10px] shrink-0 mt-0.5">
                          3
                        </span>
                        <div>
                          <span className="font-semibold text-zinc-200">Official Careers / ATS Match: </span>
                          <span className="text-zinc-400">
                            {evidenceDetails.verification_records[0].evidence.check_3_official_listing?.reason || 'Verified'}
                          </span>
                        </div>
                      </div>

                      {/* Check 4 */}
                      <div className="flex items-start gap-2.5">
                        <span className="w-5 h-5 rounded-full bg-zinc-800 text-zinc-300 font-bold flex items-center justify-center text-[10px] shrink-0 mt-0.5">
                          4
                        </span>
                        <div>
                          <span className="font-semibold text-zinc-200">Application Destination URL: </span>
                          <span className="text-zinc-400">
                            {evidenceDetails.verification_records[0].evidence.check_4_app_link?.reason || 'Verified'}
                          </span>
                        </div>
                      </div>

                      {/* Check 5 */}
                      <div className="flex items-start gap-2.5">
                        <span className="w-5 h-5 rounded-full bg-zinc-800 text-zinc-300 font-bold flex items-center justify-center text-[10px] shrink-0 mt-0.5">
                          5
                        </span>
                        <div>
                          <span className="font-semibold text-zinc-200">Application Open & Email MX: </span>
                          <span className="text-zinc-400">
                            {evidenceDetails.verification_records[0].evidence.check_5_accepting?.reason || 'Verified'}
                          </span>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <p className="text-xs text-zinc-500">No raw verification evidence saved yet.</p>
                  )}
                </div>

                {/* Candidate Fit Explanation */}
                <div className="bg-[#0d1117] border border-zinc-800 rounded-xl p-4">
                  <h4 className="text-xs font-bold text-zinc-300 uppercase tracking-wider mb-2">
                    Candidate Profile Evaluation (0-2 Yrs)
                  </h4>
                  <div className="flex items-center justify-between text-xs mb-2">
                    <span className="text-zinc-400">Match Fit Score:</span>
                    <span className="font-bold text-emerald-400">{selectedOppForEvidence.match_score}%</span>
                  </div>
                  <div className="flex items-center justify-between text-xs mb-2">
                    <span className="text-zinc-400">Application Eligibility:</span>
                    <span className={`font-semibold ${selectedOppForEvidence.is_eligible ? 'text-emerald-400' : 'text-zinc-400'}`}>
                      {selectedOppForEvidence.is_eligible ? 'Eligible for Auto-Apply' : 'Ineligible / Held'}
                    </span>
                  </div>
                  {selectedOppForEvidence.ineligibility_reason && (
                    <p className="text-xs text-amber-400/90 mt-1 bg-amber-500/10 p-2.5 rounded border border-amber-500/20">
                      Reason: {selectedOppForEvidence.ineligibility_reason}
                    </p>
                  )}
                </div>

                {/* History Log */}
                {evidenceDetails.history && evidenceDetails.history.length > 0 && (
                  <div className="bg-[#0d1117] border border-zinc-800 rounded-xl p-4">
                    <h4 className="text-xs font-bold text-zinc-300 uppercase tracking-wider mb-2">
                      Verification State History
                    </h4>
                    <div className="space-y-2">
                      {evidenceDetails.history.map((h: any) => (
                        <div key={h.id} className="text-xs text-zinc-400 border-l-2 border-zinc-700 pl-2.5 py-1">
                          <span className="font-semibold text-zinc-300">{h.previous_status} &rarr; {h.new_status}</span>
                          <p className="text-[11px] text-zinc-500">{h.reason} ({new Date(h.created_at).toLocaleTimeString()})</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
