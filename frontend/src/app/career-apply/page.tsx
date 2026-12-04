'use client';

import React, { useEffect, useState, Suspense } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import {
  Link2,
  Play,
  Send,
  ShieldCheck,
  AlertTriangle,
  KeyRound,
  FileText,
  Sparkles,
  CheckCircle2,
  ExternalLink,
  Eye,
  EyeOff,
  Trash2,
  Loader2,
  Camera,
  UserPlus,
  Terminal,
  Download,
  MailCheck,
  Lock,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import {
  PageContainer,
  PageHeader,
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  Badge,
  Button,
  Input,
  Textarea,
  Select,
  Label,
} from '@/components/ui';

function CareerApplyContent() {
  const searchParams = useSearchParams();
  const initialUrl = searchParams.get('url') || '';

  const [url, setUrl] = useState(initialUrl);
  const [portalEmail, setPortalEmail] = useState('');
  const [portalPassword, setPortalPassword] = useState('');
  const [autoCreateAccount, setAutoCreateAccount] = useState(true);
  const [showAuthOptions, setShowAuthOptions] = useState(false);

  // Unified Default Career Password + Auto-OTP Vault
  const [defaultPwdInfo, setDefaultPwdInfo] = useState<any>(null);
  const [newDefaultPwd, setNewDefaultPwd] = useState('');
  const [showRevealedPwd, setShowRevealedPwd] = useState(false);
  const [savingDefaultPwd, setSavingDefaultPwd] = useState(false);

  // OTP & CAPTCHA live HITL state
  const [otpCode, setOtpCode] = useState('');
  const [captchaCode, setCaptchaCode] = useState('');
  const [resolvingCaptcha, setResolvingCaptcha] = useState(false);
  const [pendingAction, setPendingAction] = useState<'inspect' | 'submit_dry' | 'submit_live'>('inspect');

  const [inspecting, setInspecting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [inspectResult, setInspectResult] = useState<any>(null);
  const [submitResult, setSubmitResult] = useState<any>(null);

  const [fields, setFields] = useState<any[]>([]);
  const [coverLetter, setCoverLetter] = useState('');
  const [resumeType, setResumeType] = useState<'auto' | 'original' | 'tailored'>('auto');

  const [quickJobs, setQuickJobs] = useState<any[]>([]);
  const [savedCredentials, setSavedCredentials] = useState<any[]>([]);

  const loadAuxData = async (revealPwd: boolean = false) => {
    try {
      const [jobsRes, credsRes, defPwdRes] = await Promise.all([
        api.getJobs({ page_size: 4 }).catch(() => ({ items: [] })),
        api.getPortalCredentials().catch(() => ({ items: [] })),
        api.getDefaultPortalPassword(revealPwd).catch(() => null),
      ]);
      setQuickJobs((jobsRes.items || []).filter((j: any) => j.application_url?.startsWith('http')));
      setSavedCredentials(credsRes.items || []);
      if (defPwdRes) setDefaultPwdInfo(defPwdRes);
    } catch {
      // non-fatal
    }
  };

  useEffect(() => {
    loadAuxData(false);
  }, []);

  useEffect(() => {
    if (initialUrl) {
      setUrl(initialUrl);
    }
  }, [initialUrl]);

  const handleSaveDefaultPassword = async (autoGenerate: boolean = false) => {
    if (!autoGenerate && newDefaultPwd.trim().length < 6) {
      toast.error('Please enter a default password of at least 6 characters (or click Auto-Generate).');
      return;
    }
    setSavingDefaultPwd(true);
    try {
      const res = await api.setDefaultPortalPassword(autoGenerate ? undefined : newDefaultPwd.trim());
      setNewDefaultPwd('');
      setShowRevealedPwd(true);
      await loadAuxData(true);
      toast.success(
        autoGenerate
          ? 'Generated & saved unified Default Career Password'
          : 'Saved unified Default Career Password',
        { description: `Used automatically across all career portal Sign In / Sign Up forms (${res.masked_password}).` }
      );
    } catch (e: any) {
      toast.error('Failed to save default password', { description: e.message });
    } finally {
      setSavingDefaultPwd(false);
    }
  };

  const handleToggleRevealDefaultPwd = async () => {
    const next = !showRevealedPwd;
    setShowRevealedPwd(next);
    await loadAuxData(next);
  };

  const handleInspect = async (targetUrl?: string, suppliedOtp?: string) => {
    const activeUrl = (targetUrl ?? url).trim();
    if (!activeUrl.startsWith('http')) {
      toast.error('Please enter a valid career link starting with http:// or https://');
      return;
    }
    setUrl(activeUrl);
    setPendingAction('inspect');
    setInspecting(true);
    setSubmitResult(null);
    try {
      const res = await api.inspectCareerLink({
        url: activeUrl,
        portal_email: portalEmail || undefined,
        portal_password: portalPassword || undefined,
        auto_create_account: autoCreateAccount,
        otp_code: suppliedOtp || undefined,
      });
      setInspectResult(res);
      setFields(res.fields || []);
      setCoverLetter(res.cover_letter || '');
      if (res.recommended_resume_type === 'tailored' || res.recommended_resume_type === 'original') {
        setResumeType(res.recommended_resume_type);
      }

      if (res.status === 'ready') {
        setOtpCode('');
        toast.success(`Inspected ${res.fields?.length || 0} form fields`, {
          description: `${res.job_title} @ ${res.company_name}`,
        });
      } else if (res.status === 'otp_required') {
        toast.warning('Email OTP Verification Required', { description: res.message });
      } else if (res.status === 'auth_required') {
        setShowAuthOptions(true);
        toast.warning('Portal login / account creation required', { description: res.message });
      } else if (res.status === 'blocked_by_challenge') {
        toast.warning('Verification gate detected', { description: res.message });
      }
      loadAuxData(showRevealedPwd);
    } catch (e: any) {
      toast.error('Inspection failed', { description: e.message });
    } finally {
      setInspecting(false);
    }
  };

  const handleFieldChange = (index: number, newValue: any) => {
    setFields((prev) =>
      prev.map((f, i) => (i === index ? { ...f, value: newValue } : f))
    );
  };

  const handleExecuteSubmit = async (dryRun: boolean, suppliedOtp?: string) => {
    if (!inspectResult?.url) return;
    setPendingAction(dryRun ? 'submit_dry' : 'submit_live');
    setSubmitting(true);
    try {
      const res = await api.submitCareerLink({
        url: inspectResult.url,
        fields,
        cover_letter: coverLetter,
        resume_type: resumeType,
        job_id: inspectResult.job_id,
        job_title: inspectResult.job_title,
        company_name: inspectResult.company_name,
        portal_email: portalEmail || undefined,
        portal_password: portalPassword || undefined,
        auto_create_account: autoCreateAccount,
        otp_code: suppliedOtp || undefined,
        dry_run: dryRun,
      });
      setSubmitResult(res);
      if (res.status === 'otp_required') {
        toast.warning('Email OTP Required to complete submission', { description: res.message });
      } else if (res.status === 'captcha_required') {
        setCaptchaCode('');
        toast.warning('Live CAPTCHA Verification Needed', { description: res.message });
      } else if (res.status === 'applied') {
        setOtpCode('');
        setCaptchaCode('');
        toast.success('Application submitted live & DOCX Audit generated!', { description: res.message });
      } else {
        setOtpCode('');
        toast.info(dryRun ? 'Dry-run fill & DOCX audit ready' : 'Execution report ready', {
          description: res.message,
        });
      }
      loadAuxData(showRevealedPwd);
    } catch (e: any) {
      toast.error('Execution failed', { description: e.message });
    } finally {
      setSubmitting(false);
    }
  };

  const handleCaptchaResolve = async () => {
    if (!submitResult?.challenge_session_id || !captchaCode.trim()) {
      toast.error('Please enter the characters shown in the CAPTCHA image.');
      return;
    }
    setResolvingCaptcha(true);
    try {
      const res = await api.resolveCareerChallenge({
        session_id: submitResult.challenge_session_id,
        code: captchaCode.trim(),
      });
      if (res.status === 'session_expired') {
        toast.error('Live CAPTCHA session expired', { description: res.message });
        return;
      }
      setSubmitResult(res);
      setCaptchaCode('');
      if (res.status === 'captcha_required') {
        toast.warning('CAPTCHA mismatch — please try the refreshed image', { description: res.message });
      } else if (res.status === 'applied') {
        toast.success('Application submitted live & DOCX Audit generated!', { description: res.message });
      } else {
        toast.info('Submission completed', { description: res.message });
      }
      loadAuxData(showRevealedPwd);
    } catch (e: any) {
      toast.error('CAPTCHA verification failed', { description: e.message });
    } finally {
      setResolvingCaptcha(false);
    }
  };

  const handleOtpResume = async () => {
    if (!otpCode.trim()) {
      toast.error('Please enter the verification / OTP code sent to your email.');
      return;
    }
    const activeOtpSessionId =
      (inspectResult?.status === 'otp_required' && inspectResult?.challenge_session_id) ||
      (submitResult?.status === 'otp_required' && submitResult?.challenge_session_id);

    if (activeOtpSessionId) {
      const isInspect = inspectResult?.status === 'otp_required';
      if (isInspect) setInspecting(true);
      else setSubmitting(true);
      try {
        const res = await api.resolveCareerChallenge({
          session_id: activeOtpSessionId,
          code: otpCode.trim(),
        });
        if (res.status !== 'session_expired') {
          if (isInspect) {
            setInspectResult(res);
            if (res.status === 'ready') {
              setFields(res.fields || []);
              setCoverLetter(res.cover_letter || '');
              setResumeType(res.recommended_resume_type || 'auto');
              setOtpCode('');
              toast.success(`Verified OTP & inspected ${res.fields?.length || 0} form fields`);
            } else if (res.status === 'otp_required') {
              toast.warning('OTP code not accepted — please check and try again');
            }
          } else {
            setSubmitResult(res);
            if (res.status !== 'otp_required') setOtpCode('');
            if (res.status === 'applied') {
              toast.success('OTP verified & application submitted live!');
            } else if (res.status === 'captcha_required') {
              toast.warning('OTP verified — please complete CAPTCHA below to submit');
            }
          }
          loadAuxData(showRevealedPwd);
          return;
        }
      } catch (e: any) {
        toast.error('OTP verification failed', { description: e.message });
        return;
      } finally {
        setInspecting(false);
        setSubmitting(false);
      }
    }

    if (pendingAction === 'inspect' || !inspectResult?.fields?.length) {
      await handleInspect(url, otpCode.trim());
    } else {
      await handleExecuteSubmit(pendingAction === 'submit_dry', otpCode.trim());
    }
  };

  const handleDeleteCred = async (id: string) => {
    try {
      await api.deletePortalCredential(id);
      toast.success('Removed saved portal credential');
      loadAuxData(showRevealedPwd);
    } catch (e: any) {
      toast.error('Failed to remove credential', { description: e.message });
    }
  };

  const getSourceBadge = (source: string) => {
    switch (source) {
      case 'cover_letter':
        return <Badge variant="brand">Cover Letter</Badge>;
      case 'resume_pdf':
        return <Badge variant="success">Resume PDF</Badge>;
      case 'learned_memory_bank':
        return <Badge variant="brand">Memory Bank</Badge>;
      case 'compliance_consent':
        return <Badge variant="success">Consent</Badge>;
      case 'eeo_default':
        return <Badge variant="neutral">EEO Default</Badge>;
      case 'needs_input':
        return <Badge variant="warning">Needs Input</Badge>;
      default:
        return <Badge variant="neutral">Profile Auto-Fill</Badge>;
    }
  };

  const otpBanner =
    inspectResult?.status === 'otp_required'
      ? inspectResult
      : submitResult?.status === 'otp_required'
      ? submitResult
      : null;

  return (
    <PageContainer className="space-y-6">
      <PageHeader
        eyebrow="Live Browser Automation"
        title="Apply via Career Link"
        description="Paste any career page URL. Playwright uses your unified Default Portal Password to Sign In or Create Account, auto-reads email OTP via Gmail IMAP (or prompts cleanly), fills every box & cover letter, submits, and exports a full DOCX Fill Audit Report."
        actions={
          <Link href="/applications">
            <Button variant="outline" size="sm">
              <FileText className="h-3.5 w-3.5" />
              <span>View Applications</span>
            </Button>
          </Link>
        }
      />

      {/* Unified Default Career Password & Auto-OTP Settings Card */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <Lock className="h-4 w-4 text-brand-600" />
                <span>Unified Career Portal Password &amp; OTP Verification</span>
              </CardTitle>
              <CardDescription className="text-xs">
                Used automatically for Sign In / Create Account across ALL career portals (encrypted per user).
              </CardDescription>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {defaultPwdInfo?.imap_configured ? (
                <Badge variant="success">
                  <MailCheck className="h-3 w-3" />
                  <span>Gmail IMAP Auto-OTP Active</span>
                </Badge>
              ) : (
                <Link href="/smtp">
                  <Badge variant="warning" className="cursor-pointer hover:opacity-90">
                    <AlertTriangle className="h-3 w-3" />
                    <span>Connect Gmail in SMTP &amp; Verify for Auto-OTP</span>
                  </Badge>
                </Link>
              )}
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between rounded-lg border border-line bg-surface-subtle/50 p-3.5">
            <div className="space-y-1 text-xs">
              <div className="flex items-center gap-2 font-medium text-ink">
                <span>Current Default Career Password:</span>
                {defaultPwdInfo?.has_default_password ? (
                  <code className="rounded border border-line bg-surface px-2 py-0.5 font-mono text-xs text-brand-700">
                    {showRevealedPwd && defaultPwdInfo.revealed_password
                      ? defaultPwdInfo.revealed_password
                      : defaultPwdInfo.masked_password}
                  </code>
                ) : (
                  <Badge variant="warning">Not Set Yet (Auto-generated on first signup)</Badge>
                )}
                {defaultPwdInfo?.has_default_password && (
                  <button
                    type="button"
                    onClick={handleToggleRevealDefaultPwd}
                    className="inline-flex items-center gap-1 text-[11px] text-ink-muted hover:text-ink"
                  >
                    {showRevealedPwd ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                    <span>{showRevealedPwd ? 'Hide' : 'Reveal'}</span>
                  </button>
                )}
              </div>
              <p className="text-[11px] text-ink-muted">
                How OTP works: If a portal asks for an email verification code after Create Account, AgentHunt checks your connected Gmail IMAP inbox automatically first, or pauses and displays an OTP input box here so you can paste the code without losing the session.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Input
                type="password"
                value={newDefaultPwd}
                onChange={(e) => setNewDefaultPwd(e.target.value)}
                placeholder="Set custom default password..."
                className="w-48 text-xs"
              />
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => handleSaveDefaultPassword(false)}
                disabled={savingDefaultPwd || !newDefaultPwd.trim()}
              >
                Save Password
              </Button>
              <Button
                type="button"
                variant="primary"
                size="sm"
                onClick={() => handleSaveDefaultPassword(true)}
                disabled={savingDefaultPwd}
              >
                {savingDefaultPwd ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                <span>Auto-Generate Default</span>
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Step 1: Career Link Input & Portal Account Options */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Link2 className="h-4 w-4 text-brand-600" />
            <span>1. Target Career / Application URL</span>
          </CardTitle>
          <CardDescription>
            Supports Greenhouse, Ashby, Lever, Workday, and direct company career application pages.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row">
            <Input
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://job-boards.greenhouse.io/company/jobs/123456"
              className="flex-1 font-mono text-xs"
            />
            <Button
              variant="primary"
              onClick={() => handleInspect()}
              disabled={inspecting || !url.trim()}
              className="shrink-0"
            >
              {inspecting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Inspecting Form...</span>
                </>
              ) : (
                <>
                  <Play className="h-4 w-4" />
                  <span>Inspect &amp; Auto-Fill Form</span>
                </>
              )}
            </Button>
          </div>

          {quickJobs.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="font-medium text-ink-muted">Live Verified Links:</span>
              {quickJobs.map((j) => (
                <button
                  key={j.id}
                  type="button"
                  onClick={() => handleInspect(j.application_url)}
                  disabled={inspecting}
                  className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface-subtle px-3 py-1 text-[11px] font-medium text-ink hover:border-brand-500 hover:bg-brand-50/40 transition-colors"
                >
                  <span>{j.company_name}</span>
                  <span className="text-ink-muted">· {j.title.slice(0, 26)}</span>
                </button>
              ))}
            </div>
          )}

          {/* Portal Login / Account Creation Panel */}
          <div className="rounded-lg border border-line bg-surface-subtle/50 p-3.5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="flex items-center gap-2 text-xs font-medium text-ink cursor-pointer">
                <input
                  type="checkbox"
                  checked={autoCreateAccount}
                  onChange={(e) => setAutoCreateAccount(e.target.checked)}
                  className="accent-brand-600 h-3.5 w-3.5"
                />
                <UserPlus className="h-3.5 w-3.5 text-brand-600" />
                <span>
                  Auto-login or create candidate portal account using my unified Default Career Password
                </span>
              </label>

              <Button
                type="button"
                variant="ghost"
                size="xs"
                onClick={() => setShowAuthOptions(!showAuthOptions)}
              >
                <KeyRound className="h-3 w-3" />
                <span>{showAuthOptions ? 'Hide Domain Override' : 'Override Portal Email/Password'}</span>
              </Button>
            </div>

            {showAuthOptions && (
              <div className="grid grid-cols-1 gap-3 pt-2 border-t border-line sm:grid-cols-2">
                <div className="space-y-1">
                  <Label className="text-xs">Portal Email / Username (optional override)</Label>
                  <Input
                    value={portalEmail}
                    onChange={(e) => setPortalEmail(e.target.value)}
                    placeholder="Uses your profile email if blank"
                    className="text-xs"
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Portal Password (optional — uses unified Default Password if blank)</Label>
                  <Input
                    type="password"
                    value={portalPassword}
                    onChange={(e) => setPortalPassword(e.target.value)}
                    placeholder="Leave blank to use unified Default Career Password"
                    className="text-xs"
                  />
                </div>
              </div>
            )}

            {savedCredentials.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-line/70 text-[11px]">
                <span className="text-ink-muted font-medium">Saved Portal Accounts:</span>
                {savedCredentials.map((c) => (
                  <span
                    key={c.id}
                    className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-2 py-0.5 text-ink-secondary"
                  >
                    <KeyRound className="h-3 w-3 text-emerald-600" />
                    <span className="font-medium text-ink">{c.domain}</span>
                    <span>({c.login_email})</span>
                    <button
                      type="button"
                      onClick={() => handleDeleteCred(c.id)}
                      className="text-ink-muted hover:text-red-600 ml-1"
                      title="Delete saved portal credentials"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Interactive OTP Entry Card */}
      {otpBanner && (
        <Card className="border-brand-300 bg-brand-50/40">
          <CardContent className="p-5 space-y-4">
            <div className="flex items-start gap-3">
              <MailCheck className="h-5 w-5 text-brand-600 shrink-0 mt-0.5" />
              <div className="space-y-1 flex-1">
                <h3 className="text-sm font-semibold text-ink">
                  Email OTP / Verification Code Required ({otpBanner.domain || 'Career Portal'})
                </h3>
                <p className="text-xs text-ink-secondary leading-relaxed">{otpBanner.message}</p>
                <div className="flex flex-col sm:flex-row gap-2.5 pt-2">
                  <Input
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value)}
                    placeholder="Enter 4-8 digit OTP code from your email..."
                    className="max-w-xs font-mono text-sm"
                  />
                  <Button
                    variant="primary"
                    onClick={handleOtpResume}
                    disabled={inspecting || submitting || !otpCode.trim()}
                  >
                    {inspecting || submitting ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <CheckCircle2 className="h-4 w-4" />
                    )}
                    <span>Verify OTP &amp; Continue</span>
                  </Button>
                </div>
              </div>
            </div>
            {otpBanner.screenshot_filename && (
              <img
                src={api.getCareerScreenshotUrl(otpBanner.screenshot_filename)}
                alt="OTP Prompt Screenshot"
                className="w-full max-h-80 rounded-lg border border-line object-contain bg-white"
              />
            )}
          </CardContent>
        </Card>
      )}

      {/* Blocked / Auth Warning State */}
      {inspectResult && inspectResult.status !== 'ready' && inspectResult.status !== 'otp_required' && (
        <Card className="border-amber-300 bg-amber-50/40">
          <CardContent className="p-5 space-y-4">
            <div className="flex items-start gap-3">
              <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
              <div className="space-y-1">
                <h3 className="text-sm font-semibold text-amber-950">
                  {inspectResult.status === 'auth_required'
                    ? 'Portal Authentication / Verification Required'
                    : 'Human Verification / CAPTCHA Gate Detected'}
                </h3>
                <p className="text-xs text-amber-900 leading-relaxed">{inspectResult.message}</p>
              </div>
            </div>
            {inspectResult.screenshot_filename && (
              <div className="rounded-lg border border-amber-200 overflow-hidden bg-white">
                <div className="px-3 py-1.5 bg-amber-100/70 text-[11px] font-medium text-amber-900 flex items-center gap-1.5">
                  <Camera className="h-3.5 w-3.5" />
                  <span>Browser State Screenshot</span>
                </div>
                <img
                  src={api.getCareerScreenshotUrl(inspectResult.screenshot_filename)}
                  alt="Portal state"
                  className="w-full max-h-96 object-contain"
                />
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Step 2: Ready Form Review, Cover Letter, ATS 85% Rule & All Textboxes */}
      {inspectResult && inspectResult.status === 'ready' && (
        <div className="space-y-6">
          <Card>
            <CardContent className="p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-lg font-semibold text-ink">{inspectResult.job_title}</h2>
                    <Badge variant="brand" className="capitalize">
                      {inspectResult.portal_type}
                    </Badge>
                    {inspectResult.has_saved_credentials && (
                      <Badge variant="success">
                        <KeyRound className="h-3 w-3" />
                        <span>Portal Credentials Active</span>
                      </Badge>
                    )}
                  </div>
                  <p className="text-xs text-ink-secondary">
                    {inspectResult.company_name} · {inspectResult.location} ·{' '}
                    <a
                      href={inspectResult.url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-brand-600 hover:underline inline-flex items-center gap-1"
                    >
                      <span>Open Original Link</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </p>
                </div>

                {inspectResult.ats_check && (
                  <div className="flex items-center gap-3 rounded-lg border border-line bg-surface-subtle px-4 py-2.5">
                    <div
                      className={`text-lg font-bold font-mono tabular-nums ${
                        inspectResult.ats_check.needs_tailoring
                          ? 'text-amber-700'
                          : 'text-emerald-700'
                      }`}
                    >
                      {inspectResult.ats_check.ats_score}%
                    </div>
                    <div className="text-xs">
                      <div className="font-semibold text-ink">ATS Score (85% Rule)</div>
                      <div className="text-ink-muted">
                        {inspectResult.ats_check.needs_tailoring
                          ? 'Below 85% → AI-Tailored ATS Resume'
                          : '≥ 85% → Original Master Resume'}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3 pt-2 border-t border-line text-xs">
                {[
                  {
                    id: 'auto',
                    title: 'Auto (85% Threshold Rule)',
                    desc: `Uses ${
                      inspectResult.ats_check?.needs_tailoring ? 'AI-Tailored ATS' : 'Original Master'
                    } PDF`,
                  },
                  {
                    id: 'original',
                    title: 'Force Original Resume',
                    desc: 'Upload your base uploaded PDF',
                  },
                  {
                    id: 'tailored',
                    title: 'Force AI-Tailored ATS PDF',
                    desc: 'Optimize skills & projects for this JD',
                  },
                ].map((opt) => (
                  <label
                    key={opt.id}
                    className={`flex cursor-pointer items-start gap-2 rounded-md border p-2.5 transition-colors ${
                      resumeType === opt.id
                        ? 'border-brand-600 bg-brand-50/50'
                        : 'border-line bg-surface hover:border-line-strong'
                    }`}
                  >
                    <input
                      type="radio"
                      name="career_resume_type"
                      checked={resumeType === opt.id}
                      onChange={() => setResumeType(opt.id as any)}
                      className="mt-0.5 accent-brand-600"
                    />
                    <div>
                      <div className="font-semibold text-ink">{opt.title}</div>
                      <div className="text-[11px] text-ink-muted">{opt.desc}</div>
                    </div>
                  </label>
                ))}
              </div>
            </CardContent>
          </Card>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <Sparkles className="h-4 w-4 text-brand-600" />
                  <span>Tailored Cover Letter</span>
                </CardTitle>
                <CardDescription className="text-xs">
                  Auto-generated from your verified profile and injected into cover-letter / motivation boxes.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Textarea
                  rows={10}
                  value={coverLetter}
                  onChange={(e) => setCoverLetter(e.target.value)}
                  className="text-xs leading-relaxed"
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <Eye className="h-4 w-4 text-emerald-700" />
                  <span>Live Career Form Screenshot</span>
                </CardTitle>
                <CardDescription className="text-xs">
                  Captured directly from Playwright Chromium after inspecting the career URL.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {inspectResult.screenshot_filename ? (
                  <img
                    src={api.getCareerScreenshotUrl(inspectResult.screenshot_filename)}
                    alt="Inspected Career Form"
                    className="w-full max-h-64 rounded-md border border-line object-contain bg-surface-subtle"
                  />
                ) : (
                  <div className="flex h-48 items-center justify-center rounded-md border border-dashed border-line text-xs text-ink-muted">
                    No preview screenshot captured
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="text-base">
                    2. All Detected Form Textboxes &amp; Inputs ({fields.length})
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Review or edit any pre-filled field before Playwright fills and submits the real career page.
                  </CardDescription>
                </div>
                <Badge variant="neutral" className="font-mono text-[11px]">
                  {fields.length} Controls Discovered
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {fields.length === 0 ? (
                <div className="rounded-md border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                  No standard input controls were detected on this URL (it may render inside a protected external portal or require manual sign-in).
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {fields.map((f, idx) => {
                    const isLong = f.type === 'textarea' || String(f.value || '').length > 100;
                    return (
                      <div
                        key={idx}
                        className={`rounded-lg border border-line bg-surface-subtle/30 p-3.5 space-y-2 ${
                          isLong ? 'md:col-span-2' : ''
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <Label className="text-xs font-semibold text-ink">
                            {f.label}
                            {f.required && <span className="ml-1 text-red-600">*</span>}
                          </Label>
                          <div className="flex items-center gap-1.5">
                            {getSourceBadge(f.source)}
                            <span className="font-mono text-[10px] text-ink-muted uppercase">
                              {f.role === 'combobox' ? 'dropdown' : f.type}
                            </span>
                          </div>
                        </div>

                        {f.type === 'file' ? (
                          <div className="flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50/60 px-3 py-2 text-xs text-emerald-900">
                            <FileText className="h-4 w-4 shrink-0" />
                            <span>{f.value}</span>
                          </div>
                        ) : f.type === 'checkbox' || f.type === 'radio' ? (
                          <label className="flex items-center gap-2 text-xs text-ink cursor-pointer">
                            <input
                              type="checkbox"
                              checked={String(f.value).toLowerCase() === 'true' || String(f.value).toLowerCase() === 'yes'}
                              onChange={(e) =>
                                handleFieldChange(idx, e.target.checked ? 'true' : 'false')
                              }
                              className="accent-brand-600 h-4 w-4"
                            />
                            <span>Check / Select this option when filling form</span>
                          </label>
                        ) : f.tag === 'select' && f.options?.length > 0 ? (
                          <Select
                            value={String(f.value || '')}
                            onChange={(e) => handleFieldChange(idx, e.target.value)}
                            className="text-xs"
                          >
                            <option value="">-- Select Option --</option>
                            {f.options.map((opt: any, oIdx: number) => (
                              <option key={oIdx} value={opt.value}>
                                {opt.text || opt.value}
                              </option>
                            ))}
                          </Select>
                        ) : f.type === 'textarea' ? (
                          <Textarea
                            rows={3}
                            value={String(f.value || '')}
                            onChange={(e) => handleFieldChange(idx, e.target.value)}
                            placeholder={`Enter response for ${f.label}`}
                            className="text-xs"
                          />
                        ) : (
                          <Input
                            value={String(f.value || '')}
                            onChange={(e) => handleFieldChange(idx, e.target.value)}
                            placeholder={f.placeholder || `Enter ${f.label}`}
                            className="text-xs"
                          />
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-line">
                <div className="flex items-center gap-2 text-xs text-ink-muted">
                  <ShieldCheck className="h-4 w-4 text-emerald-700" />
                  <span>
                    Exports a DOCX Fill Audit Report with every filled field &amp; screenshot after execution.
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-2.5">
                  <Button
                    variant="outline"
                    onClick={() => handleExecuteSubmit(true)}
                    disabled={submitting || fields.length === 0}
                  >
                    {submitting ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                    <span>Dry Run (Fill Preview + Audit Doc)</span>
                  </Button>

                  <Button
                    variant="primary"
                    onClick={() => handleExecuteSubmit(false)}
                    disabled={submitting || fields.length === 0}
                  >
                    {submitting ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" />
                        <span>Filling &amp; Submitting...</span>
                      </>
                    ) : (
                      <>
                        <Send className="h-4 w-4" />
                        <span>Auto-Fill &amp; Submit Application</span>
                      </>
                    )}
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Interactive Visual CAPTCHA Handoff Card (Live Same-Session Resolution) */}
      {submitResult?.status === 'captcha_required' && (
        <Card className="border-amber-300 bg-amber-50/40">
          <CardContent className="p-5 space-y-4">
            <div className="flex items-start gap-3">
              <ShieldCheck className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
              <div className="space-y-1 flex-1">
                <h3 className="text-sm font-semibold text-ink">
                  Visual CAPTCHA Verification Required ({submitResult.company_name || 'Career Portal'})
                </h3>
                <p className="text-xs text-ink-secondary leading-relaxed">{submitResult.message}</p>

                {submitResult.captcha_image_filename && (
                  <div className="pt-2">
                    <div className="inline-block rounded-lg border border-amber-300 bg-white p-2 shadow-sm">
                      <img
                        src={api.getCareerScreenshotUrl(submitResult.captcha_image_filename)}
                        alt="Live CAPTCHA Image"
                        className="max-h-28 w-auto object-contain"
                      />
                    </div>
                  </div>
                )}

                <div className="flex flex-col sm:flex-row gap-2.5 pt-2">
                  <Input
                    value={captchaCode}
                    onChange={(e) => setCaptchaCode(e.target.value)}
                    placeholder="Type characters from CAPTCHA image..."
                    className="max-w-xs font-mono text-sm"
                  />
                  <Button
                    variant="primary"
                    onClick={handleCaptchaResolve}
                    disabled={resolvingCaptcha || !captchaCode.trim()}
                  >
                    {resolvingCaptcha ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Send className="h-4 w-4" />
                    )}
                    <span>Enter CAPTCHA &amp; Submit Live</span>
                  </Button>
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Step 3: Submission Verification, Per-Field Audit Table & DOCX Export */}
      {submitResult && submitResult.status !== 'captcha_required' && submitResult.status !== 'otp_required' && (
        <Card
          className={
            submitResult.status === 'applied'
              ? 'border-emerald-300 bg-emerald-50/30'
              : 'border-brand-300 bg-brand-50/20'
          }
        >
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-1">
                <CardTitle className="flex items-center gap-2 text-base">
                  {submitResult.status === 'applied' ? (
                    <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                  ) : (
                    <Terminal className="h-5 w-5 text-brand-600" />
                  )}
                  <span>
                    {submitResult.status === 'applied'
                      ? 'Application Submitted & Confirmed'
                      : 'Playwright Fill Verification & Audit Report'}
                  </span>
                </CardTitle>
                <CardDescription className="text-xs text-ink">
                  {submitResult.message} · Resume: <strong>{submitResult.resume_used}</strong>
                </CardDescription>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={submitResult.status === 'applied' ? 'success' : 'brand'}>
                  {submitResult.pipeline_stage}
                </Badge>
                {submitResult.audit_doc_filename && (
                  <a
                    href={api.getCareerAuditDocUrl(submitResult.audit_doc_filename)}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <Button variant="primary" size="sm">
                      <Download className="h-4 w-4" />
                      <span>Export Fill Audit (.docx)</span>
                    </Button>
                  </a>
                )}
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-6">
            {/* Field-by-field live Playwright Fill Verification Table */}
            {submitResult.field_results?.length > 0 && (
              <div className="space-y-2">
                <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                  Exact Values Filled Per Option ({submitResult.field_results.length} Controls Audited)
                </div>
                <div className="overflow-x-auto rounded-lg border border-line bg-surface">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-line bg-surface-subtle text-[11px] font-semibold uppercase text-ink-muted">
                      <tr>
                        <th className="px-3 py-2">#</th>
                        <th className="px-3 py-2">Career Field / Option</th>
                        <th className="px-3 py-2">Type</th>
                        <th className="px-3 py-2">Value Entered</th>
                        <th className="px-3 py-2">Result</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line">
                      {submitResult.field_results.map((fr: any, idx: number) => (
                        <tr key={idx} className="hover:bg-surface-subtle/40">
                          <td className="px-3 py-2 font-mono text-ink-muted">{idx + 1}</td>
                          <td className="px-3 py-2 font-medium text-ink max-w-xs">{fr.label}</td>
                          <td className="px-3 py-2 font-mono text-[11px] text-ink-muted">{fr.control_type}</td>
                          <td className="px-3 py-2 text-ink-secondary max-w-md break-words">
                            {fr.value_filled ? String(fr.value_filled).slice(0, 180) : <span className="italic text-ink-muted">(blank)</span>}
                          </td>
                          <td className="px-3 py-2">
                            <Badge
                              variant={
                                fr.fill_status?.startsWith('FAILED')
                                  ? 'danger'
                                  : fr.fill_status?.startsWith('SKIPPED')
                                  ? 'warning'
                                  : 'success'
                              }
                            >
                              {fr.fill_status}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              <div className="space-y-2">
                <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                  Automation Execution Log
                </div>
                <div className="rounded-lg border border-line bg-surface p-3 space-y-2 max-h-80 overflow-y-auto text-xs">
                  {(submitResult.logs || []).map((log: any, i: number) => (
                    <div key={i} className="flex items-start gap-2 border-b border-line/50 pb-2 last:border-0 last:pb-0">
                      <Badge
                        variant={
                          log.status === 'success'
                            ? 'success'
                            : log.status === 'warning'
                            ? 'warning'
                            : 'neutral'
                        }
                        className="font-mono text-[10px] shrink-0"
                      >
                        {log.action}
                      </Badge>
                      <span className="text-ink-secondary">{log.details}</span>
                    </div>
                  ))}
                </div>
                <div className="pt-2">
                  <Link href="/applications">
                    <Button variant="outline" size="sm">
                      <ExternalLink className="h-3.5 w-3.5" />
                      <span>View Saved Application in Pipeline</span>
                    </Button>
                  </Link>
                </div>
              </div>

              {submitResult.screenshot_filename && (
                <div className="space-y-2">
                  <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                    Post-Execution Verification Screenshot
                  </div>
                  <img
                    src={api.getCareerScreenshotUrl(submitResult.screenshot_filename)}
                    alt="Execution verification screenshot"
                    className="w-full max-h-80 rounded-lg border border-line object-contain bg-white"
                  />
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      )}
    </PageContainer>
  );
}

export default function CareerApplyPage() {
  return (
    <Suspense fallback={<PageContainer><div className="p-8 text-xs text-ink-muted">Loading Career Link Applier...</div></PageContainer>}>
      <CareerApplyContent />
    </Suspense>
  );
}
