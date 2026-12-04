'use client';

import React from 'react';
import Link from 'next/link';
import { SignIn } from '@clerk/nextjs';
import { ArrowLeft, CheckCircle2, ShieldCheck } from 'lucide-react';

export default function LoginPage() {
  return (
    <div className="flex min-h-full flex-col bg-canvas text-ink">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 shrink-0 border-b border-line bg-canvas/95 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link
            href="/"
            className="inline-flex items-center gap-2.5 text-sm font-medium text-ink-secondary hover:text-ink transition-colors"
          >
            <ArrowLeft className="h-4 w-4 shrink-0" />
            <img
              src="/joborbit-logo.png"
              alt="JobOrbit"
              className="h-6 w-auto"
            />
            <span className="font-semibold text-ink">JobOrbit</span>
          </Link>

          <div className="text-xs sm:text-sm text-ink-muted">
            <span className="hidden sm:inline">New to JobOrbit? </span>
            <Link
              href="/sign-up"
              className="font-medium text-brand-600 hover:text-brand-700 hover:underline"
            >
              Create account
            </Link>
          </div>
        </div>
      </header>

      {/* Split Auth Content */}
      <div className="mx-auto grid w-full max-w-5xl flex-1 grid-cols-1 items-center gap-10 px-4 py-8 sm:px-8 sm:py-12 lg:grid-cols-12">
        {/* Left Context Column */}
        <div className="hidden space-y-6 lg:col-span-5 lg:block">
          <div className="flex items-center gap-2.5">
            <img
              src="/joborbit-logo.png"
              alt="JobOrbit"
              className="h-8 w-auto"
            />
            <div>
              <div className="text-sm font-semibold text-ink">JobOrbit</div>
              <div className="font-mono text-[10px] uppercase tracking-wider text-ink-muted">
                Career Operations Workbench
              </div>
            </div>
          </div>

          <div className="space-y-2">
            <h1 className="text-2xl font-semibold tracking-tight text-ink">
              Sign in to your autonomous job pipeline.
            </h1>
            <p className="text-sm leading-relaxed text-ink-secondary">
              Review verified openings, approve tailored ATS resumes, and dispatch
              direct founder pitches from one place.
            </p>
          </div>

          <ul className="space-y-3 border-t border-line pt-5 text-xs text-ink-secondary">
            {[
              '5-check verification filters out closed and ghost listings',
              'Zero-fabrication ATS resume tailoring with PDF & DOCX export',
              'Human-in-the-loop approval gates before every submission',
            ].map((item, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-700" />
                <span>{item}</span>
              </li>
            ))}
          </ul>

          <div className="flex items-center gap-2 text-xs text-ink-muted">
            <ShieldCheck className="h-4 w-4 text-emerald-700" />
            <span>Protected by Clerk authentication</span>
          </div>
        </div>

        {/* Right Clerk SignIn Column */}
        <div className="flex flex-col items-center justify-center lg:col-span-7">
          <SignIn
            routing="hash"
            signUpUrl="/sign-up"
            forceRedirectUrl="/dashboard"
          />
        </div>
      </div>
    </div>
  );
}
