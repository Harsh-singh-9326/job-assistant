'use client';

import React, { useEffect, useState } from 'react';
import { FileCheck2, Download, CheckCircle2, ShieldCheck, Mail, Sparkles, FileText } from 'lucide-react';
import { api } from '@/lib/api';

export default function ATSBuilderPage() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>('');
  const [optimizing, setOptimizing] = useState(false);
  const [resumeData, setResumeData] = useState<any>(null);

  useEffect(() => {
    api.getJobs().then(res => {
      setJobs(res.items || []);
      if (res.items && res.items.length > 0) {
        setSelectedJobId(res.items[0].id);
      }
    });
  }, []);

  const handleGenerate = async () => {
    if (!selectedJobId) return;
    try {
      setOptimizing(true);
      const res = await api.optimizeResume(selectedJobId);
      setResumeData(res);
      alert('ATS Resume & Cover Letter tailored successfully! PDF and DOCX generated.');
    } catch (e: any) {
      alert(`Optimization error: ${e.message}`);
    } finally {
      setOptimizing(false);
    }
  };

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 max-w-5xl mx-auto w-full">
      {/* Header */}
      <div>
        <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
          <FileCheck2 className="w-5 sm:w-6 h-5 sm:h-6 text-blue-600" />
          <span>ATS Resume & Cover Letter Engine</span>
        </h1>
        <p className="text-xs text-slate-500 mt-1">
          Targeted resume tailoring without hallucination: highlights verified cloud, DevOps, and Linux achievements.
        </p>
      </div>

      {/* Target Job Selector & Action */}
      <div className="bg-white p-4 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <label className="text-xs font-bold uppercase tracking-wider text-slate-700 block">
          Select Shortlisted Opportunity to Optimize For
        </label>
        <div className="flex flex-col sm:flex-row gap-3">
          <select
            value={selectedJobId}
            onChange={(e) => setSelectedJobId(e.target.value)}
            className="flex-1 p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium text-slate-800"
          >
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>
                {j.title} &bull; {j.company_name} ({j.location})
              </option>
            ))}
          </select>

          <button
            onClick={handleGenerate}
            disabled={optimizing || !selectedJobId}
            className="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-blue-600 text-white font-bold text-xs hover:bg-blue-700 transition flex items-center justify-center gap-2 shadow-sm disabled:opacity-50"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>{optimizing ? 'Tailoring Document...' : 'Generate ATS Resume'}</span>
          </button>
        </div>

        {/* Anti-Hallucination Guarantee Pill */}
        <div className="p-3 bg-emerald-50 rounded-xl border border-emerald-100 flex items-center gap-2 text-xs text-emerald-900">
          <ShieldCheck className="w-4 h-4 text-emerald-600 flex-shrink-0" />
          <span>
            <strong>Anti-Hallucination Guarantee Active:</strong> Preserves exact companies, verified dates, and actual certifications. Never fabricates experience.
          </span>
        </div>
      </div>

      {/* Generated Resume Display */}
      {resumeData && (
        <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-slate-100 gap-3">
            <div>
              <h2 className="text-base font-bold text-slate-900">{resumeData.title}</h2>
              <span className="text-xs text-slate-500">100% ATS Single-Column Layout &bull; Version {resumeData.version}</span>
            </div>

            <div className="flex gap-2">
              <a
                href={`/api/v1/resumes/${resumeData.id}/download/docx`}
                download
                className="px-3.5 py-2 rounded-xl text-xs font-semibold border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 flex items-center gap-1.5 shadow-sm"
              >
                <Download className="w-3.5 h-3.5 text-blue-600" />
                <span>Export DOCX</span>
              </a>
              <a
                href={`/api/v1/resumes/${resumeData.id}/download/pdf`}
                download
                className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-blue-600 text-white hover:bg-blue-700 flex items-center gap-1.5 shadow-sm"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Export PDF</span>
              </a>
            </div>
          </div>

          {/* Professional Summary */}
          <div>
            <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">Targeted Professional Summary</h4>
            <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-100 text-xs text-slate-800 leading-relaxed font-sans">
              {resumeData.targeted_summary}
            </div>
          </div>

          {/* Highlighted Technical Skills */}
          <div>
            <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">Categorized Technical Competencies</h4>
            <div className="space-y-1.5">
              {resumeData.highlighted_skills?.map((cat: any, idx: number) => (
                <div key={idx} className="p-2.5 bg-slate-50 rounded-xl border border-slate-100 text-xs">
                  <strong className="text-slate-900">{cat.category}: </strong>
                  <span className="text-slate-700">{Array.isArray(cat.skills) ? cat.skills.join(', ') : cat.skills}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Tailored Cover Letter */}
          <div>
            <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-2 flex items-center gap-1.5">
              <Mail className="w-3.5 h-3.5 text-blue-600" />
              <span>Personalized Cover Letter</span>
            </h4>
            <div className="whitespace-pre-line p-5 bg-slate-50 rounded-xl border border-slate-200 text-xs font-serif text-slate-800 leading-relaxed">
              {resumeData.cover_letter_text}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
