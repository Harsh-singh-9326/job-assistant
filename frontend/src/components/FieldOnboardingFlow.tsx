'use client';

import React, { useState, useRef } from 'react';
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
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import {
  CareerPreferences,
  POPULAR_FIELDS,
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
  const initialFields =
    existing.favoriteFields.length > 0
      ? existing.favoriteFields
      : Array.isArray(initialProfile?.target_roles)
      ? initialProfile.target_roles.slice(0, 3)
      : [];

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [favoriteFields, setFavoriteFields] = useState<string[]>(initialFields);
  const [customField, setCustomField] = useState('');
  const [experienceLevel, setExperienceLevel] =
    useState<CareerPreferences['experienceLevel']>(existing.experienceLevel);
  const [workMode, setWorkMode] = useState<CareerPreferences['workMode']>(
    existing.workMode
  );
  const [preferredLocation, setPreferredLocation] = useState(
    existing.preferredLocation || initialProfile?.location || 'India / Remote'
  );
  const [resumeFileName, setResumeFileName] = useState<string | undefined>(
    existing.resumeFileName
  );
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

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
      const suggestedRoles: string[] = res?.extracted_data?.target_roles || [];
      if (suggestedRoles.length > 0 && favoriteFields.length === 0) {
        setFavoriteFields(suggestedRoles.slice(0, 3));
      }
      toast.success('Resume parsed successfully', {
        description: `Extracted profile details from ${file.name}.`,
      });
    } catch {
      toast.success(`Resume attached (${file.name})`, {
        description: 'You can fine-tune your fields below.',
      });
    } finally {
      setUploading(false);
    }
  };

  const handleFinish = async () => {
    if (favoriteFields.length === 0) {
      toast.error('Select at least 1 favorite career field');
      setStep(2);
      return;
    }

    const finalPrefs: CareerPreferences = {
      favoriteFields: favoriteFields.slice(0, 3),
      experienceLevel,
      workMode,
      preferredLocation: preferredLocation.trim() || 'India / Remote',
      resumeFileName,
      onboardingCompleted: true,
    };

    try {
      setSaving(true);
      saveCareerPreferences(finalPrefs);
      // Sync with backend profile if available
      await api
        .updateProfile({
          target_roles: finalPrefs.favoriteFields,
          location: finalPrefs.preferredLocation,
          headline: `${finalPrefs.favoriteFields[0]} · ${EXPERIENCE_LABELS[finalPrefs.experienceLevel]}`,
          onboarding_completed: true,
        })
        .catch(() => null);

      toast.success('Workspace personalized for your fields', {
        description: finalPrefs.favoriteFields.join(' · '),
      });
      onComplete(finalPrefs);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6 sm:py-12">
      {/* Header */}
      <div className="mb-8 space-y-2 text-center">
        <div className="inline-flex items-center gap-2">
          <img src="/joborbit-logo.png" alt="JobOrbit" className="h-7 w-auto" />
          <span className="text-base font-semibold tracking-tight text-ink">
            JobOrbit Setup
          </span>
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
          Tailor JobOrbit to your career track
        </h1>
        <p className="mx-auto max-w-lg text-sm text-ink-secondary">
          Upload your resume and choose up to 3 favorite fields. Your Command Center,
          Job Stream, and Verification filters will adapt automatically.
        </p>
      </div>

      {/* Stepper */}
      <div className="mb-6 grid grid-cols-3 gap-2 text-xs">
        {[
          { n: 1 as const, label: '1. Resume' },
          { n: 2 as const, label: '2. Career Fields (Max 3)' },
          { n: 3 as const, label: '3. Launch' },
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
                Upload your base resume
              </h2>
              <p className="mt-1 text-xs text-ink-secondary">
                JobOrbit extracts your real skills, experience, and suggested roles
                without fabricating anything. You can also skip and pick fields manually.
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
                <span>Continue to Fields</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}

        {/* STEP 2: FAVORITE FIELDS (MAX 3) & BASICS */}
        {step === 2 && (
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

            {/* Selected Pills */}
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
                      className="rounded hover:bg-white/20 p-0.5"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}

            {/* Popular Field Chips */}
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

            {/* Custom Field Input */}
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

            {/* Basic Questions: Experience, Work Mode, Location */}
            <div className="grid grid-cols-1 gap-4 border-t border-line pt-5 sm:grid-cols-3">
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

              <div>
                <Label htmlFor="pref-loc">Preferred Location</Label>
                <Input
                  id="pref-loc"
                  type="text"
                  value={preferredLocation}
                  onChange={(e) => setPreferredLocation(e.target.value)}
                  placeholder="India / Remote, Bengaluru…"
                />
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
                  if (favoriteFields.length === 0) {
                    toast.error('Please pick at least 1 career field');
                    return;
                  }
                  setStep(3);
                }}
              >
                <span>Review Setup</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}

        {/* STEP 3: REVIEW & LAUNCH */}
        {step === 3 && (
          <div className="space-y-6">
            <div>
              <h2 className="text-base font-semibold text-ink">
                Your personalized JobOrbit workspace is ready
              </h2>
              <p className="mt-1 text-xs text-ink-secondary">
                Discovery, matching, verification, and resume tailoring will focus
                strictly on your selected career tracks.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-md border border-line bg-surface-subtle/50 p-4 space-y-2">
                <div className="flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                  <Briefcase className="h-3.5 w-3.5" />
                  <span>Target Fields</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {favoriteFields.map((f) => (
                    <Badge key={f} variant="brand">
                      {f}
                    </Badge>
                  ))}
                </div>
              </div>

              <div className="rounded-md border border-line bg-surface-subtle/50 p-4 space-y-1.5 text-xs">
                <div className="flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                  <MapPin className="h-3.5 w-3.5" />
                  <span>Preferences</span>
                </div>
                <div className="text-ink font-medium">
                  {EXPERIENCE_LABELS[experienceLevel]} ·{' '}
                  <span className="capitalize">{workMode}</span>
                </div>
                <div className="text-ink-secondary">{preferredLocation}</div>
                {resumeFileName && (
                  <div className="flex items-center gap-1 pt-1 text-emerald-700">
                    <FileText className="h-3.5 w-3.5" />
                    <span className="truncate">{resumeFileName}</span>
                  </div>
                )}
              </div>
            </div>

            <div className="flex items-center justify-between pt-2">
              <Button variant="outline" size="sm" onClick={() => setStep(2)}>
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
