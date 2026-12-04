'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Show } from '@clerk/nextjs';
import { isAuthenticated } from '@/lib/api';

const HAS_CLERK = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);

function AuthShow({
  when,
  children,
}: {
  when: 'signed-in' | 'signed-out';
  children: React.ReactNode;
}) {
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    setSignedIn(isAuthenticated());
  }, []);

  if (HAS_CLERK) {
    return <Show when={when}>{children}</Show>;
  }
  if (when === 'signed-in' && signedIn) return <>{children}</>;
  if (when === 'signed-out' && !signedIn) return <>{children}</>;
  return null;
}
import {
  ArrowRight,
  ShieldCheck,
  Clock,
  FileText,
  Rocket,
  Search,
  Bot,
  CheckCircle2,
  Linkedin,
  Mail,
  SlidersHorizontal,
  Layers,
} from 'lucide-react';
import { Badge, Button, Card, FadeIn } from '@/components/ui';

const TIME_COMPARISON = [
  {
    task: 'Scanning LinkedIn, Indeed, Naukri & ATS boards',
    manual: '4.5 hrs / wk',
    automated: '0 min (24/7 schedule)',
    saved: '4.5 hrs',
  },
  {
    task: 'Checking dead links, ghost jobs & experience fit',
    manual: '2.5 hrs / wk',
    automated: 'Instant (5-check engine)',
    saved: '2.5 hrs',
  },
  {
    task: 'Tailoring ATS resumes & cover letters per JD',
    manual: '4.0 hrs / wk',
    automated: '15 min (review & export)',
    saved: '3.75 hrs',
  },
  {
    task: 'Finding founder/recruiter emails & cold pitching',
    manual: '3.5 hrs / wk',
    automated: '30 min (approve & send)',
    saved: '3.0 hrs',
  },
];

const FEATURES = [
  {
    icon: ShieldCheck,
    tag: 'Verification',
    title: '5-Check Job Existence Engine',
    desc: 'Validates live ATS boards (Greenhouse, Lever, Ashby), tests destination URLs, checks email DNS MX records, and filters out closed, expired, or promotional posts before you ever see them.',
  },
  {
    icon: Search,
    tag: 'Discovery',
    title: 'Multi-Source & 1-Hour LinkedIn Stream',
    desc: 'Runs automated AM / PM / EVE cycles across job portals and captures fresh LinkedIn recruiter hiring posts published in the last 60 minutes with SHA-256 deduplication.',
  },
  {
    icon: FileText,
    tag: 'ATS Studio',
    title: 'Zero-Hallucination Resume Tailoring',
    desc: 'Scores your base resume against each JD (85% threshold rule), sharpens verified bullets with role keywords, and exports clean single-column PDF & DOCX files without fabricating experience.',
  },
  {
    icon: Rocket,
    tag: 'Backdoor Mode',
    title: 'Startup Founder Intelligence & SMTP',
    desc: 'Identifies funded Seed and Series A/B founders and CTOs, drafts tailored pitches with clean-named 1-page PDFs, and dispatches directly from your verified SMTP inbox.',
  },
  {
    icon: SlidersHorizontal,
    tag: 'Governance',
    title: 'Human-in-the-Loop Approval Gates',
    desc: 'Prepares screening answers from your verified memory bank and pauses on salary commitments, visa questions, or legal declarations so nothing goes out without your sign-off.',
  },
  {
    icon: Bot,
    tag: 'Mobile',
    title: 'Private Telegram Bot Companion',
    desc: 'Forward any LinkedIn URL or hiring post to your linked Telegram bot from your phone to run an instant ATS check, tailor your CV, and receive inbox confirmation reports.',
  },
];

const USE_CASES = [
  {
    index: '01',
    audience: 'Engineers, Designers, Analysts & PMs',
    title: 'Stop wasting weekends on expired listings',
    summary:
      'Pick up to 3 favorite career fields, your experience level, and preferred locations once. JobOrbit continuously crawls LinkedIn, Naukri, and ATS boards, scores every opening 0–100 against your real resume, and queues only verified, active roles for rapid swipe triage.',
    outcomes: [
      'Automatic Greenhouse, Lever & Ashby verification',
      'Instant 0–100 compatibility scoring & swipe triage',
      '1-click tailored PDF & DOCX generation',
    ],
  },
  {
    index: '02',
    audience: 'High-Intent Startup Applicants',
    title: 'Bypass crowded portals with direct founder pitches',
    summary:
      'Instead of waiting in a 1,000-applicant queue, use Backdoor Mode to surface funded startups matching your infrastructure skills, preview a company-specific 1-page resume, and send a crisp cold email straight to the CTO or founder.',
    outcomes: [
      'Verified founder & CTO direct email discovery',
      'Clean PDF attachment naming with zero hash artifacts',
      'Authenticated Gmail/SMTP dispatch & follow-up reminders',
    ],
  },
  {
    index: '03',
    audience: 'Busy Engineers Job-Hunting on the Move',
    title: 'Apply from a single Telegram message',
    summary:
      'Spot a recruiter hiring post on your phone? Forward the link to your isolated Telegram assistant. It checks MX deliverability, evaluates ATS alignment, and delivers a confirmation summary to your inbox.',
    outcomes: [
      'Strict per-account multi-tenant Telegram isolation',
      'Automatic 85% ATS threshold check per shared link',
      'Full pipeline sync back to your web Command Center',
    ],
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-canvas text-ink">
      {/* Top Navigation */}
      <header className="sticky top-0 z-40 border-b border-line bg-canvas/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center gap-2.5">
            <img
              src="/joborbit-logo.png"
              alt="JobOrbit"
              className="h-7 w-auto"
            />
            <div className="leading-tight">
              <span className="block text-sm font-semibold tracking-tight text-ink">
                JobOrbit
              </span>
              <span className="block font-mono text-[10px] uppercase tracking-wider text-ink-muted">
                Career Operations
              </span>
            </div>
          </Link>

          <nav
            aria-label="Primary"
            className="hidden items-center gap-7 text-sm font-medium text-ink-secondary md:flex"
          >
            <a href="#time-saved" className="hover:text-ink transition-colors">
              Time Saved
            </a>
            <a href="#features" className="hover:text-ink transition-colors">
              Features
            </a>
            <a href="#use-cases" className="hover:text-ink transition-colors">
              Use Cases
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <AuthShow when="signed-out">
              <Link
                href="/login"
                className="inline-flex h-9 items-center rounded-md px-3.5 text-sm font-medium text-ink-secondary hover:bg-surface-subtle hover:text-ink transition-colors"
              >
                Sign In
              </Link>
              <Link
                href="/sign-up"
                className="inline-flex h-9 items-center gap-1.5 rounded-md bg-brand-600 px-3.5 text-sm font-medium text-white shadow-card hover:bg-brand-700 transition-colors"
              >
                <span>Get Started</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </AuthShow>
            <AuthShow when="signed-in">
              <Link
                href="/dashboard"
                className="inline-flex h-9 items-center gap-1.5 rounded-md bg-sidebar px-4 text-sm font-medium text-white shadow-card hover:bg-neutral-800 transition-colors"
              >
                <span>Open Workbench</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </AuthShow>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="border-b border-line">
        <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-12 px-4 py-16 sm:px-6 sm:py-24 lg:grid-cols-12 lg:px-8">
          <FadeIn className="space-y-6 lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-md border border-line bg-surface px-3 py-1 text-xs font-medium text-ink-secondary shadow-card">
              <span className="h-2 w-2 rounded-full bg-emerald-600" />
              <span>Autonomous Discovery · 5-Check Verification · Direct Outreach</span>
            </div>

            <h1 className="text-3xl font-semibold tracking-tight text-ink sm:text-5xl sm:leading-[1.1]">
              Reclaim 13+ hours a week from manual job hunting.
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-ink-secondary sm:text-lg">
              JobOrbit turns a scattered, repetitive job search into a calm
              operations workbench — discovering active roles, verifying real ATS
              openings, tailoring honest resumes, and pitching founders directly
              under your approval.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <AuthShow when="signed-out">
                <Link
                  href="/sign-up"
                  className="inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-medium text-white shadow-card hover:bg-brand-700 transition-colors"
                >
                  <span>Create Free Account</span>
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/login"
                  className="inline-flex h-11 items-center gap-2 rounded-md border border-line bg-surface px-5 text-sm font-medium text-ink shadow-card hover:bg-surface-subtle transition-colors"
                >
                  <span>Sign In</span>
                </Link>
              </AuthShow>
              <AuthShow when="signed-in">
                <Link
                  href="/dashboard"
                  className="inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-medium text-white shadow-card hover:bg-brand-700 transition-colors"
                >
                  <span>Go to Command Center</span>
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </AuthShow>
            </div>

            <div className="grid grid-cols-3 gap-3 sm:gap-4 border-t border-line pt-6 sm:max-w-lg">
              <div>
                <div className="font-mono text-xl sm:text-2xl font-semibold text-ink tabular-nums">
                  95%
                </div>
                <div className="text-[11px] sm:text-xs text-ink-muted">Less manual busywork</div>
              </div>
              <div>
                <div className="font-mono text-xl sm:text-2xl font-semibold text-ink tabular-nums">
                  5-Check
                </div>
                <div className="text-[11px] sm:text-xs text-ink-muted">Ghost-job verification</div>
              </div>
              <div>
                <div className="font-mono text-xl sm:text-2xl font-semibold text-ink tabular-nums">
                  0%
                </div>
                <div className="text-[11px] sm:text-xs text-ink-muted">Resume fabrication</div>
              </div>
            </div>
          </FadeIn>

          {/* Editorial Workbench Preview Card */}
          <FadeIn delay={0.08} className="lg:col-span-5">
            <Card className="overflow-hidden border-line-strong shadow-card-hover">
              <div className="flex items-center justify-between border-b border-line bg-sidebar px-4 py-3 text-xs text-neutral-300">
                <div className="flex items-center gap-2">
                  <span className="h-2 w-2 rounded-full bg-emerald-500" />
                  <span className="font-mono font-medium text-white">
                    Live Autonomous Cycle
                  </span>
                </div>
                <span className="font-mono text-[11px] text-neutral-400">
                  09:00 · 14:00 · 18:00
                </span>
              </div>

              <div className="divide-y divide-line bg-surface p-5 space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="text-sm font-semibold text-ink">
                      Cloud &amp; DevOps Engineer
                    </div>
                    <div className="mt-0.5 text-xs text-ink-muted">
                      KubeScale Cloud · Bengaluru / Remote
                    </div>
                  </div>
                  <Badge variant="success" className="font-mono tabular-nums">
                    94% Fit
                  </Badge>
                </div>

                <div className="pt-4 space-y-2 text-xs">
                  <div className="font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                    5-Check Verification
                  </div>
                  {[
                    'Official ATS listing active (Greenhouse)',
                    'Destination URL returned HTTP 200',
                    'Founder email MX verified (kubescale.io)',
                  ].map((line, i) => (
                    <div
                      key={i}
                      className="flex items-center gap-2 text-ink-secondary"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-700" />
                      <span>{line}</span>
                    </div>
                  ))}
                </div>

                <div className="pt-4 space-y-2 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-ink">
                      ATS Resume Alignment
                    </span>
                    <span className="font-mono font-semibold text-brand-600 tabular-nums">
                      92 / 100
                    </span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-muted">
                    <div className="h-full w-[92%] rounded-full bg-brand-600" />
                  </div>
                  <div className="flex items-center justify-between pt-1 text-[11px] text-ink-muted">
                    <span>Approval Gate: Ready for 1-click submit</span>
                    <span className="font-mono text-emerald-700">Verified</span>
                  </div>
                </div>
              </div>
            </Card>
          </FadeIn>
        </div>
      </section>

      {/* How It Saves Time Section */}
      <section id="time-saved" className="border-b border-line bg-surface">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div className="max-w-2xl space-y-2">
              <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-brand-600">
                Time Saved
              </div>
              <h2 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
                14.5 hours of repetitive work compressed into 45 minutes.
              </h2>
              <p className="text-sm text-ink-secondary">
                You spend your energy interviewing and making final decisions —
                not refreshing job boards, rewriting bullet points, or guessing
                whether a link is expired.
              </p>
            </div>

            <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 px-4 py-3 text-right">
              <div className="font-mono text-xs uppercase tracking-wider text-emerald-800">
                Weekly Time Saved
              </div>
              <div className="font-mono text-2xl font-semibold text-emerald-900 tabular-nums">
                13.75 hrs / week
              </div>
            </div>
          </div>

          <div className="mt-8 overflow-x-auto rounded-lg border border-line bg-surface shadow-card">
            <table className="w-full min-w-[640px] border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-line bg-surface-subtle/70 font-mono text-[11px] uppercase tracking-wider text-ink-muted">
                  <th className="px-5 py-3.5 font-medium">Job Search Workflow</th>
                  <th className="px-5 py-3.5 font-medium">Manual Process</th>
                  <th className="px-5 py-3.5 font-medium">With JobOrbit</th>
                  <th className="px-5 py-3.5 text-right font-medium">Saved</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line text-xs sm:text-sm">
                {TIME_COMPARISON.map((row, idx) => (
                  <tr key={idx} className="hover:bg-surface-subtle/40 transition-colors">
                    <td className="px-5 py-4 font-medium text-ink">{row.task}</td>
                    <td className="px-5 py-4 font-mono text-ink-muted tabular-nums">
                      {row.manual}
                    </td>
                    <td className="px-5 py-4 font-medium text-brand-700">
                      {row.automated}
                    </td>
                    <td className="px-5 py-4 text-right font-mono font-semibold text-emerald-700 tabular-nums">
                      +{row.saved}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Core Features Section */}
      <section id="features" className="border-b border-line">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <div className="max-w-2xl space-y-2">
            <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-brand-600">
              Platform Capabilities
            </div>
            <h2 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
              Built like an engineering workbench, not a generic job board.
            </h2>
            <p className="text-sm text-ink-secondary">
              Every module is designed to eliminate noise, protect your reputation
              from hallucinated claims, and keep you in control of every submission.
            </p>
          </div>

          <div className="mt-10 grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feat, idx) => {
              const Icon = feat.icon;
              return (
                <Card
                  key={idx}
                  className="flex flex-col justify-between p-6 transition-all hover:border-line-strong hover:shadow-card-hover"
                >
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="flex h-9 w-9 items-center justify-center rounded-md border border-line bg-surface-subtle text-ink">
                        <Icon className="h-4 w-4 text-brand-600" />
                      </div>
                      <Badge variant="outline" className="font-mono text-[10px]">
                        {feat.tag}
                      </Badge>
                    </div>
                    <h3 className="text-base font-semibold tracking-tight text-ink">
                      {feat.title}
                    </h3>
                    <p className="text-xs leading-relaxed text-ink-secondary">
                      {feat.desc}
                    </p>
                  </div>
                </Card>
              );
            })}
          </div>
        </div>
      </section>

      {/* Real-World Use Cases Section */}
      <section id="use-cases" className="border-b border-line bg-surface">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <div className="max-w-2xl space-y-2">
            <div className="font-mono text-[11px] font-medium uppercase tracking-wider text-brand-600">
              Use Cases
            </div>
            <h2 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
              How candidates run their search end-to-end.
            </h2>
          </div>

          <div className="mt-10 grid grid-cols-1 gap-6 lg:grid-cols-3">
            {USE_CASES.map((uc) => (
              <Card key={uc.index} className="flex flex-col justify-between p-6">
                <div className="space-y-3">
                  <div className="flex items-center justify-between border-b border-line pb-3">
                    <span className="font-mono text-xs font-semibold text-brand-600">
                      CASE {uc.index}
                    </span>
                    <span className="text-xs font-medium text-ink-muted">
                      {uc.audience}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold tracking-tight text-ink">
                    {uc.title}
                  </h3>
                  <p className="text-xs leading-relaxed text-ink-secondary">
                    {uc.summary}
                  </p>
                </div>

                <ul className="mt-5 space-y-2 border-t border-line pt-4 text-xs text-ink-secondary">
                  {uc.outcomes.map((out, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-700" />
                      <span>{out}</span>
                    </li>
                  ))}
                </ul>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Closing CTA */}
      <section className="bg-sidebar text-white">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 px-4 py-16 sm:px-6 md:flex-row md:items-center lg:px-8">
          <div className="max-w-xl space-y-2">
            <div className="font-mono text-[11px] uppercase tracking-wider text-neutral-400">
              Ready to launch
            </div>
            <h2 className="text-2xl font-semibold tracking-tight text-white sm:text-3xl">
              Start your autonomous job search in under two minutes.
            </h2>
            <p className="text-sm text-neutral-400">
              Sign up with Clerk, upload your base resume once, and let JobOrbit
              discover, verify, and prepare high-fit opportunities around the clock.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <AuthShow when="signed-out">
              <Link
                href="/sign-up"
                className="inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-medium text-white hover:bg-brand-500 transition-colors"
              >
                <span>Get Started Free</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/login"
                className="inline-flex h-11 items-center rounded-md border border-sidebar-border bg-sidebar-surface px-5 text-sm font-medium text-neutral-200 hover:bg-neutral-800 transition-colors"
              >
                Sign In
              </Link>
            </AuthShow>
            <AuthShow when="signed-in">
              <Link
                href="/dashboard"
                className="inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-medium text-white hover:bg-brand-500 transition-colors"
              >
                <span>Open Command Center</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            </AuthShow>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-line bg-canvas">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 py-6 text-xs text-ink-muted sm:flex-row sm:px-6 lg:px-8">
          <div className="flex items-center gap-2">
            <span className="font-semibold text-ink">JobOrbit</span>
            <span>·</span>
            <span>Autonomous Job Search &amp; Direct Outreach Workbench</span>
          </div>
          <div className="flex items-center gap-4">
            <Link href="/login" className="hover:text-ink transition-colors">
              Sign In
            </Link>
            <Link href="/sign-up" className="hover:text-ink transition-colors">
              Sign Up
            </Link>
            <Link href="/dashboard" className="hover:text-ink transition-colors">
              Workbench
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
