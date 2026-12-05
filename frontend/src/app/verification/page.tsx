'use client';

import React, { useEffect, useState } from 'react';
import {
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Clock,
  Search,
  ExternalLink,
  Building2,
  MapPin,
  Link2,
  Mail,
  UserCheck,
  Eye,
  Info,
  RefreshCw,
  Briefcase,
  SlidersHorizontal,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import {
  PageContainer,
  PageHeader,
  Card,
  Badge,
  Button,
  Input,
  Select,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogBody,
  EmptyState,
  Skeleton,
  AnimatedNumber,
} from '@/components/ui';

export default function VerificationPage() {
  const [opportunities, setOpportunities] = useState<any[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [userProfile, setUserProfile] = useState<any>(null);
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

  // Evidence Dialog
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
        api.getDiscoveredOpportunities(params).catch(() => ({ opportunities: [] })),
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
    api.getProfile().then(setUserProfile).catch(() => null);
  }, []);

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
      toast.success('Re-verification & sync completed');
      await loadData();
    } catch (err: any) {
      toast.error('Sync failed', { description: err.message });
    } finally {
      setSyncing(false);
    }
  };

  const handleVerifySingle = async (id: string) => {
    try {
      setVerifyingId(id);
      await api.verifyOpportunity(id);
      toast.success('Opportunity re-verified');
      await loadData();
    } catch (err: any) {
      toast.error('Verification failed', { description: err.message });
    } finally {
      setVerifyingId(null);
    }
  };

  const handleFindReplacement = async (id: string) => {
    try {
      setFindingReplacementId(id);
      const res = await api.findReplacementLink(id);
      if (res.found) {
        toast.success('Replacement link verified', {
          description: res.replacement_url,
        });
      } else {
        toast.info(res.message || 'No replacement listing found.');
      }
      await loadData();
    } catch (err: any) {
      toast.error('Replacement lookup failed', { description: err.message });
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

  const renderStatusBadge = (status: string) => {
    switch (status) {
      case 'VERIFIED_ACTIVE':
        return (
          <Badge variant="success">
            <CheckCircle2 className="h-3 w-3" />
            Verified Active
          </Badge>
        );
      case 'VERIFIED_POST_ONLY':
        return (
          <Badge variant="brand">
            <Info className="h-3 w-3" />
            Recruiter Post
          </Badge>
        );
      case 'VERIFIED_CLOSED':
        return (
          <Badge variant="warning">
            <AlertTriangle className="h-3 w-3" />
            Closed
          </Badge>
        );
      case 'VERIFIED_EXPIRED':
        return (
          <Badge variant="neutral">
            <Clock className="h-3 w-3" />
            Expired
          </Badge>
        );
      case 'LINK_BROKEN':
        return (
          <Badge variant="danger">
            <XCircle className="h-3 w-3" />
            Broken Link
          </Badge>
        );
      case 'FALSE_OR_SUSPICIOUS':
        return (
          <Badge variant="danger">
            <AlertTriangle className="h-3 w-3" />
            Suspicious
          </Badge>
        );
      default:
        return (
          <Badge variant="neutral">
            <Clock className="h-3 w-3" />
            Unverified
          </Badge>
        );
    }
  };

  return (
    <PageContainer>
      <PageHeader
        eyebrow="5-Check Verification Engine"
        title="Job Verification & Filter"
        description="Official ATS validation, destination URL testing, DNS MX checks, and candidate eligibility scoring."
        actions={
          <Button
            variant="primary"
            size="sm"
            onClick={handleSyncAll}
            disabled={syncing}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
            <span>{syncing ? 'Verifying…' : 'Re-Verify & Sync All'}</span>
          </Button>
        }
      />

      {/* Summary Metrics */}
      {summary && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {[
            { label: 'Total Tracked', val: summary.total_opportunities ?? 0, tone: 'text-ink' },
            { label: 'Verified Active', val: summary.verified_active ?? 0, tone: 'text-emerald-700' },
            { label: 'Closed / Expired', val: summary.verified_closed ?? 0, tone: 'text-amber-700' },
            { label: 'Broken Links', val: summary.broken_links ?? 0, tone: 'text-rose-700' },
            { label: 'Eligible Fit', val: summary.eligible_for_application ?? 0, tone: 'text-brand-600' },
            { label: 'Avg Match Fit', val: summary.average_match_score ?? 0, suffix: '%', tone: 'text-ink' },
          ].map((m, idx) => (
            <Card key={idx} className="p-3.5">
              <div className="text-[11px] font-medium text-ink-muted">{m.label}</div>
              <div className={`mt-1.5 text-xl font-semibold ${m.tone}`}>
                <AnimatedNumber value={m.val} suffix={m.suffix || ''} />
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Filter Bar */}
      <Card className="p-3.5">
        <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center">
          <form onSubmit={handleSearchSubmit} className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
            <Input
              type="text"
              placeholder="Search title, company, recruiter, or domain…"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-9"
            />
          </form>

          <div className="flex flex-wrap items-center gap-2">
            <Select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Verification status"
              className="text-xs"
            >
              <option value="ALL">All Statuses</option>
              <option value="VERIFIED_ACTIVE">Verified Active</option>
              <option value="VERIFIED_POST_ONLY">Recruiter Post Only</option>
              <option value="VERIFIED_CLOSED">Verified Closed</option>
              <option value="VERIFIED_EXPIRED">Expired / Removed</option>
              <option value="LINK_BROKEN">Broken Links</option>
              <option value="UNVERIFIED">Unverified</option>
              <option value="FALSE_OR_SUSPICIOUS">Suspicious</option>
            </Select>

            <Select
              value={locationFilter}
              onChange={(e) => setLocationFilter(e.target.value)}
              aria-label="Indian city filter"
              className="text-xs"
            >
              <option value="all">All India</option>
              <option value="bengaluru">Bengaluru</option>
              <option value="mumbai">Mumbai</option>
              <option value="pune">Pune</option>
              <option value="hyderabad">Hyderabad</option>
              <option value="delhi">Delhi NCR</option>
              <option value="chennai">Chennai</option>
              <option value="remote">Remote (India)</option>
            </Select>

            <Select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              aria-label="Role category"
              className="text-xs"
            >
              <option value="all">All Fields &amp; Roles</option>
              <option value="fullstack">Full-Stack / Software</option>
              <option value="frontend">Frontend Engineering</option>
              <option value="backend">Backend Engineering</option>
              <option value="data">Data Science &amp; AI/ML</option>
              <option value="devops">Cloud &amp; DevOps</option>
              <option value="product">Product Management</option>
              <option value="design">UI/UX Design</option>
              <option value="security">Cybersecurity</option>
            </Select>

            <Button
              variant={eligibleOnly ? 'primary' : 'outline'}
              size="sm"
              onClick={() => setEligibleOnly(!eligibleOnly)}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              <span>Eligible Only (≥70%)</span>
            </Button>
          </div>
        </div>
      </Card>

      {/* Opportunities List */}
      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-32 w-full" />
          ))}
        </div>
      ) : opportunities.length === 0 ? (
        <EmptyState
          icon={<ShieldCheck className="h-5 w-5" />}
          title="No opportunities match your filters"
          description="Adjust your status, location, or eligibility filters, or run Re-Verify & Sync All."
        />
      ) : (
        <div className="space-y-3">
          {opportunities.map((opp) => (
            <Card
              key={opp.id}
              className="p-4 transition-colors hover:border-line-strong"
            >
              <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {renderStatusBadge(opp.verification_status)}
                    <Badge
                      variant={opp.is_eligible ? 'brand' : 'neutral'}
                      className="font-mono tabular-nums"
                    >
                      {opp.match_score}% fit
                      {!opp.is_eligible && opp.ineligibility_reason
                        ? ` · ${opp.ineligibility_reason.split(';')[0]}`
                        : ''}
                    </Badge>
                    {opp.ats_provider &&
                      opp.ats_provider !== 'generic' &&
                      opp.ats_provider !== 'none' && (
                        <Badge variant="outline" className="uppercase font-mono text-[10px]">
                          ATS: {opp.ats_provider}
                        </Badge>
                      )}
                  </div>

                  <h3 className="text-base font-semibold tracking-tight text-ink">
                    {opp.job_title}
                  </h3>

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-secondary">
                    <span className="inline-flex items-center gap-1 font-medium text-ink">
                      <Building2 className="h-3.5 w-3.5 text-ink-muted" />
                      {opp.company_name}
                      {opp.company_domain && (
                        <span className="font-mono text-ink-muted">
                          ({opp.company_domain})
                        </span>
                      )}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5 text-ink-muted" />
                      {opp.location}
                    </span>
                    <span className="inline-flex items-center gap-1 font-mono tabular-nums">
                      <Briefcase className="h-3.5 w-3.5 text-ink-muted" />
                      {opp.experience_min}–{opp.experience_max} yrs
                    </span>
                    {opp.recruiter_name && (
                      <span className="inline-flex items-center gap-1">
                        <UserCheck className="h-3.5 w-3.5 text-emerald-700" />
                        {opp.recruiter_name}
                        {opp.recruiter_title ? ` (${opp.recruiter_title})` : ''}
                      </span>
                    )}
                  </div>

                  {opp.application_email && (
                    <div className="flex items-center gap-1.5 text-xs text-ink-secondary">
                      <Mail className="h-3.5 w-3.5 text-ink-muted" />
                      <code className="rounded bg-surface-subtle px-1.5 py-0.5 font-mono text-[11px] text-ink">
                        {opp.application_email}
                      </code>
                    </div>
                  )}

                  {opp.job_description_snippet && (
                    <p className="line-clamp-2 text-xs leading-relaxed text-ink-muted">
                      {opp.job_description_snippet}
                    </p>
                  )}
                </div>

                {/* Actions */}
                <div className="flex flex-wrap items-center gap-2 shrink-0 lg:w-44 lg:flex-col lg:items-stretch">
                  {opp.application_url && (
                    <a
                      href={opp.application_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex h-8 items-center justify-center gap-1.5 rounded-md border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle transition-colors"
                    >
                      <ExternalLink className="h-3.5 w-3.5" />
                      <span>Open Link</span>
                    </a>
                  )}

                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleOpenEvidence(opp)}
                  >
                    <Eye className="h-3.5 w-3.5" />
                    <span>Audit Evidence</span>
                  </Button>

                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => handleVerifySingle(opp.id)}
                    disabled={verifyingId === opp.id}
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${
                        verifyingId === opp.id ? 'animate-spin' : ''
                      }`}
                    />
                    <span>{verifyingId === opp.id ? 'Checking…' : 'Recheck'}</span>
                  </Button>

                  {opp.verification_status === 'LINK_BROKEN' && (
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => handleFindReplacement(opp.id)}
                      disabled={findingReplacementId === opp.id}
                    >
                      <Link2 className="h-3.5 w-3.5" />
                      <span>
                        {findingReplacementId === opp.id
                          ? 'Searching…'
                          : 'Find New Link'}
                      </span>
                    </Button>
                  )}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Accessible Evidence Dialog */}
      <Dialog
        open={Boolean(selectedOppForEvidence)}
        onOpenChange={(open) => {
          if (!open) {
            setSelectedOppForEvidence(null);
            setEvidenceDetails(null);
          }
        }}
      >
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Verification Evidence &amp; Audit Trail</DialogTitle>
            {selectedOppForEvidence && (
              <DialogDescription>
                {selectedOppForEvidence.job_title} @{' '}
                {selectedOppForEvidence.company_name}
              </DialogDescription>
            )}
          </DialogHeader>

          <DialogBody className="space-y-4 text-xs">
            {loadingEvidence ? (
              <div className="space-y-2 py-6">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : evidenceDetails ? (
              <>
                <div className="rounded-md border border-line bg-surface-subtle/50 p-4 space-y-3">
                  <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                    5-Check Verification Sequence
                  </div>
                  {evidenceDetails.verification_records?.[0]?.evidence ? (
                    <ol className="space-y-2.5">
                      {[
                        {
                          label: 'Source Accessibility',
                          val: evidenceDetails.verification_records[0].evidence.check_1_source?.reason,
                        },
                        {
                          label: 'Company Identity & Domain',
                          val: evidenceDetails.verification_records[0].evidence.check_2_company?.reason,
                        },
                        {
                          label: 'Official Careers / ATS Match',
                          val: evidenceDetails.verification_records[0].evidence.check_3_official_listing?.reason,
                        },
                        {
                          label: 'Application Destination URL',
                          val: evidenceDetails.verification_records[0].evidence.check_4_app_link?.reason,
                        },
                        {
                          label: 'Application Open & Email MX',
                          val: evidenceDetails.verification_records[0].evidence.check_5_accepting?.reason,
                        },
                      ].map((step, idx) => (
                        <li key={idx} className="flex items-start gap-2.5">
                          <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded border border-line bg-surface font-mono text-[10px] font-semibold text-ink">
                            {idx + 1}
                          </span>
                          <div>
                            <span className="font-semibold text-ink">{step.label}: </span>
                            <span className="text-ink-secondary">
                              {step.val || 'Verified'}
                            </span>
                          </div>
                        </li>
                      ))}
                    </ol>
                  ) : (
                    <p className="text-ink-muted">No raw verification evidence saved yet.</p>
                  )}
                </div>

                {selectedOppForEvidence && (
                  <div className="rounded-md border border-line p-4 space-y-2">
                    <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                      Candidate Eligibility
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-ink-secondary">Match Fit Score</span>
                      <span className="font-mono font-semibold text-emerald-700 tabular-nums">
                        {selectedOppForEvidence.match_score}%
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-ink-secondary">Status</span>
                      <Badge
                        variant={selectedOppForEvidence.is_eligible ? 'success' : 'neutral'}
                      >
                        {selectedOppForEvidence.is_eligible
                          ? 'Eligible for Auto-Apply'
                          : 'Ineligible / Held'}
                      </Badge>
                    </div>
                    {selectedOppForEvidence.ineligibility_reason && (
                      <p className="mt-2 rounded border border-amber-200 bg-amber-50 p-2.5 text-amber-900">
                        {selectedOppForEvidence.ineligibility_reason}
                      </p>
                    )}
                  </div>
                )}

                {evidenceDetails.history && evidenceDetails.history.length > 0 && (
                  <div className="rounded-md border border-line p-4 space-y-2">
                    <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                      State History
                    </div>
                    <div className="space-y-2">
                      {evidenceDetails.history.map((h: any) => (
                        <div
                          key={h.id}
                          className="border-l-2 border-line-strong pl-3 py-0.5"
                        >
                          <div className="font-mono font-medium text-ink">
                            {h.previous_status} → {h.new_status}
                          </div>
                          <div className="text-ink-muted">
                            {h.reason} · {new Date(h.created_at).toLocaleTimeString()}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            ) : null}
          </DialogBody>
        </DialogContent>
      </Dialog>
    </PageContainer>
  );
}
