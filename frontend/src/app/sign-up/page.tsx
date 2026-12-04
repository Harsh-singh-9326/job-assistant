'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { SignUp } from '@clerk/nextjs';
import { ArrowLeft, CheckCircle2, ShieldCheck, Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import { Button, Card, Input, Label } from '@/components/ui';

const HAS_CLERK = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);

function LocalSignUpForm() {
  const router = useRouter();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fullName.trim() || !email.trim() || password.length < 6) {
      toast.error('Please enter your full name, valid email, and a password (6+ characters)');
      return;
    }
    setLoading(true);
    try {
      await api.register({ full_name: fullName.trim(), email: email.trim(), password });
      await api.login({ username: email.trim(), password });
      toast.success('Account created');
      router.push('/onboarding');
    } catch (err: any) {
      toast.error('Registration failed', { description: err.message });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card className="w-full max-w-md p-6 sm:p-8 space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-ink">Create Account</h2>
        <p className="mt-1 text-xs text-ink-muted">
          Set up your private JobOrbit account in seconds.
        </p>
      </div>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="signup-name">Full Name</Label>
          <Input
            id="signup-name"
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Alex Sharma"
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="signup-email">Email Address</Label>
          <Input
            id="signup-email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="signup-password">Password</Label>
          <Input
            id="signup-password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Create password"
            required
          />
        </div>
        <Button type="submit" variant="primary" className="w-full" disabled={loading}>
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          <span>{loading ? 'Creating account...' : 'Create Account & Continue'}</span>
        </Button>
      </form>
    </Card>
  );
}

export default function SignUpPage() {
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
            <span className="hidden sm:inline">Already have an account? </span>
            <Link
              href="/login"
              className="font-medium text-brand-600 hover:text-brand-700 hover:underline"
            >
              Sign in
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
              Save 13+ hours every week on your job search.
            </h1>
            <p className="text-sm leading-relaxed text-ink-secondary">
              Create your account, upload your resume once, and let the autonomous
              engine surface verified, high-fit opportunities.
            </p>
          </div>

          <ul className="space-y-3 border-t border-line pt-5 text-xs text-ink-secondary">
            {[
              'Automated AM / PM / EVE job & LinkedIn recruiter discovery',
              'Backdoor Mode for direct Seed & Series A/B founder outreach',
              'Private Telegram companion bot synced to your workspace',
            ].map((item, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-700" />
                <span>{item}</span>
              </li>
            ))}
          </ul>

          <div className="flex items-center gap-2 text-xs text-ink-muted">
            <ShieldCheck className="h-4 w-4 text-emerald-700" />
            <span>Encrypted profile storage · Powered by Clerk</span>
          </div>
        </div>

        {/* Right SignUp Column */}
        <div className="flex flex-col items-center justify-center lg:col-span-7">
          {HAS_CLERK ? (
            <SignUp
              routing="hash"
              signInUrl="/login"
              forceRedirectUrl="/onboarding"
            />
          ) : (
            <LocalSignUpForm />
          )}
        </div>
      </div>
    </div>
  );
}
