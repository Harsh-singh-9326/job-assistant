'use client';

import React from 'react';
import Link from 'next/link';
import { SignIn } from '@clerk/nextjs';
import { ArrowLeft, CheckCircle2, ShieldCheck } from 'lucide-react';

export default function LoginPage() {
  return (
    <div className="flex min-h-screen flex-col bg-canvas text-ink">
      {/* Top Bar */}
      <header className="flex h-16 items-center justify-between border-b border-line px-4 sm:px-8">
        <Link
          href="/"
          className="inline-flex items-center gap-2 text-xs font-medium text-ink-secondary hover:text-ink transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to AgentHunt</span>
        </Link>

        <div className="text-xs text-ink-muted">
          New here?{' '}
          <Link href="/sign-up" className="font-medium text-brand-600 hover:underline">
            Create an account
          </Link>
        </div>
      </header>

      {/* Split Auth Content */}
      <div className="mx-auto grid w-full max-w-5xl flex-1 grid-cols-1 items-center gap-10 px-4 py-10 sm:px-8 lg:grid-cols-12">
        {/* Left Context Column */}
        <div className="hidden space-y-6 lg:col-span-5 lg:block">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-md bg-sidebar font-mono text-xs font-semibold text-white">
              AH
            </div>
            <div>
              <div className="text-sm font-semibold text-ink">AgentHunt</div>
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
