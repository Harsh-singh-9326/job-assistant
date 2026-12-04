'use client';

import React, { useState, useRef, useEffect } from 'react';
import { useUser } from '@clerk/nextjs';
import {
  Upload,
  CheckCircle2,
  ArrowRight,
  ArrowLeft,
  Plus,
  X,
  Briefcase,
  MapPin,
  FileText,
  Sparkles,
  User,
  Phone,
  Linkedin,
  Globe,
} from 'lucide-react';
import { toast } from 'sonner';
import { api, getUser } from '@/lib/api';

const HAS_CLERK = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);

function ClerkNameBridge({ onName }: { onName: (name: string) => void }) {
  const { user: clerkUser } = useUser();
  const onNameRef = useRef(onName);
  onNameRef.current = onName;

  useEffect(() => {
    if (clerkUser?.fullName) onNameRef.current(clerkUser.fullName);
  }, [clerkUser?.fullName]);
  return null;
}
import {
  CareerPreferences,
  POPULAR_FIELDS,
  INDIAN_CITIES,
  EXPERIENCE_LABELS,
  loadCareerPreferences,
  saveCareerPreferences,
} from '@/lib/preferences';
import { Card, Button, Input, Label, Badge } from '@/components/ui';

interface FieldOnboardingFlowProps {
  initialProfile?: any;
  onComplete: (prefs: CareerPreferences) => void;
}

export default function FieldOnboardingFlow({
  initialProfile,
  onComplete,
}: FieldOnboardingFlowProps) {
  const existing = loadCareerPreferences();
  const localUser = typeof window !== 'undefined' ? getUser() : null;
  const initialFields =
    existing.favoriteFields.length > 0
      ? existing.favoriteFields
      : Array.isArray(initialProfile?.target_roles)
      ? initialProfile.target_roles.slice(0, 3)
      : [];

  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);

  // Personal Details
  const [fullName, setFullName] = useState(
    existing.fullName || initialProfile?.full_name || localUser?.full_name || ''
  );
  const [phone, setPhone] = useState(
    existing.phone || initialProfile?.phone || ''
  );
  const [preferredLocation, setPreferredLocation] = useState(
    existing.preferredLocation || initialProfile?.location || ''
  );
  const [linkedinUrl, setLinkedinUrl] = useState(
    existing.linkedinUrl || initialProfile?.linkedin_url || ''
  );
  const [portfolioUrl, setPortfolioUrl] = useState(
    existing.portfolioUrl || initialProfile?.portfolio_url || ''
  );

  // Career Fields & Preferences
  const [favoriteFields, setFavoriteFields] = useState<string[]>(initialFields);
  const [customField, setCustomField] = useState('');
  const [experienceLevel, setExperienceLevel] =
    useState<CareerPreferences['experienceLevel']>(existing.experienceLevel);
  const [workMode, setWorkMode] = useState<CareerPreferences['workMode']>(
    existing.workMode
  );

  // Resume Upload
  const [resumeFileName, setResumeFileName] = useState<string | undefined>(
    existing.resumeFileName
  );
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Pre-fill full name from local user if empty
  useEffect(() => {
    if (!fullName && localUser?.full_name) {
      setFullName(localUser.full_name);
    }
  }, [localUser?.full_name, fullName]);

  const toggleField = (field: string) => {
    if (favoriteFields.includes(field)) {
      setFavoriteFields(favoriteFields.filter((f) => f !== field));
      return;
    }
    if (favoriteFields.length >= 3) {
      toast.info('You can select up to 3 favorite fields', {
        description: 'Remove one to add another so job matches stay focused.',
      });
      return;
    }
    setFavoriteFields([...favoriteFields, field]);
  };

  const handleAddCustomField = (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = customField.trim();
    if (!cleaned) return;
    if (favoriteFields.some((f) => f.toLowerCase() === cleaned.toLowerCase())) {
      setCustomField('');
      return;
    }
    if (favoriteFields.length >= 3) {
      toast.info('Maximum 3 favorite fields allowed');
      return;
    }
    setFavoriteFields([...favoriteFields, cleaned]);
    setCustomField('');
  };

  const handleResumeUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setResumeFileName(file.name);
    try {
      setUploading(true);
      const res = await api.uploadResume(file, true);
      const ext = res?.extracted_data || {};
      if (ext.full_name && !fullName) setFullName(ext.full_name);
      if (ext.phone && !phone) setPhone(ext.phone);
      if (ext.location && !preferredLocation) setPreferredLocation(ext.location);
      if (ext.linkedin_url && !linkedinUrl) setLinkedinUrl(ext.linkedin_url);
      if (ext.portfolio_url && !portfolioUrl) setPortfolioUrl(ext.portfolio_url);
      if (Array.isArray(ext.target_roles) && ext.target_roles.length > 0 && favoriteFields.length === 0) {
        setFavoriteFields(ext.target_roles.slice(0, 3));
      }
      toast.success('Resume parsed successfully', {
        description: `Pre-filled your details from ${file.name}.`,
      });
    } catch {
      toast.success(`Resume attached (${file.name})`, {
        description: 'Complete your personal details in the next step.',
      });
    } finally {
      setUploading(false);
    }
  };

  const handleFinish = async () => {
    if (!fullName.trim()) {
      toast.error('Please enter your full name');
      setStep(2);
      return;
    }
    if (favoriteFields.length === 0) {
      toast.error('Select at least 1 favorite career field');
      setStep(3);
      return;
    }

    const finalPrefs: CareerPreferences = {
      fullName: fullName.trim(),
      phone: phone.trim(),
      linkedinUrl: linkedinUrl.trim(),
      portfolioUrl: portfolioUrl.trim(),
      favoriteFields: favoriteFields.slice(0, 3),
      experienceLevel,
      workMode,
      preferredLocation: preferredLocation.trim() || 'Mumbai',
      resumeFileName,
      onboardingCompleted: true,
    };

    try {
      setSaving(true);
      saveCareerPreferences(finalPrefs);
      await api
        .updateProfile({
          full_name: finalPrefs.fullName,
          phone: finalPrefs.phone,
          linkedin_url: finalPrefs.linkedinUrl,
          portfolio_url: finalPrefs.portfolioUrl,
          target_roles: finalPrefs.favoriteFields,
          location: finalPrefs.preferredLocation,
          headline: `${finalPrefs.favoriteFields[0]} · ${EXPERIENCE_LABELS[finalPrefs.experienceLevel]}`,
          onboarding_completed: true,
        })
        .catch(() => null);

      toast.success('Welcome to JobOrbit!', {
        description: `Workspace personalized for ${finalPrefs.favoriteFields.join(' · ')}`,
      });
      onComplete(finalPrefs);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6 sm:py-12">
      {HAS_CLERK && (
        <ClerkNameBridge
          onName={(name) => {
            if (!fullName && name) setFullName(name);
          }}
        />
      )}
      {/* Header */}
      <div className="mb-8 space-y-2 text-center">
        <div className="inline-flex items-center gap-2">
          <img src="/joborbit-logo.png" alt="JobOrbit" className="h-7 w-auto" />
          <span className="text-base font-semibold tracking-tight text-ink">
            JobOrbit Setup
          </span>
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
          Set up your JobOrbit profile
        </h1>
        <p className="mx-auto max-w-lg text-sm text-ink-secondary">
          Upload your resume, confirm your personal details, and choose up to 3
          favorite career fields so we tailor every job and application to you.
        </p>
      </div>

      {/* 4-Step Progress Bar */}
      <div className="mb-6 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
        {[
          { n: 1 as const, label: '1. Resume' },
          { n: 2 as const, label: '2. Personal Info' },
          { n: 3 as const, label: '3. Fields (Max 3)' },
          { n: 4 as const, label: '4. Launch' },
        ].map((s) => (
          <button
            key={s.n}
            type="button"
            onClick={() => setStep(s.n)}
            className={`rounded-md border px-3 py-2 text-center font-medium transition-colors ${
              step === s.n
                ? 'border-brand-600 bg-brand-50 text-brand-700'
                : step > s.n
                ? 'border-emerald-200 bg-emerald-50/70 text-emerald-800'
                : 'border-line bg-surface text-ink-muted'
            }`}
          >
            {s.label}
          </button>
        ))}
      </div>

      <Card className="p-6 sm:p-8">
        {/* STEP 1: RESUME UPLOAD */}
        {step === 1 && (
          <div className="space-y-6">
            <div>
              <h2 className="text-base font-semibold text-ink">
                Upload your resume
              </h2>
              <p className="mt-1 text-xs text-ink-secondary">
                Upload a PDF or DOCX resume to auto-fill your contact info, skills,
                and suggested fields — or skip and enter details manually.
              </p>
            </div>

            <div
              onClick={() => fileInputRef.current?.click()}
              className="flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-line-strong bg-surface-subtle/50 px-6 py-10 text-center transition-colors hover:border-brand-500 hover:bg-brand-50/30"
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.doc"
                onChange={handleResumeUpload}
                className="hidden"
              />
              <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-md border border-line bg-surface text-brand-600 shadow-card">
                <Upload className="h-5 w-5" />
              </div>
              <div className="text-sm font-medium text-ink">
                {uploading
                  ? 'Parsing resume…'
                  : resumeFileName
                  ? resumeFileName
                  : 'Click to upload PDF or DOCX resume'}
              </div>
              <p className="mt-1 text-xs text-ink-muted">
                PDF or DOCX up to 10MB · Encrypted at rest
              </p>
              {resumeFileName && (
                <Badge variant="success" className="mt-3">
                  <CheckCircle2 className="h-3 w-3" />
                  Attached
                </Badge>
              )}
            </div>

            <div className="flex items-center justify-between pt-2">
              <Button variant="ghost" size="sm" onClick={() => setStep(2)}>
                Skip for now
              </Button>
              <Button variant="primary" size="md" onClick={() => setStep(2)}>
                <span>Continue to Personal Details</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}

        {/* STEP 2: PERSONAL DETAILS */}
        {step === 2 && (
          <div className="space-y-5">
            <div>
              <h2 className="text-base font-semibold text-ink">
                Confirm your personal details
              </h2>
              <p className="mt-1 text-xs text-ink-secondary">
                Used to populate your ATS resumes, application forms, and recruiter
                email signatures accurately.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="onb-name">Full Name *</Label>
                <div className="relative">
                  <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
                  <Input
                    id="onb-name"
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="e.g. Priya Verma"
                    className="pl-9"
                  />
                </div>
              </div>

              <div>
                <Label htmlFor="onb-phone">Phone Number</Label>
                <div className="relative">
                  <Phone className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
                  <Input
                    id="onb-phone"
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+91 9876543210"
                    className="pl-9"
                  />
                </div>
              </div>

              <div>
                <Label htmlFor="onb-location">Your City (India) *</Label>
                <div className="relative">
                  <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
                  <select
                    id="onb-location"
                    value={INDIAN_CITIES.includes(preferredLocation) ? preferredLocation : 'custom'}
                    onChange={(e) => {
                      if (e.target.value !== 'custom') {
                        setPreferredLocation(e.target.value);
                      } else {
                        setPreferredLocation('');
                      }
                    }}
                    className="flex h-9 w-full rounded-md border border-line bg-surface pl-9 pr-3 text-sm text-ink shadow-card focus:border-brand-600 focus:outline-none"
                  >
                    {INDIAN_CITIES.map((city) => (
                      <option key={city} value={city}>
                        {city}
                      </option>
                    ))}
                    <option value="custom">Other Indian City…</option>
                  </select>
                </div>
                {!INDIAN_CITIES.includes(preferredLocation) && (
                  <Input
                    type="text"
                    value={preferredLocation}
                    onChange={(e) => setPreferredLocation(e.target.value)}
                    placeholder="Enter your Indian city (e.g. Surat, Nagpur, Lucknow)"
                    className="mt-2"
                  />
                )}
              </div>

              <div>
                <Label htmlFor="onb-linkedin">LinkedIn Profile URL (Optional)</Label>
                <div className="relative">
                  <Linkedin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
                  <Input
                    id="onb-linkedin"
                    type="url"
                    value={linkedinUrl}
                    onChange={(e) => setLinkedinUrl(e.target.value)}
                    placeholder="https://linkedin.com/in/your-profile"
                    className="pl-9"
                  />
                </div>
              </div>

              <div className="sm:col-span-2">
                <Label htmlFor="onb-portfolio">GitHub / Portfolio URL (Optional)</Label>
                <div className="relative">
                  <Globe className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
                  <Input
                    id="onb-portfolio"
                    type="url"
                    value={portfolioUrl}
                    onChange={(e) => setPortfolioUrl(e.target.value)}
                    placeholder="https://github.com/your-handle or https://your-site.dev"
                    className="pl-9"
                  />
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between pt-2">
              <Button variant="outline" size="sm" onClick={() => setStep(1)}>
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Back</span>
              </Button>
              <Button
                variant="primary"
                size="md"
                onClick={() => {
                  if (!fullName.trim()) {
                    toast.error('Please enter your full name');
                    return;
                  }
                  setStep(3);
                }}
              >
                <span>Continue to Career Fields</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}

        {/* STEP 3: FAVORITE FIELDS (MAX 3) & EXPERIENCE */}
        {step === 3 && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-ink">
                  Choose your favorite career fields
                </h2>
                <p className="mt-0.5 text-xs text-ink-secondary">
                  Pick 1 to 3 fields — we will fetch LinkedIn, Naukri, and ATS jobs
                  tailored exclusively to these tracks.
                </p>
              </div>
              <Badge variant="brand" className="font-mono tabular-nums">
                {favoriteFields.length} / 3 selected
              </Badge>
            </div>

            {favoriteFields.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 rounded-md border border-brand-200 bg-brand-50/40 p-3">
                {favoriteFields.map((field) => (
                  <span
                    key={field}
                    className="inline-flex items-center gap-1.5 rounded bg-brand-600 px-2.5 py-1 text-xs font-medium text-white"
                  >
                    <span>{field}</span>
                    <button
                      type="button"
                      onClick={() => toggleField(field)}
                      aria-label={`Remove ${field}`}
                      className="rounded p-0.5 hover:bg-white/20"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}

            <div className="flex flex-wrap gap-2">
              {POPULAR_FIELDS.map((field) => {
                const selected = favoriteFields.includes(field);
                return (
                  <button
                    key={field}
                    type="button"
                    onClick={() => toggleField(field)}
                    className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                      selected
                        ? 'border-brand-600 bg-brand-50 text-brand-800'
                        : 'border-line bg-surface text-ink-secondary hover:border-line-strong hover:text-ink'
                    }`}
                  >
                    {field}
                  </button>
                );
              })}
            </div>

            <form onSubmit={handleAddCustomField} className="flex gap-2">
              <Input
                type="text"
                value={customField}
                onChange={(e) => setCustomField(e.target.value)}
                placeholder="Or add a custom field (e.g. Embedded Systems, HR Tech, SAP)…"
                disabled={favoriteFields.length >= 3}
              />
              <Button
                type="submit"
                variant="outline"
                size="md"
                disabled={!customField.trim() || favoriteFields.length >= 3}
              >
                <Plus className="h-4 w-4" />
                <span>Add</span>
              </Button>
            </form>

            <div className="grid grid-cols-1 gap-4 border-t border-line pt-5 sm:grid-cols-2">
              <div>
                <Label htmlFor="exp-level">Experience Level</Label>
                <select
                  id="exp-level"
                  value={experienceLevel}
                  onChange={(e) =>
                    setExperienceLevel(
                      e.target.value as CareerPreferences['experienceLevel']
                    )
                  }
                  className="flex h-9 w-full rounded-md border border-line bg-surface px-3 text-sm text-ink shadow-card focus:border-brand-600 focus:outline-none"
                >
                  <option value="fresher">Fresher (0–1 yr)</option>
                  <option value="junior">Junior (1–3 yrs)</option>
                  <option value="mid">Mid-Level (3–6 yrs)</option>
                  <option value="senior">Senior (6+ yrs)</option>
                </select>
              </div>

              <div>
                <Label htmlFor="work-mode">Work Mode</Label>
                <select
                  id="work-mode"
                  value={workMode}
                  onChange={(e) =>
                    setWorkMode(e.target.value as CareerPreferences['workMode'])
                  }
                  className="flex h-9 w-full rounded-md border border-line bg-surface px-3 text-sm text-ink shadow-card focus:border-brand-600 focus:outline-none"
                >
                  <option value="any">Any (Remote / Hybrid / On-site)</option>
                  <option value="remote">Remote Only</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="on-site">On-site</option>
                </select>
              </div>
            </div>

            <div className="flex items-center justify-between pt-2">
              <Button variant="outline" size="sm" onClick={() => setStep(2)}>
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Back</span>
              </Button>
              <Button
                variant="primary"
                size="md"
                onClick={() => {
                  if (favoriteFields.length === 0) {
                    toast.error('Please pick at least 1 career field');
                    return;
                  }
                  setStep(4);
                }}
              >
                <span>Review &amp; Launch</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}

        {/* STEP 4: REVIEW & LAUNCH */}
        {step === 4 && (
          <div className="space-y-6">
            <div>
              <h2 className="text-base font-semibold text-ink">
                Ready to launch your JobOrbit workspace
              </h2>
              <p className="mt-1 text-xs text-ink-secondary">
                Discovery, matching, verification, and resume tailoring will focus
                strictly on your profile and selected fields.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-md border border-line bg-surface-subtle/50 p-4 space-y-1.5 text-xs">
                <div className="flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                  <User className="h-3.5 w-3.5" />
                  <span>Personal Profile</span>
                </div>
                <div className="text-sm font-semibold text-ink">{fullName}</div>
                {phone && <div className="text-ink-secondary">{phone}</div>}
                <div className="text-ink-secondary">
                  {preferredLocation || 'India / Remote'}
                </div>
                {resumeFileName && (
                  <div className="flex items-center gap-1 pt-1 text-emerald-700">
                    <FileText className="h-3.5 w-3.5" />
                    <span className="truncate">{resumeFileName}</span>
                  </div>
                )}
              </div>

              <div className="rounded-md border border-line bg-surface-subtle/50 p-4 space-y-2 text-xs">
                <div className="flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                  <Briefcase className="h-3.5 w-3.5" />
                  <span>Target Fields &amp; Level</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {favoriteFields.map((f) => (
                    <Badge key={f} variant="brand">
                      {f}
                    </Badge>
                  ))}
                </div>
                <div className="text-ink-secondary pt-1">
                  {EXPERIENCE_LABELS[experienceLevel]} ·{' '}
                  <span className="capitalize">{workMode}</span>
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between pt-2">
              <Button variant="outline" size="sm" onClick={() => setStep(3)}>
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Edit Fields</span>
              </Button>
              <Button
                variant="primary"
                size="md"
                onClick={handleFinish}
                disabled={saving}
              >
                <Sparkles className="h-4 w-4" />
                <span>{saving ? 'Personalizing…' : 'Launch My Workspace'}</span>
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
