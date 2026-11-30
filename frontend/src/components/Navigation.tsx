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
  Sliders,
  Settings,
  Bot,
  Play,
  ShieldCheck,
  Menu,
  X,
  LogOut,
  LogIn,
  User as UserIcon
} from 'lucide-react';
import { api, getToken, getUser, logout } from '@/lib/api';

const navItems = [
  { label: 'Dashboard & Tinder', href: '/', icon: LayoutDashboard },
  { label: 'Job Stream', href: '/discovery', icon: Search },
  { label: 'LinkedIn Recruiter Posts', href: '/linkedin-outreach', icon: Linkedin },
  { label: 'Founders & Recruiters (Backdoor)', href: '/recruiters', icon: Users },
  { label: 'Job Verification & Filter', href: '/verification', icon: FileCheck2 },
  { label: 'Applications & Pipeline', href: '/applications', icon: Send },
  { label: 'Email Outreach', href: '/email-outreach', icon: Mail },
  { label: 'SMTP & Email Verify', href: '/smtp', icon: ShieldCheck },
  { label: 'Telegram Bot', href: '/telegram', icon: Bot },
  { label: 'Profile & Resume', href: '/resume', icon: FileText },
  { label: 'Settings', href: '/settings', icon: Settings },
];

const mobileBottomNavItems = [
  { label: 'Home', href: '/', icon: LayoutDashboard },
  { label: 'Jobs', href: '/discovery', icon: Search },
  { label: 'LinkedIn', href: '/linkedin-outreach', icon: Linkedin },
  { label: 'Apps', href: '/applications', icon: Send },
  { label: 'Profile', href: '/resume', icon: FileText },
];

export default function Navigation() {
  const pathname = usePathname();
  const [triggering, setTriggering] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [currentUser, setCurrentUser] = useState<any>(null);

  // If on login page, don't show navigation bars
  const isAuthPage = pathname === '/login';

  useEffect(() => {
    setCurrentUser(getUser());
    if (typeof window !== 'undefined' && getToken()) {
      api.getMe().then(u => {
        if (u) setCurrentUser(u);
      }).catch(() => null);
    }
  }, [pathname]);

  // Close mobile drawer when route changes
  useEffect(() => {
    setMobileMenuOpen(false);
  }, [pathname]);

  // Lock body scroll when mobile drawer is open
  useEffect(() => {
    if (mobileMenuOpen) {
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = '';
    }
    return () => {
      document.body.style.overflow = '';
    };
  }, [mobileMenuOpen]);

  if (isAuthPage) {
    return null;
  }

  const handleTriggerCycle = async (cycle: 'morning' | 'afternoon' | 'evening') => {
    try {
      setTriggering(cycle);
      await api.triggerSchedulerCycle(cycle);
      alert(`Autonomous ${cycle.toUpperCase()} cycle triggered! The agent is processing in the background.`);
    } catch (e: any) {
      alert(`Error triggering cycle: ${e.message}`);
    } finally {
      setTriggering(null);
    }
  };

  // Reusable Agent Status Widget
  const renderAgentStatus = () => (
    <div className="p-3 bg-slate-800/80 rounded-xl border border-slate-700/60">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-1.5">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
          </span>
          <span className="text-xs font-semibold text-emerald-400">Agent Active</span>
        </div>
        <span className="text-[10px] bg-slate-700 px-2 py-0.5 rounded text-slate-300 font-mono">24/7</span>
      </div>
      
      <div className="text-[11px] text-slate-400 mb-2">Autonomous Daily Runs:</div>
      <div className="grid grid-cols-3 gap-1">
        <button
          onClick={() => handleTriggerCycle('morning')}
          disabled={triggering === 'morning'}
          title="Trigger 09:00 Discovery & Matching Cycle"
          className="text-[10px] font-medium py-1.5 px-1.5 bg-slate-700 hover:bg-blue-600 hover:text-white rounded text-center transition flex items-center justify-center gap-1 disabled:opacity-50 active:scale-95"
        >
          <Play className="w-2.5 h-2.5" /> AM
        </button>
        <button
          onClick={() => handleTriggerCycle('afternoon')}
          disabled={triggering === 'afternoon'}
          title="Trigger 14:00 ATS Resume & Outreach Prep Cycle"
          className="text-[10px] font-medium py-1.5 px-1.5 bg-slate-700 hover:bg-blue-600 hover:text-white rounded text-center transition flex items-center justify-center gap-1 disabled:opacity-50 active:scale-95"
        >
          <Play className="w-2.5 h-2.5" /> PM
        </button>
        <button
          onClick={() => handleTriggerCycle('evening')}
          disabled={triggering === 'evening'}
          title="Trigger 18:00 Audit & Follow-ups Report Cycle"
          className="text-[10px] font-medium py-1.5 px-1.5 bg-slate-700 hover:bg-blue-600 hover:text-white rounded text-center transition flex items-center justify-center gap-1 disabled:opacity-50 active:scale-95"
        >
          <Play className="w-2.5 h-2.5" /> EVE
        </button>
      </div>
    </div>
  );

  const renderUserBadge = () => {
    if (currentUser) {
      return (
        <div className="p-3 border-t border-slate-800 bg-slate-950/70 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <div className="w-8 h-8 rounded-full bg-blue-600/30 border border-blue-500/40 text-blue-400 font-bold flex items-center justify-center text-xs flex-shrink-0">
              {currentUser.full_name?.charAt(0) || 'U'}
            </div>
            <div className="min-w-0">
              <div className="text-xs font-semibold text-white truncate">{currentUser.full_name || 'Active User'}</div>
              <div className="text-[10px] text-slate-400 truncate">{currentUser.email}</div>
            </div>
          </div>
          <button
            onClick={logout}
            title="Sign Out"
            className="p-1.5 text-slate-400 hover:text-rose-400 hover:bg-slate-800 rounded-lg transition flex-shrink-0"
            aria-label="Log Out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      );
    }
    return (
      <div className="p-3 border-t border-slate-800">
        <Link
          href="/login"
          className="w-full py-2 px-3 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs flex items-center justify-center gap-1.5 transition shadow-sm"
        >
          <LogIn className="w-3.5 h-3.5" />
          <span>Sign In / Login</span>
        </Link>
      </div>
    );
  };

  return (
    <>
      {/* 1. Mobile Top App Bar (Phone screens) */}
      <header className="md:hidden flex items-center justify-between px-4 h-14 bg-slate-900 border-b border-slate-800 text-slate-200 select-none flex-shrink-0 z-30 sticky top-0 shadow-sm">
        <div className="flex items-center gap-2.5">
          <button
            onClick={() => setMobileMenuOpen(true)}
            aria-label="Open Navigation Menu"
            className="p-1.5 -ml-1 text-slate-300 hover:text-white hover:bg-slate-800 rounded-lg transition active:bg-slate-700"
          >
            <Menu className="w-5 h-5" />
          </button>
          <Link href="/" className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white shadow-sm">
              <Bot className="w-4 h-4" />
            </div>
            <div>
              <span className="font-bold text-sm tracking-wide text-white leading-none block">AgentHunt AI</span>
              <span className="text-[10px] text-blue-400 font-medium leading-none block mt-0.5">Cloud & DevOps</span>
            </div>
          </Link>
        </div>

        {/* Quick status & user indicator on mobile header */}
        <div className="flex items-center gap-2">
          {currentUser ? (
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] text-slate-300 font-medium hidden sm:inline max-w-[100px] truncate">
                {currentUser.full_name}
              </span>
              <button
                onClick={logout}
                title="Log out"
                className="p-1.5 text-slate-400 hover:text-rose-400 hover:bg-slate-800 rounded-lg transition"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="text-xs px-2.5 py-1 rounded-lg bg-blue-600 text-white font-semibold"
            >
              Login
            </Link>
          )}
        </div>
      </header>

      {/* 2. Desktop Permanent Sidebar */}
      <aside className="hidden md:flex w-64 bg-slate-900 border-r border-slate-800 flex-col flex-shrink-0 text-slate-300 select-none h-full">
        {/* Brand Header */}
        <div className="h-16 flex items-center px-5 border-b border-slate-800 gap-3">
          <div className="w-9 h-9 rounded-lg bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white shadow-md">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <div className="font-bold text-sm tracking-wide text-white leading-tight">AgentHunt AI</div>
            <div className="text-[11px] text-blue-400 font-medium">Cloud & DevOps Assistant</div>
          </div>
        </div>

        {/* Autonomous Agent Status Widget */}
        <div className="mx-3 mt-3">
          {renderAgentStatus()}
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                  isActive
                    ? 'bg-blue-600 text-white font-semibold shadow-sm shadow-blue-500/20'
                    : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
                }`}
              >
                <Icon className={`w-4 h-4 ${isActive ? 'text-white' : 'text-slate-400'}`} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        {/* User Account / Profile Badge */}
        {renderUserBadge()}

        {/* Safety & Compliance Badge */}
        <div className="p-3 border-t border-slate-800 bg-slate-950/40 text-[11px] text-slate-400 flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-emerald-400 flex-shrink-0" />
          <span className="leading-tight text-[10px]">Human-in-the-Loop Safe Governance</span>
        </div>
      </aside>

      {/* 3. Mobile Slide-out Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex animate-in fade-in duration-200">
          {/* Backdrop */}
          <div
            className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Close menu backdrop"
          />

          {/* Drawer content */}
          <div className="relative w-72 max-w-[85vw] bg-slate-900 border-r border-slate-800 flex flex-col text-slate-300 shadow-2xl h-full animate-in slide-in-from-left duration-200">
            {/* Drawer Header */}
            <div className="h-14 flex items-center justify-between px-4 border-b border-slate-800">
              <div className="flex items-center gap-2.5">
                <div className="w-7 h-7 rounded-lg bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white shadow-sm">
                  <Bot className="w-4 h-4" />
                </div>
                <span className="font-bold text-sm tracking-wide text-white">AgentHunt AI</span>
              </div>
              <button
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close Navigation Menu"
                className="p-1.5 text-slate-400 hover:text-white hover:bg-slate-800 rounded-lg transition"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Agent Status Widget */}
            <div className="p-3 border-b border-slate-800/80">
              {renderAgentStatus()}
            </div>

            {/* Links List */}
            <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-1">
              <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider px-3 mb-1">
                Navigation
              </div>
              {navItems.map((item) => {
                const Icon = item.icon;
                const isActive = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileMenuOpen(false)}
                    className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-xs font-medium transition-all ${
                      isActive
                        ? 'bg-blue-600 text-white font-semibold shadow-sm shadow-blue-500/20'
                        : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                    }`}
                  >
                    <Icon className={`w-4 h-4 ${isActive ? 'text-white' : 'text-slate-400'}`} />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>

            {/* User Account / Profile Badge */}
            {renderUserBadge()}

            {/* Safety & Compliance Badge */}
            <div className="p-3 border-t border-slate-800 bg-slate-950/60 text-[11px] text-slate-400 flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-400 flex-shrink-0" />
              <span className="leading-tight text-[10px]">Human-in-the-Loop Safe Governance</span>
            </div>
          </div>
        </div>
      )}

      {/* 4. Mobile Bottom Navigation Bar (Phone thumb-friendly) */}
      <nav className="md:hidden fixed bottom-0 left-0 right-0 z-40 bg-slate-900/95 backdrop-blur-md border-t border-slate-800 px-2 py-1.5 flex justify-around items-center text-slate-400 select-none shadow-lg">
        {mobileBottomNavItems.map((item) => {
          const Icon = item.icon;
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex flex-col items-center justify-center py-1 px-2.5 rounded-lg transition-colors min-w-[56px] ${
                isActive ? 'text-blue-400 font-semibold' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Icon className={`w-5 h-5 mb-0.5 ${isActive ? 'text-blue-400' : 'text-slate-400'}`} />
              <span className="text-[10px] leading-tight">{item.label}</span>
            </Link>
          );
        })}

        {/* More button */}
        <button
          onClick={() => setMobileMenuOpen(true)}
          className={`flex flex-col items-center justify-center py-1 px-2.5 rounded-lg transition-colors min-w-[56px] ${
            mobileMenuOpen ? 'text-blue-400 font-semibold' : 'text-slate-400 hover:text-slate-200'
          }`}
          aria-label="More navigation options"
        >
          <Menu className="w-5 h-5 mb-0.5" />
          <span className="text-[10px] leading-tight">More</span>
        </button>
      </nav>
    </>
  );
}
