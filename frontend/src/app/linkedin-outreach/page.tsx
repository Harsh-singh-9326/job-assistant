'use client';

import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import {
  Linkedin,
  Mail,
  Send,
  Sparkles,
  ExternalLink,
  CheckCircle2,
  AlertCircle,
  RotateCw,
  Search,
  Filter,
  Building2,
  MapPin,
  FileText,
  UserCheck,
  ChevronDown,
  ChevronUp,
  X,
  Clock,
  Briefcase,
  Award,
  Globe,
  Download,
  Eye,
  Check
} from 'lucide-react';
import { api } from '@/lib/api';

function formatPostedAge(iso?: string | null): { label: string; isUnderOneHour: boolean } {
  if (!iso) return { label: 'Recently posted', isUnderOneHour: false };
  const parsed = new Date(iso.endsWith('Z') || /[+-]\d{2}:\d{2}$/.test(iso) ? iso : `${iso}Z`);
  if (Number.isNaN(parsed.getTime())) return { label: 'Recently posted', isUnderOneHour: false };
  const diffMs = Math.max(0, Date.now() - parsed.getTime());
  const mins = Math.floor(diffMs / 60000);
  if (mins < 60) {
    return { label: mins <= 1 ? 'Just now' : `${mins}m ago`, isUnderOneHour: true };
  }
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) {
    return { label: `${hrs}h ago`, isUnderOneHour: false };
  }
  const days = Math.floor(hrs / 24);
  return { label: `${days}d ago`, isUnderOneHour: false };
}

export default function LinkedInOutreachPage() {
  const [posts, setPosts] = useState<any[]>([]);
  const [messages, setMessages] = useState<any[]>([]);
  const [tab, setTab] = useState<'posts' | 'messages'>('posts');
  const [loading, setLoading] = useState(true);
  const [crawling, setCrawling] = useState(false);

  // Filters State
  const [timeWindow, setTimeWindow] = useState<string>('all');
  const [locationFilter, setLocationFilter] = useState<string>('all');
  const [categoryFilter, setCategoryFilter] = useState<string>('all');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [minScoreFilter, setMinScoreFilter] = useState<number | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>('');

  // Modals State
  const [selectedPostForEmail, setSelectedPostForEmail] = useState<any | null>(null);
  const [selectedPostForJd, setSelectedPostForJd] = useState<any | null>(null);
  const [selectedPostForRationale, setSelectedPostForRationale] = useState<any | null>(null);

  // Email form state
  const [customSubject, setCustomSubject] = useState('');
  const [customBody, setCustomBody] = useState('');
  const [resumeChoice, setResumeChoice] = useState<'tailored' | 'original'>('tailored');
  const [dispatching, setDispatching] = useState(false);
  const [dispatchSuccess, setDispatchSuccess] = useState<string | null>(null);
  const [savingDraft, setSavingDraft] = useState(false);
  const [downloadingResume, setDownloadingResume] = useState<string | null>(null);
  const [candidateProfile, setCandidateProfile] = useState<{
    name: string;
    email: string;
    phone: string;
    headline: string;
  }>({ name: 'Your Profile', email: '', phone: '', headline: '' });

  const loadData = async () => {
    try {
      setLoading(true);
      const params: any = {};
      if (timeWindow !== 'all') params.time_window = timeWindow;
      if (locationFilter !== 'all') params.location = locationFilter;
      if (categoryFilter !== 'all') params.category = categoryFilter;
      if (statusFilter !== 'all') params.status = statusFilter;
      if (minScoreFilter !== null) params.min_score = minScoreFilter;

      const [postsRes, msgsRes, meRes, profRes] = await Promise.all([
        api.getLinkedInPosts(params).catch(() => []),
        api.getOutreachMessages().catch(() => ({ items: [] })),
        api.getMe().catch(() => null),
        api.getProfile().catch(() => null),
      ]);
      if (meRes || profRes) {
        const expName = meRes?.full_name || profRes?.onboarding_data?.resume?.extracted_name || 'Your Profile';
        setCandidateProfile({
          name: expName,
          email: meRes?.email || '',
          phone: profRes?.phone || '',
          headline: profRes?.headline || 'Verified Profile',
        });
      }
      setPosts(postsRes);
      const liMsgs = (msgsRes.items || []).filter((m: any) =>
        m.channel?.includes('linkedin')
      );
      setMessages(liMsgs);
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [timeWindow, locationFilter, categoryFilter, statusFilter, minScoreFilter]);

  const handleCrawlFresh = async () => {
    try {
      setCrawling(true);
      const res = await api.crawlLinkedInPosts();
      toast.success('LinkedIn stream discovery complete', { description: res.message });
      loadData();
    } catch (e: any) {
      toast.error('Discovery failed', { description: e.message });
    } finally {
      setCrawling(false);
    }
  };

  const handleDownloadResume = async (post: any) => {
    try {
      setDownloadingResume(post.id);
      const cleanCand = candidateProfile.name.replace(/[^a-zA-Z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'Candidate';
      const cleanComp = post.company_name?.replace(/[^a-zA-Z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'Company';
      const cleanRole = post.extracted_job_title?.replace(/[^a-zA-Z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'Role';
      await api.downloadLinkedInResume(post.id, `${cleanCand}_${cleanComp}_${cleanRole}_Resume.pdf`);
    } catch (err: any) {
      toast.error('Resume download failed', { description: err.message });
    } finally {
      setDownloadingResume(null);
    }
  };

  const openEmailModal = (post: any) => {
    setSelectedPostForEmail(post);
    setResumeChoice('tailored');
    const cName = candidateProfile.name !== 'Your Profile' ? candidateProfile.name : 'Candidate';
    const cContact = [candidateProfile.phone, candidateProfile.email].filter(Boolean).join(' | ');
    setCustomSubject(post.generated_email_subject || `Application for ${post.extracted_job_title} - ${cName}`);
    setCustomBody(
      post.generated_email_body ||
      `Hi ${post.author_name?.split(' ')[0] || 'Hiring Team'},\n\n` +
      `Reaching out regarding the ${post.extracted_job_title} opening at ${post.company_name}. ` +
      `I've attached my tailored resume for your review and would welcome a brief conversation on how my skills align with your team.\n\n` +
      `Best regards,\n${cName}` + (cContact ? `\n${cContact}` : '')
    );
    setDispatchSuccess(null);
  };

  const handleSaveDraft = async () => {
    if (!selectedPostForEmail) return;
    try {
      setSavingDraft(true);
      await api.updateLinkedInEmail(selectedPostForEmail.id, {
        subject: customSubject,
        body: customBody
      });
      toast.success('Email draft updated');
      loadData();
    } catch (e: any) {
      toast.error('Failed to save draft', { description: e.message });
    } finally {
      setSavingDraft(false);
    }
  };

  const handleDispatchEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPostForEmail) return;

    try {
      setDispatching(true);
      await api.applyLinkedInPostEmail(selectedPostForEmail.id, {
        resume_type: resumeChoice,
        custom_subject: customSubject,
        custom_body: customBody
      });
      setDispatchSuccess(`Application email with 1-page ATS resume dispatched to ${selectedPostForEmail.extracted_email}!`);
      toast.success('Application email dispatched');
      setTimeout(() => {
        setSelectedPostForEmail(null);
        loadData();
      }, 1500);
    } catch (err: any) {
      toast.error('Dispatch failed', { description: err.message });
    } finally {
      setDispatching(false);
    }
  };

  const handleApplyLink = async (post: any) => {
    if (!post.extracted_application_url) return;
    try {
      window.open(post.extracted_application_url, '_blank');
      await api.applyLinkedInPostLink(post.id);
      loadData();
    } catch (e: any) {
      console.error(e);
    }
  };

  // Local search filtering
  const displayPosts = posts.filter((p) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      p.extracted_job_title?.toLowerCase().includes(q) ||
      p.company_name?.toLowerCase().includes(q) ||
      p.author_name?.toLowerCase().includes(q) ||
      p.post_content?.toLowerCase().includes(q) ||
      p.extracted_location?.toLowerCase().includes(q)
    );
  });

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-7xl mx-auto w-full">
      {/* Header */}
      <div className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
            Live Recruiter Stream
          </div>
          <h1 className="mt-1 text-xl font-semibold tracking-tight text-ink sm:text-2xl">
            LinkedIn Recruiter Job Posts
          </h1>
          <p className="mt-1 max-w-2xl text-sm text-ink-secondary">
            Discovers genuine recruiter hiring posts published in the last 1h (<code className="font-mono text-xs text-ink">f_TPR=r3600</code>) and 24h, evaluates 5-factor fit, tailors 1-page ATS resumes, and dispatches via SMTP.
          </p>
        </div>

        <button
          onClick={handleCrawlFresh}
          disabled={crawling}
          className="inline-flex h-9 items-center gap-2 rounded-md bg-brand-600 px-3.5 text-xs font-medium text-white shadow-card transition-colors hover:bg-brand-700 disabled:opacity-50 self-start sm:self-auto"
        >
          <RotateCw className={`h-3.5 w-3.5 ${crawling ? 'animate-spin' : ''}`} />
          <span>{crawling ? 'Scanning Streams…' : 'Discover Fresh Posts'}</span>
        </button>
      </div>

      {/* Tabs */}
      <div className="flex items-center justify-between border-b border-slate-200 pb-2">
        <div className="flex bg-slate-100 p-1 rounded-xl border border-slate-200 text-xs font-semibold">
          <button
            onClick={() => setTab('posts')}
            className={`px-4 py-2 rounded-lg transition-all flex items-center gap-2 ${
              tab === 'posts' ? 'bg-white text-blue-600 shadow-sm font-bold' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Sparkles className="w-4 h-4 text-blue-600" />
            <span>Recruiter Hiring Posts ({displayPosts.length})</span>
          </button>
          <button
            onClick={() => setTab('messages')}
            className={`px-4 py-2 rounded-lg transition-all flex items-center gap-2 ${
              tab === 'messages' ? 'bg-white text-blue-600 shadow-sm font-bold' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Linkedin className="w-4 h-4 text-slate-500" />
            <span>Connection Notes ({messages.length})</span>
          </button>
        </div>

        <div className="text-xs text-slate-500 font-medium hidden sm:block">
          Candidate Profile: <strong className="text-slate-800">{candidateProfile.name}</strong>
          {candidateProfile.email ? ` (${candidateProfile.email})` : ''}
        </div>
      </div>

      {tab === 'posts' && (
        <>
          {/* Filters Bar */}
          <div className="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-sm space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-2 text-xs font-bold text-slate-700">
              <span className="flex items-center gap-1.5">
                <Filter className="w-4 h-4 text-blue-600" />
                Discovery & Evaluation Filters
              </span>
              <span className="text-slate-400 font-normal">
                Showing {displayPosts.length} matching posts
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3">
              {/* Time Window */}
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">Time Window</label>
                <select
                  value={timeWindow}
                  onChange={(e) => setTimeWindow(e.target.value)}
                  className="w-full text-xs bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-2 font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="all">All Windows</option>
                  <option value="r3600">⚡ Last 1 Hour</option>
                  <option value="r86400">📅 Last 24 Hours</option>
                  <option value="r259200">🗓️ Last 3 Days</option>
                </select>
              </div>

              {/* Location */}
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">Location</label>
                <select
                  value={locationFilter}
                  onChange={(e) => setLocationFilter(e.target.value)}
                  className="w-full text-xs bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-2 font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="all">All Locations</option>
                  <option value="india">🇮🇳 India (Bengaluru/Mumbai/Delhi)</option>
                  <option value="remote">🌐 Remote Worldwide / India</option>
                </select>
              </div>

              {/* Category */}
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">Role Category</label>
                <select
                  value={categoryFilter}
                  onChange={(e) => setCategoryFilter(e.target.value)}
                  className="w-full text-xs bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-2 font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="all">All Roles</option>
                  <option value="cloud">Cloud Engineer</option>
                  <option value="devops">DevOps Engineer</option>
                  <option value="sre">Site Reliability Engineer (SRE)</option>
                  <option value="platform">Platform Engineer</option>
                  <option value="support">Cloud Support / Linux</option>
                </select>
              </div>

              {/* Status */}
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">Status</label>
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="w-full text-xs bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-2 font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="all">All Statuses</option>
                  <option value="not_applied">⏳ Not Applied</option>
                  <option value="applied">✅ Applied (Email / Link)</option>
                </select>
              </div>

              {/* Min Match Score */}
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">Match Score</label>
                <select
                  value={minScoreFilter === null ? 'all' : minScoreFilter.toString()}
                  onChange={(e) => setMinScoreFilter(e.target.value === 'all' ? null : Number(e.target.value))}
                  className="w-full text-xs bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-2 font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="all">All Matches</option>
                  <option value="85">🌟 85%+ (Excellent Fit)</option>
                  <option value="70">🎯 70%+ (Good Fit)</option>
                </select>
              </div>
            </div>

            {/* Keyword Search */}
            <div className="relative pt-1">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3.5" />
              <input
                type="text"
                placeholder="Search job title, company, recruiter name, or skills..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-9 pr-4 py-2 text-xs bg-slate-50 border border-slate-200 rounded-xl text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          {/* Posts List */}
          <div className="space-y-4">
            {loading ? (
              <div className="bg-white p-12 rounded-2xl border border-slate-200 text-center space-y-3">
                <RotateCw className="w-6 h-6 text-blue-600 animate-spin mx-auto" />
                <p className="text-xs text-slate-500 font-semibold">Loading discovered recruiter posts...</p>
              </div>
            ) : displayPosts.length === 0 ? (
              <div className="bg-white p-12 rounded-2xl border border-slate-200 text-center space-y-3">
                <AlertCircle className="w-8 h-8 text-slate-400 mx-auto" />
                <h3 className="text-sm font-bold text-slate-800">No recruitment posts found</h3>
                <p className="text-xs text-slate-500 max-w-md mx-auto">
                  No recruiter posts match your active filter criteria. Try broadening your filter or trigger a fresh discovery scan.
                </p>
                <button
                  onClick={handleCrawlFresh}
                  className="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-bold inline-flex items-center gap-1.5"
                >
                  <RotateCw className="w-3.5 h-3.5" />
                  <span>Discover Fresh Posts</span>
                </button>
              </div>
            ) : (
              displayPosts.map((post) => {
                const age = formatPostedAge(post.published_at);
                const isOneHour = age.isUnderOneHour;
                const score = Math.round(post.match_score || 0);
                const isExcellent = score >= 85;
                const isGood = score >= 70 && score < 85;
                const isApplied = post.status?.startsWith('applied');

                return (
                  <div
                    key={post.id}
                    className={`bg-white rounded-2xl border transition-all duration-200 p-5 sm:p-6 space-y-4 shadow-sm hover:shadow-md ${
                      isOneHour ? 'border-emerald-300 ring-1 ring-emerald-200/60' : 'border-slate-200'
                    }`}
                  >
                    {/* Header: Author + Role + Score */}
                    <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                      <div className="flex items-start gap-3">
                        <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-700 text-white font-bold text-lg flex items-center justify-center flex-shrink-0 shadow-sm">
                          {post.author_name?.charAt(0) || 'L'}
                        </div>
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="font-bold text-sm sm:text-base text-slate-900 leading-tight">
                              {post.extracted_job_title || 'Engineering Opportunity'}
                            </h3>
                            <span
                              className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full flex items-center gap-1 ${
                                isOneHour
                                  ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                                  : 'bg-slate-100 text-slate-600 border border-slate-200'
                              }`}
                            >
                              {isOneHour ? (
                                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                              ) : (
                                <Clock className="w-2.5 h-2.5 text-slate-500" />
                              )}
                              <span>{age.label}</span>
                            </span>
                            <span
                              className={`text-[10px] font-bold px-2 py-0.5 rounded-full flex items-center gap-1 ${
                                isExcellent
                                  ? 'bg-emerald-100 text-emerald-900 border border-emerald-300'
                                  : isGood
                                  ? 'bg-blue-100 text-blue-900 border border-blue-300'
                                  : 'bg-amber-100 text-amber-900 border border-amber-300'
                              }`}
                            >
                              <Sparkles className="w-3 h-3" />
                              <span>{score}% Match ({isExcellent ? 'Excellent' : isGood ? 'Good' : 'Moderate'})</span>
                            </span>
                          </div>

                          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600 mt-1">
                            <span className="font-bold text-slate-900 flex items-center gap-1">
                              <Building2 className="w-3.5 h-3.5 text-slate-500" />
                              {post.company_name}
                            </span>
                            <span>&bull;</span>
                            <span className="flex items-center gap-1 text-slate-600">
                              <MapPin className="w-3.5 h-3.5 text-slate-400" />
                              {post.extracted_location}
                            </span>
                            {post.experience_required && (
                              <>
                                <span>&bull;</span>
                                <span className="flex items-center gap-1 text-purple-700 font-semibold">
                                  <Briefcase className="w-3.5 h-3.5 text-purple-500" />
                                  {post.experience_required}
                                </span>
                              </>
                            )}
                          </div>

                          <p className="text-xs text-slate-500 mt-1 font-medium">
                            Posted by <strong className="text-slate-700">{post.author_name}</strong> &bull; {post.author_headline}
                          </p>
                        </div>
                      </div>

                      {/* Right Header Status / Links */}
                      <div className="flex items-center gap-2 self-start sm:self-auto">
                        {isApplied ? (
                          <span className="px-3 py-1 rounded-xl bg-emerald-50 border border-emerald-300 text-emerald-800 text-xs font-bold flex items-center gap-1.5">
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                            <span>{post.status === 'applied_via_email' ? 'Applied via Email' : 'Applied via Link'}</span>
                          </span>
                        ) : (
                          <span className="px-3 py-1 rounded-xl bg-slate-100 text-slate-600 text-xs font-semibold">
                            New Lead
                          </span>
                        )}

                        {post.post_url && (
                          <a
                            href={post.post_url}
                            target="_blank"
                            rel="noreferrer"
                            className="p-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-600 text-xs font-semibold flex items-center gap-1 transition"
                            title="Open original LinkedIn post"
                          >
                            <ExternalLink className="w-3.5 h-3.5" />
                            <span className="hidden sm:inline">LinkedIn Post</span>
                          </a>
                        )}
                      </div>
                    </div>

                    {/* Skill Tags */}
                    {post.required_skills && post.required_skills.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[11px] font-bold text-slate-500 mr-1">Skills:</span>
                        {post.required_skills.map((skill: string, idx: number) => (
                          <span
                            key={idx}
                            className="bg-slate-100 text-slate-700 text-[11px] font-semibold px-2.5 py-0.5 rounded-lg border border-slate-200"
                          >
                            {skill}
                          </span>
                        ))}
                      </div>
                    )}

                    {/* Post Excerpt Preview */}
                    <div className="p-3.5 bg-slate-50/80 rounded-xl border border-slate-200/70 text-xs text-slate-700 whitespace-pre-line line-clamp-3 font-sans">
                      {post.post_content}
                    </div>

                    {/* Action Bar */}
                    <div className="pt-3 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      {/* Left: Contact Info */}
                      <div className="text-xs">
                        {post.extracted_email ? (
                          <div className="flex items-center gap-1.5 text-emerald-900 font-bold">
                            <Mail className="w-4 h-4 text-emerald-600 flex-shrink-0" />
                            <span>Recruiter Email: <code className="bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-200">{post.extracted_email}</code></span>
                          </div>
                        ) : post.extracted_application_url ? (
                          <div className="flex items-center gap-1.5 text-blue-900 font-bold">
                            <Globe className="w-4 h-4 text-blue-600 flex-shrink-0" />
                            <span>Application URL: <a href={post.extracted_application_url} target="_blank" rel="noreferrer" className="underline truncate max-w-xs">{post.extracted_application_url}</a></span>
                          </div>
                        ) : (
                          <span className="text-slate-400 font-medium">Apply via direct LinkedIn post comment or author profile</span>
                        )}
                      </div>

                      {/* Right: Action Buttons */}
                      <div className="flex flex-wrap items-center gap-2 self-end sm:self-auto">
                        {/* View JD Button */}
                        <button
                          onClick={() => setSelectedPostForJd(post)}
                          className="px-3 py-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center gap-1 transition"
                        >
                          <Eye className="w-3.5 h-3.5 text-slate-500" />
                          <span>View JD</span>
                        </button>

                        {/* Match Rationale Button */}
                        <button
                          onClick={() => setSelectedPostForRationale(post)}
                          className="px-3 py-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center gap-1 transition"
                        >
                          <Award className="w-3.5 h-3.5 text-blue-600" />
                          <span>Match Rationale</span>
                        </button>

                        {/* View/Download Tailored Resume */}
                        <button
                          onClick={() => handleDownloadResume(post)}
                          disabled={downloadingResume === post.id}
                          className="px-3 py-1.5 rounded-xl border border-blue-200 bg-blue-50/50 hover:bg-blue-100/50 text-blue-800 text-xs font-bold flex items-center gap-1 transition disabled:opacity-50"
                        >
                          <Download className="w-3.5 h-3.5 text-blue-600" />
                          <span>{downloadingResume === post.id ? 'Generating...' : '1-Page ATS Resume'}</span>
                        </button>

                        {/* Apply / Email Buttons */}
                        {post.extracted_email ? (
                          <button
                            onClick={() => openEmailModal(post)}
                            className="px-4 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold flex items-center gap-1.5 shadow-sm transition active:scale-95"
                          >
                            <Mail className="w-3.5 h-3.5" />
                            <span>{isApplied ? 'Edit / Resend Email' : 'Apply via Email / SMTP'}</span>
                          </button>
                        ) : post.extracted_application_url ? (
                          <button
                            onClick={() => handleApplyLink(post)}
                            className="px-4 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold flex items-center gap-1.5 shadow-sm transition active:scale-95"
                          >
                            <ExternalLink className="w-3.5 h-3.5" />
                            <span>Apply on Portal &rarr;</span>
                          </button>
                        ) : null}
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </>
      )}

      {/* Tab 2: LinkedIn Connection Notes */}
      {tab === 'messages' && (
        <div className="space-y-4">
          {messages.length === 0 ? (
            <div className="bg-white p-12 rounded-2xl border border-slate-200 text-center space-y-2">
              <Linkedin className="w-8 h-8 text-blue-600 mx-auto" />
              <h3 className="text-sm font-bold text-slate-800">No Connection Notes Drafted Yet</h3>
              <p className="text-xs text-slate-500">
                Connection notes drafted during recruiter discovery cycles will appear here for 1-click review and copy.
              </p>
            </div>
          ) : (
            messages.map((msg) => (
              <div key={msg.id} className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-bold text-sm text-slate-900">
                    {msg.recruiter?.full_name} &bull; <span className="text-slate-500">{msg.recruiter?.title}</span>
                  </h3>
                  <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-blue-100 text-blue-800">
                    {msg.status.toUpperCase()}
                  </span>
                </div>
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-100 text-xs text-slate-800 whitespace-pre-line font-sans">
                  {msg.body}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* MODAL 1: View JD Modal */}
      {selectedPostForJd && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-3 sm:p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[88vh] flex flex-col shadow-2xl border border-slate-200">
            <div className="p-4 sm:p-5 border-b border-slate-100 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-base sm:text-lg font-bold text-slate-900">
                  {selectedPostForJd.extracted_job_title}
                </h2>
                <p className="text-xs text-slate-500">
                  {selectedPostForJd.company_name} &bull; {selectedPostForJd.extracted_location}
                </p>
              </div>
              <button
                onClick={() => setSelectedPostForJd(null)}
                className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-5 overflow-y-auto space-y-4 text-xs text-slate-700">
              <div className="bg-slate-50 p-3 rounded-xl border border-slate-200 space-y-1">
                <div><strong>Author:</strong> {selectedPostForJd.author_name} ({selectedPostForJd.author_headline})</div>
                {selectedPostForJd.author_profile_url && (
                  <div>
                    <strong>Author Profile:</strong>{' '}
                    <a href={selectedPostForJd.author_profile_url} target="_blank" rel="noreferrer" className="text-blue-600 underline">
                      {selectedPostForJd.author_profile_url}
                    </a>
                  </div>
                )}
                {selectedPostForJd.experience_required && (
                  <div><strong>Required Experience:</strong> {selectedPostForJd.experience_required}</div>
                )}
                {selectedPostForJd.application_instructions && (
                  <div><strong>Instructions:</strong> {selectedPostForJd.application_instructions}</div>
                )}
              </div>

              <div>
                <h4 className="font-bold text-slate-900 uppercase tracking-wider text-[11px] mb-1.5">Full Recruiter Post Description:</h4>
                <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 whitespace-pre-line leading-relaxed font-sans text-slate-800">
                  {selectedPostForJd.post_content}
                </div>
              </div>
            </div>

            <div className="p-4 border-t border-slate-100 flex justify-end gap-2">
              <button
                onClick={() => setSelectedPostForJd(null)}
                className="px-4 py-2 rounded-xl text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 2: Match Rationale Modal */}
      {selectedPostForRationale && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-3 sm:p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[88vh] flex flex-col shadow-2xl border border-slate-200">
            <div className="p-4 sm:p-5 border-b border-slate-100 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
                  <Award className="w-5 h-5 text-blue-600" />
                  <span>Candidate Match Breakdown</span>
                </h2>
                <p className="text-xs text-slate-500">
                  Evaluation for {selectedPostForRationale.extracted_job_title} at {selectedPostForRationale.company_name}
                </p>
              </div>
              <button
                onClick={() => setSelectedPostForRationale(null)}
                className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-5 overflow-y-auto space-y-4 text-xs">
              {/* Overall Score Badge */}
              <div className="p-4 rounded-xl bg-gradient-to-r from-blue-50 to-indigo-50 border border-blue-200 flex items-center justify-between">
                <div>
                  <div className="text-xs text-blue-800 font-bold uppercase tracking-wider">Overall Match Score</div>
                  <div className="text-2xl font-black text-blue-900 mt-0.5">{selectedPostForRationale.match_score}%</div>
                </div>
                <div className="text-right">
                  <span className="px-3 py-1 rounded-full text-xs font-bold bg-blue-600 text-white">
                    {selectedPostForRationale.match_score >= 85 ? 'Excellent Fit' : selectedPostForRationale.match_score >= 70 ? 'Good Fit' : 'Moderate Fit'}
                  </span>
                </div>
              </div>

              {/* 5-Factor Weights Overview */}
              <div className="space-y-2">
                <h4 className="font-bold text-slate-800 text-[11px] uppercase tracking-wider">Scoring Weight Distribution</h4>
                <div className="grid grid-cols-5 gap-2 text-center text-[10px]">
                  <div className="p-2 bg-slate-50 border border-slate-200 rounded-lg">
                    <div className="font-black text-slate-800">25%</div>
                    <div className="text-slate-500">Title Match</div>
                  </div>
                  <div className="p-2 bg-slate-50 border border-slate-200 rounded-lg">
                    <div className="font-black text-slate-800">30%</div>
                    <div className="text-slate-500">Skills Overlap</div>
                  </div>
                  <div className="p-2 bg-slate-50 border border-slate-200 rounded-lg">
                    <div className="font-black text-slate-800">20%</div>
                    <div className="text-slate-500">Experience</div>
                  </div>
                  <div className="p-2 bg-slate-50 border border-slate-200 rounded-lg">
                    <div className="font-black text-slate-800">15%</div>
                    <div className="text-slate-500">Location</div>
                  </div>
                  <div className="p-2 bg-slate-50 border border-slate-200 rounded-lg">
                    <div className="font-black text-slate-800">10%</div>
                    <div className="text-slate-500">Recency</div>
                  </div>
                </div>
              </div>

              {/* Detailed Explanation */}
              <div>
                <h4 className="font-bold text-slate-800 text-[11px] uppercase tracking-wider mb-1.5">Algorithmic Analysis & Rationale</h4>
                <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 font-mono text-[11px] text-slate-800 whitespace-pre-line leading-relaxed">
                  {selectedPostForRationale.match_explanation || 'No rationale available for this post.'}
                </div>
              </div>
            </div>

            <div className="p-4 border-t border-slate-100 flex justify-end">
              <button
                onClick={() => setSelectedPostForRationale(null)}
                className="px-4 py-2 rounded-xl text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 3: View / Edit & Send Application Email Modal */}
      {selectedPostForEmail && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-3 sm:p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[92vh] flex flex-col shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95 duration-150">
            {/* Modal Header */}
            <div className="p-4 sm:p-5 border-b border-slate-100 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
                  <Mail className="w-5 h-5 text-emerald-600" />
                  <span>Review & Dispatch Application Email</span>
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Recruiter: <strong className="text-slate-800">{selectedPostForEmail.extracted_email}</strong> &bull; {selectedPostForEmail.extracted_job_title} at {selectedPostForEmail.company_name}
                </p>
              </div>
              <button onClick={() => setSelectedPostForEmail(null)} className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Body */}
            <form onSubmit={handleDispatchEmail} className="p-4 sm:p-6 overflow-y-auto space-y-4 text-xs sm:text-sm">
              {dispatchSuccess && (
                <div className="p-3 bg-emerald-50 rounded-xl border border-emerald-300 text-emerald-900 font-semibold flex items-center gap-2 text-xs">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
                  <span>{dispatchSuccess}</span>
                </div>
              )}

              {/* Resume Attachment Badge */}
              <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <FileText className="w-5 h-5 text-blue-600 flex-shrink-0" />
                  <div>
                    <div className="text-xs font-bold text-slate-800">
                      Tailored 1-Page ATS Resume Attached
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Generated strictly from {candidateProfile.name}&apos;s verified resume &amp; profile
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => handleDownloadResume(selectedPostForEmail)}
                  className="px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-white text-xs font-semibold text-slate-700 flex items-center gap-1"
                >
                  <Download className="w-3.5 h-3.5 text-blue-600" />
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
                  className="w-full px-3 py-2 bg-white border border-slate-300 rounded-xl text-xs text-slate-800 font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              {/* Body */}
              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                  Email Pitch (Tailored to Recruiter Post)
                </label>
                <textarea
                  rows={9}
                  required
                  value={customBody}
                  onChange={(e) => setCustomBody(e.target.value)}
                  className="w-full px-3 py-2 bg-white border border-slate-300 rounded-xl text-xs text-slate-800 font-sans leading-relaxed focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              {/* Actions */}
              <div className="pt-3 border-t border-slate-100 flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={handleSaveDraft}
                  disabled={savingDraft}
                  className="px-4 py-2 rounded-xl text-xs font-semibold border border-slate-300 text-slate-700 hover:bg-slate-100 transition disabled:opacity-50"
                >
                  {savingDraft ? 'Saving Draft...' : 'Save Draft'}
                </button>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setSelectedPostForEmail(null)}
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
                    <span>{dispatching ? 'Dispatching via SMTP...' : 'Send Application via SMTP'}</span>
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
