'use client';

import React, { useEffect, useState } from 'react';
import { Download, ShieldCheck, Mail, Sparkles } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import {
  PageContainer,
  PageHeader,
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Button,
  Select,
  Label,
  Badge,
} from '@/components/ui';

export default function ATSBuilderPage() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>('');
  const [optimizing, setOptimizing] = useState(false);
  const [resumeData, setResumeData] = useState<any>(null);

  useEffect(() => {
    api
      .getJobs()
      .then((res) => {
        setJobs(res.items || []);
        if (res.items && res.items.length > 0) {
          setSelectedJobId(res.items[0].id);
        }
      })
      .catch(() => null);
  }, []);

  const handleGenerate = async () => {
    if (!selectedJobId) return;
    try {
      setOptimizing(true);
      const res = await api.optimizeResume(selectedJobId);
      setResumeData(res);
      toast.success('ATS resume & cover letter generated', {
        description: 'PDF and DOCX exports are ready for download.',
      });
    } catch (e: any) {
      toast.error('Optimization failed', { description: e.message });
    } finally {
      setOptimizing(false);
    }
  };

  return (
    <PageContainer className="max-w-5xl">
      <PageHeader
        eyebrow="Document Engine"
        title="ATS Resume & Cover Letter Builder"
        description="Targeted single-column resume tailoring with strict anti-hallucination guarantees."
      />

      <Card className="p-5 space-y-4">
        <div>
          <Label htmlFor="ats-job-select">Target Opportunity</Label>
          <div className="flex flex-col gap-2.5 sm:flex-row">
            <Select
              id="ats-job-select"
              value={selectedJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
              className="flex-1"
            >
              {jobs.length === 0 && <option value="">No discovered jobs yet</option>}
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.title} · {j.company_name} ({j.location})
                </option>
              ))}
            </Select>

            <Button
              variant="primary"
              size="md"
              onClick={handleGenerate}
              disabled={optimizing || !selectedJobId}
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>{optimizing ? 'Tailoring…' : 'Generate ATS Resume'}</span>
            </Button>
          </div>
        </div>

        <div className="flex items-start gap-2.5 rounded-md border border-emerald-200 bg-emerald-50/70 px-3.5 py-2.5 text-xs text-emerald-900">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
          <span>
            <strong>Zero-Fabrication Guardrail:</strong> Preserves exact employers,
            verified dates, and real certifications. Never invents experience.
          </span>
        </div>
      </Card>

      {resumeData && (
        <Card>
          <CardHeader className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="flex items-center gap-2">
                <CardTitle className="text-base">{resumeData.title}</CardTitle>
                <Badge variant="success">ATS Validated</Badge>
              </div>
              <p className="mt-0.5 font-mono text-[11px] text-ink-muted">
                Single-Column Standard · Version {resumeData.version}
              </p>
            </div>

            <div className="flex items-center gap-2">
              <a
                href={`/api/v1/resumes/${resumeData.id}/download/docx`}
                download
                className="inline-flex h-8 items-center gap-1.5 rounded-md border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle transition-colors"
              >
                <Download className="h-3.5 w-3.5 text-brand-600" />
                <span>DOCX</span>
              </a>
              <a
                href={`/api/v1/resumes/${resumeData.id}/download/pdf`}
                download
                className="inline-flex h-8 items-center gap-1.5 rounded-md bg-brand-600 px-3 text-xs font-medium text-white hover:bg-brand-700 transition-colors"
              >
                <Download className="h-3.5 w-3.5" />
                <span>PDF</span>
              </a>
            </div>
          </CardHeader>

          <CardContent className="space-y-5 text-xs">
            <div>
              <h4 className="mb-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                Targeted Summary
              </h4>
              <div className="rounded-md border border-line bg-surface-subtle/50 p-3.5 leading-relaxed text-ink">
                {resumeData.targeted_summary}
              </div>
            </div>

            {resumeData.highlighted_skills?.length > 0 && (
              <div>
                <h4 className="mb-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                  Technical Competencies
                </h4>
                <div className="space-y-1.5">
                  {resumeData.highlighted_skills.map((cat: any, idx: number) => (
                    <div
                      key={idx}
                      className="rounded-md border border-line bg-surface-subtle/40 px-3 py-2"
                    >
                      <strong className="text-ink">{cat.category}: </strong>
                      <span className="text-ink-secondary">
                        {Array.isArray(cat.skills)
                          ? cat.skills.join(', ')
                          : cat.skills}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {resumeData.cover_letter_text && (
              <div>
                <h4 className="mb-1.5 flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                  <Mail className="h-3.5 w-3.5" />
                  <span>Tailored Cover Letter</span>
                </h4>
                <div className="whitespace-pre-line rounded-md border border-line bg-surface-subtle/50 p-4 text-sm leading-relaxed text-ink">
                  {resumeData.cover_letter_text}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </PageContainer>
  );
}
