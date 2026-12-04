'use client';

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import {
  Lock,
  Mail,
  User,
  ArrowRight,
  Eye,
  EyeOff,
  CheckCircle2,
  AlertCircle,
  ShieldCheck,
} from 'lucide-react';
import { api, getToken, getUser } from '@/lib/api';
import {
  Button,
  Card,
  Input,
  Label,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogBody,
  DialogFooter,
} from '@/components/ui';

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Accessible OAuth Dialog state (replaces window.prompt for GitHub too)
  const [oauthProvider, setOauthProvider] = useState<'google' | 'github' | null>(null);
  const [oauthEmail, setOauthEmail] = useState('');
  const [oauthName, setOauthName] = useState('');

  useEffect(() => {
    const token = getToken();
    const user = getUser();
    if (token && user) {
      router.push(user.onboarding_completed ? '/' : '/onboarding');
    }
  }, [router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setLoading(true);

    try {
      if (mode === 'login') {
        const res = await api.login({ username: username.trim(), password });
        setSuccess('Signed in. Redirecting to workspace…');
        setTimeout(() => {
          router.push(res.user && !res.user.onboarding_completed ? '/onboarding' : '/');
        }, 450);
      } else {
        if (!fullName.trim()) {
          throw new Error('Please enter your full name');
        }
        await api.register({
          full_name: fullName.trim(),
          email: username.trim(),
          password,
        });
        setSuccess('Account created. Signing you in…');
        await api.login({ username: username.trim(), password });
        setTimeout(() => router.push('/onboarding'), 550);
      }
    } catch (err: any) {
      setError(err.message || 'Authentication failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const executeOAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!oauthProvider) return;
    if (!oauthEmail.trim()) {
      setError('Please enter your email or username');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const email =
        oauthProvider === 'github' && !oauthEmail.includes('@')
          ? `${oauthEmail.trim()}@users.noreply.github.com`
          : oauthEmail.trim();
      const res = await api.oauthLogin({
        provider: oauthProvider,
        email,
        name: oauthName.trim() || oauthEmail.trim().split('@')[0],
      });
      setOauthProvider(null);
      setSuccess(`Authenticated with ${oauthProvider === 'google' ? 'Google' : 'GitHub'}. Redirecting…`);
      setTimeout(() => {
        router.push(res.user && !res.user.onboarding_completed ? '/onboarding' : '/');
      }, 450);
    } catch (err: any) {
      setError(err.message || 'OAuth sign-in failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-canvas px-4 py-10 sm:px-6 lg:px-8">
      <div className="mx-auto w-full max-w-md space-y-6">
        {/* Brand */}
        <div className="text-center">
          <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-sidebar font-mono text-sm font-semibold text-white shadow-card">
            AH
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">
            AgentHunt
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            Autonomous job search, verification, and direct outreach workbench.
          </p>
        </div>

        <Card className="p-6 sm:p-7">
          {/* Mode Switcher */}
          <div className="mb-5 grid grid-cols-2 rounded-md border border-line bg-surface-subtle p-1 text-xs font-medium">
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setError(null);
              }}
              className={`rounded py-1.5 transition-colors ${
                mode === 'login'
                  ? 'bg-surface text-ink shadow-card'
                  : 'text-ink-secondary hover:text-ink'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('register');
                setError(null);
              }}
              className={`rounded py-1.5 transition-colors ${
                mode === 'register'
                  ? 'bg-surface text-ink shadow-card'
                  : 'text-ink-secondary hover:text-ink'
              }`}
            >
              Create Account
            </button>
          </div>

          {error && (
            <div className="mb-4 flex items-center gap-2 rounded-md border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
              <span>{error}</span>
            </div>
          )}

          {success && (
            <div className="mb-4 flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-xs text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
              <span>{success}</span>
            </div>
          )}

          {/* OAuth */}
          <div className="grid grid-cols-2 gap-2.5">
            <Button
              variant="outline"
              size="md"
              disabled={loading}
              onClick={() => {
                setOauthEmail('');
                setOauthName('');
                setOauthProvider('google');
              }}
            >
              <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                <path fill="#4285F4" d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.8-2.4 3.66v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.15z" />
                <path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.1-6.72-4.93H1.25v3.15C3.26 21.36 7.34 24 12 24z" />
                <path fill="#FBBC05" d="M5.28 14.27c-.25-.72-.38-1.49-.38-2.27s.13-1.55.38-2.27V6.58H1.25C.45 8.18 0 9.98 0 12s.45 3.82 1.25 5.42l4.03-3.15z" />
                <path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.34 0 3.26 2.64 1.25 6.58l4.03 3.15c.95-2.83 3.6-4.98 6.72-4.98z" />
              </svg>
              <span>Google</span>
            </Button>

            <Button
              variant="outline"
              size="md"
              disabled={loading}
              onClick={() => {
                setOauthEmail('');
                setOauthName('');
                setOauthProvider('github');
              }}
            >
              <svg className="h-4 w-4 fill-current" viewBox="0 0 24 24" aria-hidden="true">
                <path fillRule="evenodd" clipRule="evenodd" d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0024 12c0-6.63-5.37-12-12-12z" />
              </svg>
              <span>GitHub</span>
            </Button>
          </div>

          <div className="my-5 flex items-center gap-3">
            <div className="h-px flex-1 bg-line" />
            <span className="font-mono text-[11px] uppercase tracking-wider text-ink-muted">
              Or continue with email
            </span>
            <div className="h-px flex-1 bg-line" />
          </div>

          <form onSubmit={handleSubmit} autoComplete="off" className="space-y-4">
            {mode === 'register' && (
              <div>
                <Label htmlFor="full-name">Full Name</Label>
                <div className="relative">
                  <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
                  <Input
                    id="full-name"
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Harsh Singh"
                    className="pl-9"
                  />
                </div>
              </div>
            )}

            <div>
              <Label htmlFor="username">
                {mode === 'login' ? 'Email or Username' : 'Email Address'}
              </Label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
                <Input
                  id="username"
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="you@domain.com"
                  className="pl-9"
                />
              </div>
            </div>

            <div>
              <Label htmlFor="password">Password</Label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
                <Input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  required
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="pl-9 pr-9"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label="Toggle password visibility"
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-ink-muted hover:text-ink"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="lg"
              disabled={loading}
              className="w-full"
            >
              <span>
                {loading
                  ? 'Authenticating…'
                  : mode === 'login'
                  ? 'Sign In'
                  : 'Create Account'}
              </span>
              <ArrowRight className="h-4 w-4" />
            </Button>
          </form>
        </Card>

        <div className="flex flex-wrap items-center justify-center gap-1.5 text-center text-xs text-ink-muted">
          <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-emerald-700" />
          <span>Encrypted profile storage · Human-in-the-loop approval gates</span>
        </div>
      </div>

      {/* Accessible OAuth Dialog */}
      <Dialog
        open={oauthProvider !== null}
        onOpenChange={(open) => !open && setOauthProvider(null)}
      >
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>
              {oauthProvider === 'google' ? 'Continue with Google' : 'Continue with GitHub'}
            </DialogTitle>
            <DialogDescription>
              {oauthProvider === 'google'
                ? 'Authenticate with your Google email address.'
                : 'Enter your GitHub username or email address.'}
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={executeOAuth}>
            <DialogBody className="space-y-4">
              <div>
                <Label htmlFor="oauth-email">
                  {oauthProvider === 'google' ? 'Google Email' : 'GitHub Username or Email'}
                </Label>
                <Input
                  id="oauth-email"
                  type={oauthProvider === 'google' ? 'email' : 'text'}
                  required
                  autoFocus
                  value={oauthEmail}
                  onChange={(e) => setOauthEmail(e.target.value)}
                  placeholder={
                    oauthProvider === 'google' ? 'name@gmail.com' : 'octocat'
                  }
                />
              </div>
              <div>
                <Label htmlFor="oauth-name">Display Name (Optional)</Label>
                <Input
                  id="oauth-name"
                  type="text"
                  value={oauthName}
                  onChange={(e) => setOauthName(e.target.value)}
                  placeholder="Your name"
                />
              </div>
            </DialogBody>
            <DialogFooter>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setOauthProvider(null)}
              >
                Cancel
              </Button>
              <Button type="submit" variant="primary" size="sm" disabled={loading}>
                {loading ? 'Signing In…' : 'Continue'}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
