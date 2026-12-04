'use client';

import React, { useState, useRef, useEffect } from 'react';
import {
  Building2,
  MapPin,
  Briefcase,
  IndianRupee,
  ExternalLink,
  X,
  Check,
  Zap,
  RotateCcw,
  Info,
  Globe,
  Layers,
} from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';

interface TinderJobSwiperProps {
  jobs: any[];
  onApply: (job: any) => void;
  onSuperLike: (job: any) => void;
  onReject: (job: any) => void;
  onViewDetails: (job: any) => void;
}

export default function TinderJobSwiper({
  jobs,
  onApply,
  onSuperLike,
  onReject,
  onViewDetails,
}: TinderJobSwiperProps) {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [dragOffset, setDragOffset] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [history, setHistory] = useState<number[]>([]);
  const [swipeDirection, setSwipeDirection] = useState<'left' | 'right' | 'up' | null>(null);

  const dragStartRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });
  const cardRef = useRef<HTMLDivElement>(null);

  const currentJob = jobs && jobs.length > currentIndex ? jobs[currentIndex] : null;
  const nextJob = jobs && jobs.length > currentIndex + 1 ? jobs[currentIndex + 1] : null;

  const handleTouchStart = (e: React.TouchEvent | React.MouseEvent) => {
    setIsDragging(true);
    setSwipeDirection(null);
    const clientX = 'touches' in e ? e.touches[0].clientX : e.clientX;
    const clientY = 'touches' in e ? e.touches[0].clientY : e.clientY;
    dragStartRef.current = { x: clientX, y: clientY };
  };

  const handleTouchMove = (e: React.TouchEvent | React.MouseEvent) => {
    if (!isDragging) return;
    const clientX = 'touches' in e ? e.touches[0].clientX : e.clientX;
    const clientY = 'touches' in e ? e.touches[0].clientY : e.clientY;
    const diffX = clientX - dragStartRef.current.x;
    const diffY = clientY - dragStartRef.current.y;
    setDragOffset({ x: diffX, y: diffY });

    if (diffX > 60) setSwipeDirection('right');
    else if (diffX < -60) setSwipeDirection('left');
    else if (diffY < -80) setSwipeDirection('up');
    else setSwipeDirection(null);
  };

  const handleTouchEnd = () => {
    if (!isDragging) return;
    setIsDragging(false);

    if (dragOffset.x > 110) triggerRightSwipe();
    else if (dragOffset.x < -110) triggerLeftSwipe();
    else if (dragOffset.y < -120) triggerSuperLike();
    else {
      setDragOffset({ x: 0, y: 0 });
      setSwipeDirection(null);
    }
  };

  const triggerLeftSwipe = () => {
    if (!currentJob) return;
    setDragOffset({ x: -420, y: 0 });
    setSwipeDirection('left');
    setTimeout(() => {
      setHistory((prev) => [...prev, currentIndex]);
      onReject(currentJob);
      setCurrentIndex((prev) => prev + 1);
      setDragOffset({ x: 0, y: 0 });
      setSwipeDirection(null);
    }, 180);
  };

  const triggerRightSwipe = () => {
    if (!currentJob) return;
    setDragOffset({ x: 420, y: 0 });
    setSwipeDirection('right');
    setTimeout(() => {
      setHistory((prev) => [...prev, currentIndex]);
      onApply(currentJob);
      setCurrentIndex((prev) => prev + 1);
      setDragOffset({ x: 0, y: 0 });
      setSwipeDirection(null);
    }, 180);
  };

  const triggerSuperLike = () => {
    if (!currentJob) return;
    setDragOffset({ x: 0, y: -420 });
    setSwipeDirection('up');
    setTimeout(() => {
      setHistory((prev) => [...prev, currentIndex]);
      onSuperLike(currentJob);
      setCurrentIndex((prev) => prev + 1);
      setDragOffset({ x: 0, y: 0 });
      setSwipeDirection(null);
    }, 180);
  };

  const triggerUndo = () => {
    if (history.length === 0) return;
    const prevIdx = history[history.length - 1];
    setHistory((prev) => prev.slice(0, -1));
    setCurrentIndex(prevIdx);
    setDragOffset({ x: 0, y: 0 });
    setSwipeDirection(null);
  };

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (
        e.target instanceof HTMLInputElement ||
        e.target instanceof HTMLTextAreaElement
      ) {
        return;
      }
      if (e.key === 'ArrowLeft') triggerLeftSwipe();
      if (e.key === 'ArrowRight') triggerRightSwipe();
      if (e.key === 'ArrowUp') triggerSuperLike();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [currentIndex, jobs]);

  if (!jobs || jobs.length === 0 || currentIndex >= jobs.length) {
    return (
      <div className="mx-auto max-w-lg rounded-lg border border-line bg-surface p-8 text-center shadow-card">
        <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-md border border-line bg-surface-subtle text-ink-muted">
          <Layers className="h-5 w-5" />
        </div>
        <h3 className="text-base font-semibold text-ink">Queue Complete</h3>
        <p className="mt-1 text-xs text-ink-secondary">
          You have triaged all matching opportunities in this stack.
        </p>
        <div className="mt-5 flex items-center justify-center gap-2">
          {history.length > 0 && (
            <Button variant="outline" size="sm" onClick={triggerUndo}>
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Undo Last</span>
            </Button>
          )}
          <Button variant="primary" size="sm" onClick={() => setCurrentIndex(0)}>
            Review Stack Again
          </Button>
        </div>
      </div>
    );
  }

  const matchScore =
    currentJob.match_score ??
    (currentJob.matches && currentJob.matches[0]?.overall_score) ??
    85;
  const matchCategory =
    currentJob.match_category ??
    (currentJob.matches && currentJob.matches[0]?.category) ??
    'Strong Match';
  const skills: string[] = Array.isArray(currentJob.required_skills)
    ? currentJob.required_skills
    : Array.isArray(currentJob.skills)
    ? currentJob.skills
    : [];

  const rotationDeg = dragOffset.x * 0.05;

  return (
    <div className="mx-auto max-w-lg select-none">
      {/* Top Bar */}
      <div className="mb-3 flex items-center justify-between text-xs text-ink-muted">
        <div className="flex items-center gap-2">
          <span className="font-medium text-ink">Rapid Triage</span>
          <span className="font-mono tabular-nums">
            {currentIndex + 1} / {jobs.length}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className="hidden sm:inline font-mono text-[11px]">
            ← Skip · → Prepare · ↑ Priority
          </span>
          {history.length > 0 && (
            <Button variant="outline" size="xs" onClick={triggerUndo}>
              <RotateCcw className="h-3 w-3" />
              <span>Undo</span>
            </Button>
          )}
        </div>
      </div>

      {/* Card Stack */}
      <div className="relative h-[440px] w-full">
        {nextJob && (
          <div className="pointer-events-none absolute inset-0 translate-y-2 scale-[0.98] rounded-lg border border-line bg-surface-subtle p-5 opacity-70">
            <div className="text-sm font-semibold text-ink-secondary truncate">
              {nextJob.title}
            </div>
            <div className="mt-1 text-xs text-ink-muted truncate">
              {nextJob.company_name}
            </div>
          </div>
        )}

        <div
          ref={cardRef}
          onMouseDown={handleTouchStart}
          onMouseMove={handleTouchMove}
          onMouseUp={handleTouchEnd}
          onMouseLeave={() => isDragging && handleTouchEnd()}
          onTouchStart={handleTouchStart}
          onTouchMove={handleTouchMove}
          onTouchEnd={handleTouchEnd}
          style={{
            transform: `translate3d(${dragOffset.x}px, ${dragOffset.y}px, 0) rotate(${rotationDeg}deg)`,
            transition: isDragging
              ? 'none'
              : 'transform 0.2s cubic-bezier(0.16, 1, 0.3, 1)',
          }}
          className="absolute inset-0 flex cursor-grab flex-col justify-between overflow-hidden rounded-lg border border-line-strong bg-surface p-6 shadow-card-hover active:cursor-grabbing"
        >
          {/* Swipe Stamps */}
          {swipeDirection === 'right' && (
            <div className="pointer-events-none absolute left-5 top-5 z-20 rounded border-2 border-emerald-600 bg-emerald-50 px-3 py-1 font-mono text-xs font-semibold uppercase tracking-wider text-emerald-700">
              Prepare Application
            </div>
          )}
          {swipeDirection === 'left' && (
            <div className="pointer-events-none absolute right-5 top-5 z-20 rounded border-2 border-rose-600 bg-rose-50 px-3 py-1 font-mono text-xs font-semibold uppercase tracking-wider text-rose-700">
              Skip
            </div>
          )}
          {swipeDirection === 'up' && (
            <div className="pointer-events-none absolute left-1/2 top-5 z-20 -translate-x-1/2 rounded border-2 border-brand-600 bg-brand-50 px-3 py-1 font-mono text-xs font-semibold uppercase tracking-wider text-brand-700">
              Priority Apply
            </div>
          )}

          {/* Header */}
          <div className="space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-md border border-line bg-surface-subtle font-mono text-sm font-semibold text-ink">
                  {(currentJob.company_name || 'C').charAt(0).toUpperCase()}
                </div>
                <div className="min-w-0">
                  <h3 className="truncate text-base font-semibold text-ink">
                    {currentJob.title}
                  </h3>
                  <div className="flex items-center gap-1.5 text-xs text-ink-secondary">
                    <Building2 className="h-3.5 w-3.5 text-ink-muted shrink-0" />
                    <span className="truncate">{currentJob.company_name}</span>
                  </div>
                </div>
              </div>
              <Badge
                variant={matchScore >= 85 ? 'success' : matchScore >= 70 ? 'brand' : 'warning'}
                className="font-mono tabular-nums shrink-0"
              >
                {Math.round(matchScore)}% · {matchCategory}
              </Badge>
            </div>

            {/* Metadata Grid */}
            <div className="grid grid-cols-2 gap-2 rounded-md border border-line bg-surface-subtle/60 p-3 text-xs">
              <div className="flex items-center gap-1.5 text-ink-secondary">
                <MapPin className="h-3.5 w-3.5 text-ink-muted shrink-0" />
                <span className="truncate">{currentJob.location || 'India / Remote'}</span>
              </div>
              <div className="flex items-center gap-1.5 text-ink-secondary">
                <Briefcase className="h-3.5 w-3.5 text-ink-muted shrink-0" />
                <span className="truncate capitalize">
                  {currentJob.work_mode || currentJob.employment_type || 'Full-time'}
                </span>
              </div>
              <div className="flex items-center gap-1.5 text-ink-secondary">
                <IndianRupee className="h-3.5 w-3.5 text-ink-muted shrink-0" />
                <span className="truncate font-mono tabular-nums">
                  {currentJob.salary_display || 'Not disclosed'}
                </span>
              </div>
              <div className="flex items-center gap-1.5 text-ink-secondary">
                <Globe className="h-3.5 w-3.5 text-ink-muted shrink-0" />
                <span className="truncate capitalize">
                  {currentJob.source_platform || 'Direct'}
                </span>
              </div>
            </div>

            {/* Description excerpt */}
            <p className="line-clamp-4 text-xs leading-relaxed text-ink-secondary">
              {currentJob.description ||
                'Click Details to inspect the full role requirements, AI compatibility breakdown, and recruiter signals.'}
            </p>

            {/* Skills */}
            {skills.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {skills.slice(0, 6).map((skill, idx) => (
                  <Badge key={idx} variant="outline">
                    {skill}
                  </Badge>
                ))}
              </div>
            )}
          </div>

          {/* Footer link */}
          <div className="flex items-center justify-between border-t border-line pt-3 text-xs">
            <button
              type="button"
              onMouseDown={(e) => e.stopPropagation()}
              onClick={() => onViewDetails(currentJob)}
              className="inline-flex items-center gap-1 font-medium text-brand-600 hover:underline"
            >
              <Info className="h-3.5 w-3.5" />
              <span>Inspect Full Details</span>
            </button>
            {currentJob.application_url && (
              <a
                href={currentJob.application_url}
                target="_blank"
                rel="noreferrer"
                onMouseDown={(e) => e.stopPropagation()}
                className="inline-flex items-center gap-1 text-ink-muted hover:text-ink"
              >
                <span>Source</span>
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
        </div>
      </div>

      {/* Action Controls */}
      <div className="mt-4 flex items-center justify-center gap-3">
        <Button
          variant="outline"
          size="md"
          onClick={triggerLeftSwipe}
          className="flex-1 text-rose-700 hover:border-rose-300 hover:bg-rose-50"
        >
          <X className="h-4 w-4" />
          <span>Skip</span>
        </Button>
        <Button
          variant="secondary"
          size="md"
          onClick={triggerSuperLike}
          className="flex-1"
        >
          <Zap className="h-4 w-4 text-brand-600" />
          <span>Priority</span>
        </Button>
        <Button
          variant="primary"
          size="md"
          onClick={triggerRightSwipe}
          className="flex-1"
        >
          <Check className="h-4 w-4" />
          <span>Prepare</span>
        </Button>
      </div>
    </div>
  );
}
