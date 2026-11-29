'use client';

import React, { useEffect, useState } from 'react';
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
  X
} from 'lucide-react';
import { api } from '@/lib/api';

export default function LinkedInOutreachPage() {
  const [tab, setTab] = useState<'posts' | 'messages'>('posts');
  const [posts, setPosts] = useState<any[]>([]);
  const [messages, setMessages] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [crawling, setCrawling] = useState(false);
  const [filterEmailOnly, setFilterEmailOnly] = useState(false);

  // Email Apply Modal State
  const [selectedPost, setSelectedPost] = useState<any | null>(null);
  const [resumeChoice, setResumeChoice] = useState<'tailored' | 'original'>('tailored');
  const [customSubject, setCustomSubject] = useState('');
  const [customBody, setCustomBody] = useState('');
  const [dispatching, setDispatching] = useState(false);
  const [dispatchSuccess, setDispatchSuccess] = useState<string | null>(null);

  const loadData = async () => {
    try {
      setLoading(true);
      const [postsRes, msgsRes] = await Promise.all([
        api.getLinkedInPosts().catch(() => []),
        api.getOutreachMessages().catch(() => ({ items: [] }))
      ]);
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
  }, []);

  const handleCrawlFresh = async () => {
    try {
      setCrawling(true);
      const res = await api.crawlLinkedInPosts();
      alert(`Crawler finished! ${res.message}`);
      loadData();
    } catch (e: any) {
      alert(`Error crawling LinkedIn recruitment posts: ${e.message}`);
    } finally {
      setCrawling(false);
    }
  };

  const openEmailModal = (post: any) => {
    setSelectedPost(post);
    setResumeChoice('tailored');
    setCustomSubject(`Application: ${post.extracted_job_title} - Cloud & DevOps Specialist`);
    setCustomBody(
      `Dear ${post.author_name.split(' ')[0]} and the ${post.company_name} Hiring Team,\n\n` +
      `I came across your recruitment post on LinkedIn regarding the ${post.extracted_job_title} role at ${post.company_name}.\n\n` +
      `With hands-on background in AWS Cloud infrastructure, Linux server administration, container automation (Docker/Kubernetes), and CI/CD pipelines, I am very enthusiastic about how my skills align with your engineering initiatives.\n\n` +
      `I have attached my tailored resume for your review. I am based in ${post.extracted_location.split('/')[0].trim()} and available for an immediate discussion.\n\n` +
      `Thank you for your time and consideration.\n`
    );
    setDispatchSuccess(null);
  };

  const handleDispatchEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPost) return;

    try {
      setDispatching(true);
      const res = await api.applyLinkedInPostEmail(selectedPost.id, {
        resume_type: resumeChoice,
        custom_subject: customSubject,
        custom_body: customBody
      });
      setDispatchSuccess(`Application email successfully dispatched to ${selectedPost.extracted_email}!`);
      setTimeout(() => {
        setSelectedPost(null);
        loadData();
      }, 1500);
    } catch (err: any) {
      alert(`Dispatch error: ${err.message}`);
    } finally {
      setDispatching(false);
    }
  };

  const filteredPosts = posts.filter(p => {
    if (filterEmailOnly && !p.extracted_email) return false;
    return true;
  });

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-6xl mx-auto w-full">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
            <Linkedin className="w-6 h-6 text-blue-600" />
            <span>LinkedIn Recruitment Posts & Lead Stream</span>
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 mt-1">
            Autonomous algorithm that discovers active hiring posts, extracts full JD & recruiter emails, and dispatches tailored email applications.
          </p>
        </div>

        <button
          onClick={handleCrawlFresh}
          disabled={crawling}
          className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs flex items-center gap-2 shadow-md shadow-blue-600/20 active:scale-95 transition disabled:opacity-50 self-start sm:self-auto"
        >
          <RotateCw className={`w-3.5 h-3.5 ${crawling ? 'animate-spin' : ''}`} />
          <span>{crawling ? 'Scanning LinkedIn Feeds...' : 'Discover Fresh Posts'}</span>
        </button>
      </div>

      {/* Tabs */}
      <div className="flex items-center justify-between border-b border-slate-200 pb-3">
        <div className="flex bg-slate-100 p-1 rounded-xl border border-slate-200 text-xs font-semibold">
          <button
            onClick={() => setTab('posts')}
            className={`px-3.5 py-1.5 rounded-lg transition-all flex items-center gap-2 ${
              tab === 'posts' ? 'bg-white text-blue-600 shadow-sm font-bold' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Sparkles className="w-3.5 h-3.5 text-blue-600" />
            <span>Hiring Posts & Direct Email Leads ({posts.length})</span>
          </button>
          <button
            onClick={() => setTab('messages')}
            className={`px-3.5 py-1.5 rounded-lg transition-all flex items-center gap-2 ${
              tab === 'messages' ? 'bg-white text-blue-600 shadow-sm font-bold' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Linkedin className="w-3.5 h-3.5 text-slate-500" />
            <span>Connection Notes ({messages.length})</span>
          </button>
        </div>

        {tab === 'posts' && (
          <label className="flex items-center gap-2 text-xs font-semibold text-slate-600 cursor-pointer">
            <input
              type="checkbox"
              checked={filterEmailOnly}
              onChange={(e) => setFilterEmailOnly(e.target.checked)}
              className="rounded text-blue-600 focus:ring-blue-500"
            />
            <span>Has Direct Recruiter Email Only</span>
          </label>
        )}
      </div>

      {/* Tab 1: LinkedIn Recruitment Posts */}
      {tab === 'posts' && (
        <div className="space-y-4">
          {filteredPosts.length === 0 ? (
            <div className="bg-white p-8 rounded-2xl border border-slate-200 text-center text-xs text-slate-500">
              No recruitment posts found matching your filter. Click &ldquo;Discover Fresh Posts&rdquo; to scan LinkedIn hiring feeds.
            </div>
          ) : (
            filteredPosts.map((post) => (
              <div key={post.id} className="bg-white p-5 sm:p-6 rounded-2xl border border-slate-200/90 shadow-sm hover:shadow-md transition space-y-4">
                {/* Author & Header */}
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <div className="w-12 h-12 rounded-2xl bg-blue-50 border border-blue-200 flex items-center justify-center text-blue-600 font-bold text-base flex-shrink-0">
                      {post.author_name?.charAt(0) || 'L'}
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="font-bold text-sm sm:text-base text-slate-900 leading-snug">
                          {post.author_name}
                        </h3>
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 flex items-center gap-1">
                          <Sparkles className="w-3 h-3" />
                          <span>{post.match_score}% Match</span>
                        </span>
                      </div>
                      <p className="text-xs text-slate-500 mt-0.5 font-medium">
                        {post.author_headline}
                      </p>
                      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600 mt-1 font-semibold">
                        <span className="text-slate-900">{post.company_name}</span>
                        <span>&bull;</span>
                        <span className="text-blue-700">{post.extracted_job_title}</span>
                        <span>&bull;</span>
                        <span className="text-slate-500">{post.extracted_location}</span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 self-end sm:self-auto">
                    {post.post_url && (
                      <a
                        href={post.post_url}
                        target="_blank"
                        rel="noreferrer"
                        className="p-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-600 text-xs font-semibold flex items-center gap-1.5 transition"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                        <span>View Post</span>
                      </a>
                    )}
                  </div>
                </div>

                {/* Extracted Skills Chips */}
                {post.tags && post.tags.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {post.tags.map((tag: string, idx: number) => (
                      <span key={idx} className="bg-slate-100 text-slate-700 text-[11px] font-medium px-2.5 py-0.5 rounded-md border border-slate-200/70">
                        {tag}
                      </span>
                    ))}
                  </div>
                )}

                {/* Post Content Box */}
                <div className="p-4 bg-slate-50/80 rounded-xl border border-slate-100 text-xs text-slate-700 leading-relaxed font-sans whitespace-pre-line max-h-56 overflow-y-auto">
                  {post.post_content}
                </div>

                {/* Application Actions Bar */}
                <div className="pt-2 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="text-xs text-slate-600">
                    {post.extracted_email ? (
                      <div className="flex items-center gap-1.5 text-emerald-800 font-medium">
                        <Mail className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
                        <span>Direct Email: <strong>{post.extracted_email}</strong></span>
                      </div>
                    ) : post.extracted_application_url ? (
                      <div className="flex items-center gap-1.5 text-blue-700 font-medium">
                        <ExternalLink className="w-3.5 h-3.5 text-blue-600 flex-shrink-0" />
                        <span>Portal: <a href={post.extracted_application_url} target="_blank" rel="noreferrer" className="underline">{post.extracted_application_url}</a></span>
                      </div>
                    ) : (
                      <span className="text-slate-400">Apply via direct LinkedIn message or comment</span>
                    )}
                  </div>

                  <div className="flex gap-2 self-end sm:self-auto">
                    {post.status === 'applied_via_email' ? (
                      <span className="px-3.5 py-2 rounded-xl bg-emerald-100 text-emerald-800 text-xs font-bold flex items-center gap-1.5">
                        <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                        <span>Email Application Sent</span>
                      </span>
                    ) : post.extracted_email ? (
                      <button
                        onClick={() => openEmailModal(post)}
                        className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold flex items-center gap-2 shadow-sm transition"
                      >
                        <Mail className="w-3.5 h-3.5" />
                        <span>Send Tailored Email Application &rarr;</span>
                      </button>
                    ) : post.extracted_application_url ? (
                      <a
                        href={post.extracted_application_url}
                        target="_blank"
                        rel="noreferrer"
                        className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold flex items-center gap-1.5 transition"
                      >
                        <span>Apply on Portal &rarr;</span>
                      </a>
                    ) : null}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Tab 2: LinkedIn Connection Notes */}
      {tab === 'messages' && (
        <div className="space-y-4">
          {messages.length === 0 ? (
            <div className="bg-white p-8 rounded-2xl border border-slate-200 text-center text-xs text-slate-500">
              No connection notes drafted yet. Connection notes generated during discovery will appear here.
            </div>
          ) : (
            messages.map((msg) => (
              <div key={msg.id} className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-bold text-sm text-slate-900">
                    {msg.recruiter?.full_name} &bull; <span className="text-slate-500">{msg.recruiter?.title}</span>
                  </h3>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-blue-100 text-blue-800">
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

      {/* End-to-End Email Application Modal */}
      {selectedPost && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-3 sm:p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[92vh] flex flex-col shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95 duration-150">
            {/* Modal Header */}
            <div className="p-4 sm:p-5 border-b border-slate-100 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
                  <Mail className="w-5 h-5 text-emerald-600" />
                  <span>Send Tailored Email Application</span>
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Sending to <span className="font-semibold text-slate-800">{selectedPost.extracted_email}</span> for <span className="font-semibold text-slate-800">{selectedPost.extracted_job_title}</span>
                </p>
              </div>
              <button onClick={() => setSelectedPost(null)} className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100">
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

              {/* Resume Selector */}
              <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 flex items-center gap-1.5">
                  <FileText className="w-3.5 h-3.5 text-blue-600" />
                  <span>Attach Resume Type</span>
                </h4>
                <div className="grid grid-cols-2 gap-2 pt-1">
                  <div
                    onClick={() => setResumeChoice('tailored')}
                    className={`p-2.5 rounded-lg border cursor-pointer text-xs transition ${
                      resumeChoice === 'tailored' ? 'bg-emerald-50 border-emerald-500 font-bold text-emerald-950 ring-1 ring-emerald-400' : 'bg-white border-slate-200 text-slate-600'
                    }`}
                  >
                    <span>⚡ AI-Tailored ATS Resume</span>
                    <span className="block text-[10px] font-normal text-slate-500 mt-0.5">Keywords optimized for this JD</span>
                  </div>
                  <div
                    onClick={() => setResumeChoice('original')}
                    className={`p-2.5 rounded-lg border cursor-pointer text-xs transition ${
                      resumeChoice === 'original' ? 'bg-blue-50 border-blue-500 font-bold text-blue-950 ring-1 ring-blue-400' : 'bg-white border-slate-200 text-slate-600'
                    }`}
                  >
                    <span>📄 Original Master Resume</span>
                    <span className="block text-[10px] font-normal text-slate-500 mt-0.5">Genuine uploaded base PDF</span>
                  </div>
                </div>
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
                  Email Body (Tailored to Job Description)
                </label>
                <textarea
                  rows={8}
                  required
                  value={customBody}
                  onChange={(e) => setCustomBody(e.target.value)}
                  className="w-full px-3 py-2 bg-white border border-slate-300 rounded-xl text-xs text-slate-800 font-sans leading-relaxed focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              {/* Actions */}
              <div className="pt-3 border-t border-slate-100 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setSelectedPost(null)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold border border-slate-300 text-slate-700 hover:bg-slate-100 transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={dispatching}
                  className="px-5 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white flex items-center gap-1.5 shadow-md shadow-emerald-600/20 disabled:opacity-50 transition"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>{dispatching ? 'Dispatching Email...' : 'Send Application Email Now'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
