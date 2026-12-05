'use client';

import React, { useEffect, useState } from 'react';
import {
  Users,
  Mail,
  Linkedin,
  ExternalLink,
  Search,
  Rocket,
  CheckCircle2,
  FileText,
  Send,
  Eye,
  Building2,
  TrendingUp,
  ShieldCheck,
  RotateCw,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import { RecruiterOutreachModal } from '@/components/Modals';
import {
  PageContainer,
  PageHeader,
  Card,
  Badge,
  Button,
  Input,
  Textarea,
  Label,
  Tabs,
  TabsList,
  TabsTrigger,
  TabsContent,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogBody,
  DialogFooter,
  EmptyState,
  Skeleton,
} from '@/components/ui';

export default function RecruitersPage() {
  const [tab, setTab] = useState<'founders' | 'recruiters'>('founders');

  // Founders (Backdoor Mode) state
  const [founders, setFounders] = useState<any[]>([]);
  const [userProfile, setUserProfile] = useState<any>(null);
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
    api.getProfile().then(setUserProfile).catch(() => null);
    loadFounders();
    loadRecruiters();
  }, []);

  const handleHarvestFounders = async () => {
    try {
      setHarvesting(true);
      const res = await api.harvestStartupFounders();
      toast.success('Founder discovery complete', {
        description: res.message || 'Harvested fresh startup founder signals.',
      });
      loadFounders();
    } catch (e: any) {
      toast.error('Harvest failed', { description: e.message });
    } finally {
      setHarvesting(false);
    }
  };

  const openFounderModal = (f: any) => {
    const candName = userProfile?.full_name || 'Candidate';
    setSelectedFounder(f);
    setCustomSubject(
      f.subject || `Regarding ${f.company_name} — ${candName}`
    );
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
        body: customBody,
      });
      const msg =
        res.message ||
        `Email with 1-page ATS resume dispatched to ${selectedFounder.founder_name}.`;
      setDispatchSuccess(msg);
      toast.success('Founder email dispatched', { description: msg });
      setTimeout(() => {
        setSelectedFounder(null);
        loadFounders();
      }, 1200);
    } catch (e: any) {
      toast.error('SMTP dispatch failed', { description: e.message });
    } finally {
      setDispatching(false);
    }
  };

  const handlePreviewResume = async (f: any) => {
    try {
      await api.downloadFounderResume(
        f.id,
        `Candidate_${f.company_name.replace(/[^a-zA-Z0-9]+/g, '_')}_Resume.pdf`
      );
    } catch (e: any) {
      toast.error('Failed to preview resume', { description: e.message });
    }
  };

  const handleRecruiterSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadRecruiters();
  };

  return (
    <PageContainer>
      <PageHeader
        eyebrow="Direct Outreach · Backdoor Mode"
        title="Founders & Recruiters"
        description="Discover funded Seed and Series A/B founders with verified direct emails and dispatch tailored 1-page ATS pitches via SMTP."
        actions={
          <Button
            variant="primary"
            size="sm"
            onClick={handleHarvestFounders}
            disabled={harvesting}
          >
            <RotateCw className={`h-3.5 w-3.5 ${harvesting ? 'animate-spin' : ''}`} />
            <span>{harvesting ? 'Harvesting…' : 'Harvest Startup Founders'}</span>
          </Button>
        }
      />

      <Tabs
        value={tab}
        onValueChange={(v) => setTab(v as 'founders' | 'recruiters')}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <TabsList>
            <TabsTrigger value="founders">
              <Rocket className="h-3.5 w-3.5" />
              <span>Startup Founders</span>
              <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                ({founders.length})
              </span>
            </TabsTrigger>
            <TabsTrigger value="recruiters">
              <Users className="h-3.5 w-3.5" />
              <span>Recruiters</span>
              <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                ({recruiters.length})
              </span>
            </TabsTrigger>
          </TabsList>

          <div className="hidden items-center gap-2 text-xs text-ink-muted sm:flex">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
            <span>Direct inbox targeting · Clean PDF filenames (no hash suffix)</span>
          </div>
        </div>

        {/* TAB 1: STARTUP FOUNDERS */}
        <TabsContent value="founders" className="space-y-4">
          {foundersLoading ? (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-56 w-full" />
              ))}
            </div>
          ) : founders.length === 0 ? (
            <EmptyState
              icon={<Rocket className="h-5 w-5" />}
              title="No startup founders discovered yet"
              description="Harvest funded startup signals to generate direct founder pitches."
              action={
                <Button variant="primary" size="sm" onClick={handleHarvestFounders}>
                  Harvest Startup Founders
                </Button>
              }
            />
          ) : (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              {founders.map((f) => {
                const isSent = f.status === 'sent';
                return (
                  <Card
                    key={f.id}
                    className="flex flex-col justify-between p-5 transition-all hover:border-line-strong hover:shadow-card-hover"
                  >
                    <div className="space-y-3.5">
                      {/* Header */}
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="flex items-center gap-1.5 text-sm font-semibold text-ink">
                              <Building2 className="h-4 w-4 text-ink-muted shrink-0" />
                              <span>{f.company_name}</span>
                            </h3>
                            <Badge variant="brand">{f.stage}</Badge>
                          </div>
                          <p className="mt-0.5 text-xs text-ink-muted">{f.domain}</p>
                        </div>

                        <div className="shrink-0 text-right">
                          <div className="text-xs font-semibold text-ink">
                            {f.founder_name}
                          </div>
                          <div className="text-[11px] text-ink-muted">
                            {f.founder_title}
                          </div>
                        </div>
                      </div>

                      {/* Fit Rationale */}
                      <div className="rounded-md border border-line bg-surface-subtle/60 p-3 space-y-1">
                        <div className="text-xs font-semibold text-emerald-800">
                          {f.fit_headline}
                        </div>
                        <p className="text-xs leading-relaxed text-ink-secondary">
                          {f.fit_rationale}
                        </p>
                      </div>

                      {/* Growth Signal */}
                      {f.recent_signal && (
                        <div className="flex items-start gap-2 text-xs text-ink-secondary">
                          <TrendingUp className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                          <span>
                            <strong className="text-ink">Signal:</strong>{' '}
                            {f.recent_signal}
                          </span>
                        </div>
                      )}

                      {/* Contact Strip */}
                      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3 text-xs">
                        <div className="flex items-center gap-1.5">
                          <Mail className="h-3.5 w-3.5 text-ink-muted" />
                          <code className="rounded bg-surface-subtle px-1.5 py-0.5 font-mono text-[11px] text-ink">
                            {f.founder_email}
                          </code>
                        </div>
                        {f.linkedin_url && (
                          <a
                            href={f.linkedin_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 font-medium text-brand-600 hover:underline"
                          >
                            <Linkedin className="h-3.5 w-3.5" />
                            <span>LinkedIn</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    </div>

                    {/* Actions */}
                    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-3.5">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handlePreviewResume(f)}
                      >
                        <FileText className="h-3.5 w-3.5" />
                        <span>Preview 1-Page CV</span>
                      </Button>

                      <Button
                        variant={isSent ? 'secondary' : 'success'}
                        size="sm"
                        className="flex-1"
                        onClick={() => openFounderModal(f)}
                      >
                        {isSent ? (
                          <>
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" />
                            <span>Sent · Resend Pitch</span>
                          </>
                        ) : (
                          <>
                            <Send className="h-3.5 w-3.5" />
                            <span>Review &amp; Send via SMTP</span>
                          </>
                        )}
                      </Button>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </TabsContent>

        {/* TAB 2: RECRUITERS */}
        <TabsContent value="recruiters" className="space-y-4">
          <Card className="p-3.5">
            <form onSubmit={handleRecruiterSearch} className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
              <Input
                type="text"
                placeholder="Search by recruiter name, company, or title…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-9"
              />
            </form>
          </Card>

          {recruitersLoading ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {Array.from({ length: 6 }).map((_, i) => (
                <Skeleton key={i} className="h-40 w-full" />
              ))}
            </div>
          ) : recruiters.length === 0 ? (
            <EmptyState
              icon={<Users className="h-5 w-5" />}
              title="No recruiters found"
              description="Recruiters discovered from job postings and LinkedIn feeds will appear here."
            />
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {recruiters.map((r) => (
                <Card key={r.id} className="flex flex-col justify-between p-4 space-y-4">
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h3 className="truncate text-sm font-semibold text-ink">
                          {r.full_name}
                        </h3>
                        <p className="truncate text-xs font-medium text-brand-600">
                          {r.title || 'Technical Recruiter'}
                        </p>
                        <p className="truncate text-xs text-ink-muted">
                          {r.company_name}
                        </p>
                      </div>
                      {r.source && (
                        <Badge variant="neutral" className="font-mono text-[10px]">
                          {r.source.replace(/_/g, ' ')}
                        </Badge>
                      )}
                    </div>

                    <div className="mt-3 space-y-1.5 text-xs text-ink-secondary">
                      {r.email && (
                        <div className="flex items-center gap-1.5 truncate">
                          <Mail className="h-3.5 w-3.5 shrink-0 text-ink-muted" />
                          <span className="truncate font-mono text-[11px]">{r.email}</span>
                        </div>
                      )}
                      {r.linkedin_url && (
                        <div className="flex items-center gap-1.5 truncate">
                          <Linkedin className="h-3.5 w-3.5 shrink-0 text-brand-600" />
                          <a
                            href={r.linkedin_url}
                            target="_blank"
                            rel="noreferrer"
                            className="truncate text-brand-600 hover:underline"
                          >
                            LinkedIn Profile
                          </a>
                        </div>
                      )}
                    </div>
                  </div>

                  <Button
                    variant="primary"
                    size="sm"
                    className="w-full"
                    onClick={() => setSelectedRecruiter(r)}
                  >
                    <Mail className="h-3.5 w-3.5" />
                    <span>Draft Outreach</span>
                  </Button>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>

      {/* Accessible Founder SMTP Dispatch Dialog */}
      <Dialog
        open={Boolean(selectedFounder)}
        onOpenChange={(open) => !open && setSelectedFounder(null)}
      >
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Dispatch Cold Pitch to Founder</DialogTitle>
            {selectedFounder && (
              <DialogDescription>
                {selectedFounder.founder_name} ({selectedFounder.founder_title}) ·{' '}
                {selectedFounder.founder_email}
              </DialogDescription>
            )}
          </DialogHeader>

          {selectedFounder && (
            <form onSubmit={handleDispatchFounderEmail}>
              <DialogBody className="space-y-4">
                {dispatchSuccess && (
                  <div className="flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-xs text-emerald-900">
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" />
                    <span>{dispatchSuccess}</span>
                  </div>
                )}

                <div className="flex items-center justify-between gap-3 rounded-md border border-line bg-surface-subtle/60 p-3 text-xs">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <FileText className="h-4 w-4 shrink-0 text-brand-600" />
                    <div className="min-w-0">
                      <div className="font-medium text-ink">
                        Attached 1-Page ATS Resume
                      </div>
                      <code className="block truncate font-mono text-[11px] text-ink-muted">
                        Candidate_
                        {selectedFounder.company_name.replace(/[^a-zA-Z0-9]+/g, '_')}_Resume.pdf
                      </code>
                    </div>
                  </div>
                  <Button
                    variant="outline"
                    size="xs"
                    onClick={() => handlePreviewResume(selectedFounder)}
                  >
                    <Eye className="h-3.5 w-3.5" />
                    <span>Preview</span>
                  </Button>
                </div>

                <div>
                  <Label htmlFor="founder-subject">Email Subject</Label>
                  <Input
                    id="founder-subject"
                    type="text"
                    required
                    value={customSubject}
                    onChange={(e) => setCustomSubject(e.target.value)}
                    className="font-mono text-xs"
                  />
                </div>

                <div>
                  <Label htmlFor="founder-body">Pitch Message</Label>
                  <Textarea
                    id="founder-body"
                    rows={9}
                    required
                    value={customBody}
                    onChange={(e) => setCustomBody(e.target.value)}
                  />
                </div>
              </DialogBody>

              <DialogFooter>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setSelectedFounder(null)}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant="success"
                  size="sm"
                  disabled={dispatching}
                >
                  <Send className="h-3.5 w-3.5" />
                  <span>{dispatching ? 'Dispatching…' : 'Send via SMTP'}</span>
                </Button>
              </DialogFooter>
            </form>
          )}
        </DialogContent>
      </Dialog>

      {selectedRecruiter && (
        <RecruiterOutreachModal
          recruiter={selectedRecruiter}
          onClose={() => setSelectedRecruiter(null)}
          onRefresh={loadRecruiters}
        />
      )}
    </PageContainer>
  );
}
