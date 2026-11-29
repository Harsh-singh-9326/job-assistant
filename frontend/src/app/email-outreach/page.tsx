'use client';

import React, { useEffect, useState } from 'react';
import { Mail, CheckCircle2, Copy, Send, ExternalLink, Clock } from 'lucide-react';
import { api } from '@/lib/api';

export default function EmailOutreachPage() {
  const [messages, setMessages] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const loadMessages = async () => {
    try {
      setLoading(true);
      const res = await api.getOutreachMessages('email');
      setMessages(res.items || []);
    } catch (e: any) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMessages();
  }, []);

  const handleSend = async (id: string) => {
    try {
      await api.handleOutreachAction(id, 'send');
      alert('Email marked as dispatched!');
      loadMessages();
    } catch (e: any) {
      alert(e.message);
    }
  };

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-6xl mx-auto w-full">
      <div>
        <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
          <Mail className="w-5 sm:w-6 h-5 sm:h-6 text-purple-600" />
          <span>Email Outreach Management</span>
        </h1>
        <p className="text-xs text-slate-500 mt-1">
          Personalized, non-templated cold emails and application follow-ups addressed to verified recruiters and hiring managers.
        </p>
      </div>

      <div className="space-y-4">
        {messages.length === 0 ? (
          <div className="bg-white p-8 rounded-2xl border border-slate-200 text-center text-xs text-slate-500">
            No email outreach messages drafted yet. Find recruiters on job cards or in Recruiter Finder to draft messages.
          </div>
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h3 className="font-bold text-sm text-slate-900">{msg.subject}</h3>
                  <p className="text-xs text-slate-500">
                    To: <strong className="text-slate-800">{msg.recruiter?.full_name}</strong> ({msg.recruiter?.email || 'Public contact'}) &bull; {msg.recruiter?.company_name}
                  </p>
                </div>
                <div className="flex items-center gap-2 flex-wrap">
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    msg.status === 'sent' ? 'bg-emerald-100 text-emerald-800' : 'bg-purple-100 text-purple-800'
                  }`}>
                    {msg.status.toUpperCase()}
                  </span>
                  
                  {/* Direct 1-Click Gmail Web Compose */}
                  {msg.recruiter?.email && (
                    <a
                      href={`https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(msg.recruiter.email)}&su=${encodeURIComponent(msg.subject)}&body=${encodeURIComponent(msg.body)}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="px-2.5 py-1 bg-red-600 text-white rounded-lg text-xs font-bold hover:bg-red-700 shadow-sm flex items-center gap-1"
                    >
                      <ExternalLink className="w-3 h-3" />
                      <span>Open in Gmail (1-Click)</span>
                    </a>
                  )}

                  {msg.recruiter?.email && (
                    <a
                      href={`mailto:${encodeURIComponent(msg.recruiter.email)}?subject=${encodeURIComponent(msg.subject)}&body=${encodeURIComponent(msg.body)}`}
                      className="px-2.5 py-1 bg-slate-100 text-slate-700 hover:bg-slate-200 rounded-lg text-xs font-medium flex items-center gap-1 border border-slate-200"
                    >
                      <Mail className="w-3 h-3" />
                      <span>Mail Client</span>
                    </a>
                  )}

                  {msg.status === 'drafted' && (
                    <button
                      onClick={() => handleSend(msg.id)}
                      className="px-3 py-1 bg-purple-600 text-white rounded-lg text-xs font-bold hover:bg-purple-700 shadow-sm"
                    >
                      Approve & Mark Sent
                    </button>
                  )}
                </div>
              </div>

              <div className="p-3 bg-slate-50 rounded-xl border border-slate-100 text-xs text-slate-700 font-sans leading-relaxed whitespace-pre-line">
                {msg.body}
              </div>

              <div className="flex items-center justify-between text-[11px] text-slate-400">
                <span>Created: {new Date(msg.created_at).toLocaleDateString()}</span>
                <button
                  onClick={() => { navigator.clipboard.writeText(msg.body); alert('Message copied to clipboard!'); }}
                  className="text-blue-600 hover:underline flex items-center gap-1 font-medium"
                >
                  <Copy className="w-3 h-3" />
                  <span>Copy Content</span>
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
