'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  LayoutDashboard,
  FileText,
  Search,
  Sparkles,
  FileCheck2,
  Send,
  Users,
  Mail,
  Linkedin,
  CalendarClock,
  BarChart3,
  Plug,
  Settings,
  Bot,
  Play,
  ShieldCheck,
  Menu,
  X,
  LogOut,
  LogIn,
  FileSpreadsheet,
  Link2,
} from 'lucide-react';
import { toast } from 'sonner';
import { useUser, useClerk } from '@clerk/nextjs';
import { api, getUser, logout } from '@/lib/api';
import { cn } from '@/lib/utils';

const HAS_CLERK = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);

interface NavGroup {
  label: string;
  items: {
    label: string;
    href: string;
    icon: React.ComponentType<{ className?: string }>;
  }[];
}

const navGroups: NavGroup[] = [
  {
    label: 'Overview',
    items: [
      { label: 'Command Center', href: '/dashboard', icon: LayoutDashboard },
      { label: 'Analytics', href: '/analytics', icon: BarChart3 },
    ],
  },
  {
    label: 'Discovery & Pipeline',
    items: [
      { label: 'Job Stream', href: '/discovery', icon: Search },
      { label: 'Recommended', href: '/recommended', icon: Sparkles },
      { label: 'Verification', href: '/verification', icon: FileCheck2 },
      { label: 'Career Link Apply', href: '/career-apply', icon: Link2 },
      { label: 'Applications', href: '/applications', icon: Send },
      { label: 'Follow-ups', href: '/follow-ups', icon: CalendarClock },
    ],
  },
  {
    label: 'Outreach',
    items: [
      { label: 'Founders & Recruiters', href: '/recruiters', icon: Users },
      { label: 'LinkedIn Posts', href: '/linkedin-outreach', icon: Linkedin },
      { label: 'Email Outreach', href: '/email-outreach', icon: Mail },
    ],
  },
  {
    label: 'Workspace & System',
    items: [
      { label: 'Profile & Resume', href: '/resume', icon: FileText },
      { label: 'ATS Builder', href: '/ats-builder', icon: FileSpreadsheet },
      { label: 'SMTP & Verify', href: '/smtp', icon: ShieldCheck },
      { label: 'Telegram Bot', href: '/telegram', icon: Bot },
      { label: 'Integrations', href: '/integrations', icon: Plug },
      { label: 'Settings', href: '/settings', icon: Settings },
    ],
  },
];

const mobileBottomNavItems = [
  { label: 'Home', href: '/dashboard', icon: LayoutDashboard },
  { label: 'Jobs', href: '/discovery', icon: Search },
  { label: 'Verify', href: '/verification', icon: FileCheck2 },
  { label: 'Apps', href: '/applications', icon: Send },
  { label: 'Resume', href: '/resume', icon: FileText },
];

export default function Navigation() {
  if (HAS_CLERK) {
    return <NavigationWithClerk />;
  }
  return <NavigationLocal />;
}

function NavigationWithClerk() {
  const { user: clerkUser, isSignedIn } = useUser();
  const { signOut } = useClerk();

  const currentUser =
    isSignedIn && clerkUser
      ? {
          full_name: clerkUser.fullName || clerkUser.firstName || clerkUser.username || 'Account',
          email: clerkUser.primaryEmailAddress?.emailAddress || '',
        }
      : null;

  const handleSignOut = async () => {
    try {
      await signOut({ redirectUrl: '/' });
    } catch {
      logout();
    }
  };

  return <NavigationView currentUser={currentUser} onSignOut={handleSignOut} />;
}

function NavigationLocal() {
  const pathname = usePathname();
  const [currentUser, setCurrentUser] = useState<{ full_name: string; email: string } | null>(null);

  useEffect(() => {
    const u = getUser();
    setCurrentUser(u ? { full_name: u.full_name || 'Account', email: u.email || '' } : null);
  }, [pathname]);

  return <NavigationView currentUser={currentUser} onSignOut={async () => logout()} />;
}

function NavigationView({
  currentUser,
  onSignOut,
}: {
  currentUser: { full_name: string; email: string } | null;
  onSignOut: () => Promise<void>;
}) {
  const pathname = usePathname();
  const [triggering, setTriggering] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const isPublicChromePage =
    pathname === '/' ||
    pathname.startsWith('/welcome') ||
    pathname.startsWith('/login') ||
    pathname.startsWith('/sign-in') ||
    pathname.startsWith('/sign-up');

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [pathname]);

  useEffect(() => {
    document.body.style.overflow = mobileMenuOpen ? 'hidden' : '';
    return () => {
      document.body.style.overflow = '';
    };
  }, [mobileMenuOpen]);

  useEffect(() => {
    if (!mobileMenuOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMobileMenuOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileMenuOpen]);

  if (isPublicChromePage) {
    return null;
  }

  const handleSignOut = onSignOut;

  const handleTriggerCycle = async (cycle: 'morning' | 'afternoon' | 'evening') => {
    try {
      setTriggering(cycle);
      await api.triggerSchedulerCycle(cycle);
      toast.success(`Triggered ${cycle} autonomous cycle`, {
        description: 'The scheduler is running discovery and outreach in the background.',
      });
    } catch (e: any) {
      toast.error(`Failed to trigger ${cycle} cycle`, {
        description: e.message,
      });
    } finally {
      setTriggering(null);
    }
  };

  const renderAgentStatus = () => (
    <div className="rounded-md border border-sidebar-border bg-sidebar-surface p-2.5">
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-emerald-500" />
          <span className="text-xs font-medium text-neutral-200">Scheduler</span>
        </div>
        <span className="font-mono text-[10px] uppercase tracking-wider text-sidebar-muted">
          24/7
        </span>
      </div>

      <div className="grid grid-cols-3 gap-1">
        {(
          [
            { key: 'morning', label: 'AM', title: '09:00 Discovery & Matching' },
            { key: 'afternoon', label: 'PM', title: '14:00 ATS & Outreach Prep' },
            { key: 'evening', label: 'EVE', title: '18:00 Audit & Follow-ups' },
          ] as const
        ).map((c) => (
          <button
            key={c.key}
            type="button"
            onClick={() => handleTriggerCycle(c.key)}
            disabled={triggering === c.key}
            title={c.title}
            className="flex items-center justify-center gap-1 rounded border border-sidebar-border bg-sidebar px-1.5 py-1 font-mono text-[11px] font-medium text-neutral-300 transition-colors hover:border-neutral-600 hover:bg-neutral-800 hover:text-white disabled:opacity-50"
          >
            <Play className="h-2.5 w-2.5" />
            {c.label}
          </button>
        ))}
      </div>
    </div>
  );

  const renderNavLinks = () => (
    <nav className="flex-1 overflow-y-auto px-3 py-2.5 pb-5 space-y-3.5" aria-label="Main Navigation">
      {navGroups.map((group) => (
        <div key={group.label}>
          <div className="mb-1 px-2.5 font-mono text-[10px] font-medium uppercase tracking-wider text-sidebar-muted">
            {group.label}
          </div>
          <ul className="space-y-0.5">
            {group.items.map((item) => {
              const Icon = item.icon;
              const isActive =
                item.href === '/'
                  ? pathname === '/'
                  : pathname === item.href || pathname.startsWith(`${item.href}/`);
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    className={cn(
                      'flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] font-medium transition-colors',
                      isActive
                        ? 'bg-white/10 text-white'
                        : 'text-neutral-400 hover:bg-white/[0.05] hover:text-neutral-100'
                    )}
                  >
                    <Icon
                      className={cn(
                        'h-4 w-4 shrink-0',
                        isActive ? 'text-white' : 'text-neutral-500'
                      )}
                    />
                    <span className="truncate">{item.label}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );

  const renderUserBadge = () => {
    if (currentUser) {
      return (
        <div className="flex items-center justify-between gap-2 border-t border-sidebar-border px-3 py-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-sidebar-border bg-sidebar-surface font-mono text-xs font-semibold text-neutral-200">
              {(currentUser.full_name || 'U').charAt(0).toUpperCase()}
            </div>
            <div className="min-w-0">
              <div className="truncate text-xs font-medium text-neutral-100">
                {currentUser.full_name || 'Active User'}
              </div>
              <div className="truncate text-[11px] text-sidebar-muted">
                {currentUser.email}
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={handleSignOut}
            title="Sign Out"
            aria-label="Sign out"
            className="shrink-0 rounded-md p-1.5 text-neutral-400 transition-colors hover:bg-white/10 hover:text-rose-400"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      );
    }

    return (
      <div className="border-t border-sidebar-border p-3">
        <Link
          href="/login"
          className="flex w-full items-center justify-center gap-1.5 rounded-md bg-brand-600 px-3 py-2 text-xs font-medium text-white transition-colors hover:bg-brand-500"
        >
          <LogIn className="h-3.5 w-3.5" />
          <span>Sign In</span>
        </Link>
      </div>
    );
  };

  return (
    <>
      {/* Mobile Top Bar */}
      <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center justify-between border-b border-sidebar-border bg-sidebar px-4 text-neutral-200 select-none md:hidden">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            aria-label="Open navigation menu"
            className="-ml-1 rounded-md p-1.5 text-neutral-300 transition-colors hover:bg-white/10 hover:text-white"
          >
            <Menu className="h-5 w-5" />
          </button>
          <Link href="/dashboard" className="flex items-center gap-2">
            <img
              src="/joborbit-logo.png"
              alt="JobOrbit"
              className="h-6 w-auto brightness-0 invert"
            />
            <span className="text-sm font-semibold tracking-tight text-white">
              JobOrbit
            </span>
          </Link>
        </div>

        <div className="flex items-center gap-2">
          {currentUser ? (
            <button
              type="button"
              onClick={handleSignOut}
              aria-label="Sign out"
              className="rounded-md p-1.5 text-neutral-400 transition-colors hover:bg-white/10 hover:text-rose-400"
            >
              <LogOut className="h-4 w-4" />
            </button>
          ) : (
            <Link
              href="/login"
              className="rounded-md bg-brand-600 px-2.5 py-1 text-xs font-medium text-white"
            >
              Sign In
            </Link>
          )}
        </div>
      </header>

      {/* Desktop Sidebar */}
      <aside className="hidden h-full w-60 shrink-0 flex-col border-r border-sidebar-border bg-sidebar text-neutral-300 select-none md:flex">
        <div className="flex h-14 items-center gap-2.5 border-b border-sidebar-border px-4">
          <img
            src="/joborbit-logo.png"
            alt="JobOrbit"
            className="h-6 w-auto shrink-0 brightness-0 invert"
          />
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold tracking-tight text-white leading-tight">
              JobOrbit
            </div>
            <div className="truncate text-[11px] text-sidebar-muted leading-tight">
              Career Operations
            </div>
          </div>
        </div>

        <div className="px-3 pt-3">{renderAgentStatus()}</div>

        {renderNavLinks()}

        {renderUserBadge()}
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 bg-ink/55 backdrop-blur-[2px]"
            onClick={() => setMobileMenuOpen(false)}
          />
          <div className="relative z-10 flex h-full w-72 max-w-[85vw] flex-col border-r border-sidebar-border bg-sidebar text-neutral-200 shadow-dialog">
            <div className="flex h-14 items-center justify-between border-b border-sidebar-border px-4">
              <div className="flex items-center gap-2.5">
                <img
                  src="/joborbit-logo.png"
                  alt="JobOrbit"
                  className="h-6 w-auto brightness-0 invert"
                />
                <span className="text-sm font-semibold text-white">JobOrbit</span>
              </div>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation menu"
                className="rounded-md p-1.5 text-neutral-400 hover:bg-white/10 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="px-3 pt-3">{renderAgentStatus()}</div>
            {renderNavLinks()}
            {renderUserBadge()}
          </div>
        </div>
      )}

      {/* Mobile Bottom Nav */}
      <nav
        aria-label="Mobile Navigation"
        className="fixed bottom-0 left-0 right-0 z-30 flex h-14 items-center justify-around border-t border-line bg-surface/95 px-2 backdrop-blur md:hidden"
      >
        {mobileBottomNavItems.map((item) => {
          const Icon = item.icon;
          const isActive =
            item.href === '/'
              ? pathname === '/'
              : pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                'flex flex-1 flex-col items-center justify-center gap-0.5 py-1 text-[11px] font-medium transition-colors',
                isActive ? 'text-brand-600' : 'text-ink-muted hover:text-ink'
              )}
            >
              <Icon className="h-4 w-4" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </>
  );
}
