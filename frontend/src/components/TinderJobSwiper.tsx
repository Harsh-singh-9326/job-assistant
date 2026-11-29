'use client';

import React, { useState, useRef, useEffect } from 'react';
import {
  Building2,
  MapPin,
  Briefcase,
  IndianRupee,
  Sparkles,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  X,
  Heart,
  Zap,
  RotateCcw,
  Info,
  CheckCircle2,
  ShieldCheck,
  Globe
} from 'lucide-react';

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
  onViewDetails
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

  // Touch & Mouse drag handlers for mobile gesture swiping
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

    if (diffX > 60) {
      setSwipeDirection('right');
    } else if (diffX < -60) {
      setSwipeDirection('left');
    } else if (diffY < -80) {
      setSwipeDirection('up');
    } else {
      setSwipeDirection(null);
    }
  };

  const handleTouchEnd = () => {
    if (!isDragging) return;
    setIsDragging(false);

    if (dragOffset.x > 110) {
      triggerRightSwipe();
    } else if (dragOffset.x < -110) {
      triggerLeftSwipe();
    } else if (dragOffset.y < -120) {
      triggerSuperLike();
    } else {
      // Snap back
      setDragOffset({ x: 0, y: 0 });
      setSwipeDirection(null);
    }
  };

  // Keyboard navigation: Left Arrow (Pass), Right Arrow (Apply), Up Arrow (Super Like)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'ArrowLeft') triggerLeftSwipe();
      if (e.key === 'ArrowRight') triggerRightSwipe();
      if (e.key === 'ArrowUp') triggerSuperLike();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [currentIndex, jobs]);

  const triggerLeftSwipe = () => {
    if (!currentJob) return;
    setDragOffset({ x: -450, y: 0 });
    setSwipeDirection('left');
    setTimeout(() => {
      setHistory(prev => [...prev, currentIndex]);
      onReject(currentJob);
      setCurrentIndex(prev => prev + 1);
      setDragOffset({ x: 0, y: 0 });
      setSwipeDirection(null);
    }, 220);
  };

  const triggerRightSwipe = () => {
    if (!currentJob) return;
    setDragOffset({ x: 450, y: 0 });
    setSwipeDirection('right');
    setTimeout(() => {
      setHistory(prev => [...prev, currentIndex]);
      onApply(currentJob);
      setCurrentIndex(prev => prev + 1);
      setDragOffset({ x: 0, y: 0 });
      setSwipeDirection(null);
    }, 220);
  };

  const triggerSuperLike = () => {
    if (!currentJob) return;
    setDragOffset({ x: 0, y: -450 });
    setSwipeDirection('up');
    setTimeout(() => {
      setHistory(prev => [...prev, currentIndex]);
      onSuperLike(currentJob);
      setCurrentIndex(prev => prev + 1);
      setDragOffset({ x: 0, y: 0 });
      setSwipeDirection(null);
    }, 220);
  };

  const triggerUndo = () => {
    if (history.length === 0) return;
    const prevIdx = history[history.length - 1];
    setHistory(prev => prev.slice(0, -1));
    setCurrentIndex(prevIdx);
    setDragOffset({ x: 0, y: 0 });
    setSwipeDirection(null);
  };

  if (!jobs || jobs.length === 0 || currentIndex >= jobs.length) {
    return (
      <div className="bg-slate-900 border border-slate-800 rounded-3xl p-8 sm:p-12 text-center max-w-lg mx-auto shadow-2xl">
        <div className="w-16 h-16 rounded-full bg-blue-500/10 border border-blue-500/30 text-blue-400 flex items-center justify-center mx-auto mb-4">
          <Sparkles className="w-8 h-8" />
        </div>
        <h3 className="text-xl font-bold text-white mb-2">You're All Caught Up!</h3>
        <p className="text-slate-400 text-xs sm:text-sm mb-6 leading-relaxed">
          You have reviewed all available matching opportunities from India and global tech streams. Click below to review the stack again or discover fresh opportunities.
        </p>
        <div className="flex gap-3 justify-center">
          {history.length > 0 && (
            <button
              onClick={triggerUndo}
              className="py-2.5 px-4 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs font-semibold flex items-center gap-2 transition"
            >
              <RotateCcw className="w-4 h-4" />
              <span>Undo Last Swipe</span>
            </button>
          )}
          <button
            onClick={() => setCurrentIndex(0)}
            className="py-2.5 px-5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold shadow-lg shadow-blue-600/30 transition"
          >
            Review Stack Again
          </button>
        </div>
      </div>
    );
  }

  const matchScore = currentJob.match_score ?? (currentJob.matches && currentJob.matches[0]?.overall_score) ?? 85;
  const matchCategory = currentJob.match_category ?? (currentJob.matches && currentJob.matches[0]?.category) ?? 'Strong Match';
  const logoUrl = currentJob.company_logo || (currentJob.raw_metadata && currentJob.raw_metadata.company_logo);

  const rotationDeg = dragOffset.x * 0.08;

  return (
    <div className="max-w-md mx-auto relative select-none">
      {/* Top Stack Counter & Undo */}
      <div className="flex items-center justify-between px-2 mb-3 text-xs text-slate-400">
        <div className="flex items-center gap-1.5 font-semibold text-slate-300">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
          <span>Tinder Job Swiper</span>
          <span className="text-slate-500">&bull; {currentIndex + 1} of {jobs.length}</span>
        </div>
        {history.length > 0 && (
          <button
            onClick={triggerUndo}
            className="text-slate-400 hover:text-white flex items-center gap-1 text-[11px] bg-slate-800/80 px-2.5 py-1 rounded-lg border border-slate-700 transition"
          >
            <RotateCcw className="w-3 h-3" />
            <span>Rewind</span>
          </button>
        )}
      </div>

      {/* Card Stack Wrapper */}
      <div className="relative h-[530px] sm:h-[550px] w-full">
        {/* Underneath Next Card (Stack Effect) */}
        {nextJob && (
          <div className="absolute inset-0 bg-slate-900 border border-slate-800 rounded-3xl p-5 shadow-xl scale-[0.96] translate-y-3 opacity-60 pointer-events-none transition-all duration-200">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-12 h-12 rounded-2xl bg-slate-800 border border-slate-700 flex items-center justify-center text-slate-400 font-bold text-lg">
                {nextJob.company_name?.charAt(0) || 'C'}
              </div>
              <div className="flex-1 min-w-0">
                <h4 className="text-white font-bold truncate text-base">{nextJob.title}</h4>
                <p className="text-slate-400 text-xs truncate">{nextJob.company_name}</p>
              </div>
            </div>
          </div>
        )}

        {/* Current Active Swiping Card */}
        <div
          ref={cardRef}
          onMouseDown={handleTouchStart}
          onMouseMove={handleTouchMove}
          onMouseUp={handleTouchEnd}
          onTouchStart={handleTouchStart}
          onTouchMove={handleTouchMove}
          onTouchEnd={handleTouchEnd}
          style={{
            transform: `translate3d(${dragOffset.x}px, ${dragOffset.y}px, 0) rotate(${rotationDeg}deg)`,
            transition: isDragging ? 'none' : 'transform 0.25s cubic-bezier(0.175, 0.885, 0.32, 1.275)'
          }}
          className="absolute inset-0 bg-gradient-to-b from-slate-900 via-slate-900 to-slate-950 border border-slate-800 rounded-3xl shadow-2xl p-5 sm:p-6 flex flex-col justify-between cursor-grab active:cursor-grabbing overflow-hidden"
        >
          {/* Overlay Swipe Badges */}
          {swipeDirection === 'right' && (
            <div className="absolute top-8 left-8 z-30 border-4 border-emerald-500 text-emerald-400 font-black text-2xl px-4 py-1.5 rounded-2xl transform -rotate-12 bg-emerald-950/80 backdrop-blur-md uppercase tracking-wider animate-in zoom-in-75 duration-100">
              APPLY 💚
            </div>
          )}
          {swipeDirection === 'left' && (
            <div className="absolute top-8 right-8 z-30 border-4 border-rose-500 text-rose-400 font-black text-2xl px-4 py-1.5 rounded-2xl transform rotate-12 bg-rose-950/80 backdrop-blur-md uppercase tracking-wider animate-in zoom-in-75 duration-100">
              PASS ❌
            </div>
          )}
          {swipeDirection === 'up' && (
            <div className="absolute top-8 left-1/2 -translate-x-1/2 z-30 border-4 border-cyan-400 text-cyan-300 font-black text-2xl px-4 py-1.5 rounded-2xl bg-cyan-950/80 backdrop-blur-md uppercase tracking-wider animate-in zoom-in-75 duration-100">
              SUPER LIKE ⚡
            </div>
          )}

          {/* Card Top: Company Brand & Match Score */}
          <div>
            <div className="flex items-start justify-between gap-3 mb-4">
              <div className="flex items-center gap-3 min-w-0">
                {logoUrl ? (
                  <img
                    src={logoUrl}
                    alt={currentJob.company_name}
                    onError={(e) => { (e.target as any).style.display = 'none'; }}
                    className="w-14 h-14 rounded-2xl object-cover bg-white p-1 border border-slate-700 shadow-md flex-shrink-0"
                  />
                ) : (
                  <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-700 border border-blue-500/30 flex items-center justify-center text-white font-extrabold text-xl shadow-lg flex-shrink-0">
                    {currentJob.company_name?.charAt(0) || 'C'}
                  </div>
                )}
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <h3 className="text-white font-extrabold text-base sm:text-lg leading-tight truncate">
                      {currentJob.company_name}
                    </h3>
                    <CheckCircle2 className="w-4 h-4 text-blue-400 flex-shrink-0" />
                  </div>
                  <div className="flex items-center gap-1 text-slate-400 text-xs mt-0.5">
                    <Globe className="w-3 h-3 text-slate-500 flex-shrink-0" />
                    <span className="truncate">{currentJob.source || 'Direct ATS'}</span>
                  </div>
                </div>
              </div>

              {/* Match Score Badge */}
              <div className="flex flex-col items-end flex-shrink-0">
                <div className="px-3 py-1.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-extrabold flex items-center gap-1.5 shadow-sm">
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>{matchScore}% Match</span>
                </div>
                <span className="text-[10px] text-slate-400 font-medium mt-0.5">{matchCategory}</span>
              </div>
            </div>

            {/* Position Title */}
            <h2 className="text-lg sm:text-xl font-bold text-white tracking-tight mb-3">
              {currentJob.title}
            </h2>

            {/* Location, Salary & Work Type Chips */}
            <div className="grid grid-cols-2 gap-2 text-xs mb-3.5">
              <div className="flex items-center gap-1.5 p-2 rounded-xl bg-slate-800/80 border border-slate-700/60 text-slate-300">
                <MapPin className="w-3.5 h-3.5 text-blue-400 flex-shrink-0" />
                <span className="truncate">{currentJob.location || 'Mumbai / Remote'}</span>
              </div>
              <div className="flex items-center gap-1.5 p-2 rounded-xl bg-slate-800/80 border border-slate-700/60 text-slate-300">
                <Briefcase className="w-3.5 h-3.5 text-indigo-400 flex-shrink-0" />
                <span className="truncate capitalize">{currentJob.work_type || 'Full-Time'} &bull; {currentJob.experience_min ? `${currentJob.experience_min}+ yrs` : 'Entry'}</span>
              </div>
              <div className="col-span-2 flex items-center gap-1.5 p-2 rounded-xl bg-emerald-950/40 border border-emerald-800/50 text-emerald-300">
                <IndianRupee className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0" />
                <span className="font-semibold truncate">
                  {currentJob.salary_display_inr || (currentJob.salary_min ? `₹${(currentJob.salary_min * 85.5).toLocaleString('en-IN', { maximumFractionDigits: 0 })} / yr` : 'Competitive / Standard Compensation')}
                </span>
              </div>
            </div>

            {/* Skills Tags */}
            <div className="mb-3">
              <div className="flex flex-wrap gap-1.5 max-h-16 overflow-hidden">
                {(currentJob.required_skills || ['AWS', 'DevOps', 'Linux', 'Docker', 'CI/CD']).slice(0, 6).map((skill: string, i: number) => (
                  <span
                    key={i}
                    className="px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-slate-200 text-[11px] font-medium"
                  >
                    {skill}
                  </span>
                ))}
              </div>
            </div>

            {/* Description Snippet / Expand Toggle */}
            <div className="bg-slate-950/60 border border-slate-800/80 rounded-2xl p-3 text-xs text-slate-300">
              <div className="line-clamp-3 leading-relaxed text-slate-300">
                {currentJob.description_cleaned || currentJob.description_raw || "Exciting engineering role requiring hands-on experience in cloud infrastructure, automation, and modern deployment pipelines."}
              </div>
              <button
                type="button"
                onClick={() => onViewDetails(currentJob)}
                className="mt-2 text-blue-400 hover:text-blue-300 font-semibold text-[11px] flex items-center gap-1"
              >
                <Info className="w-3 h-3" />
                <span>Read Full Job Description & Qualifications &rarr;</span>
              </button>
            </div>
          </div>

          {/* Action Bar: Left Swipe (Reject), Super Like, Right Swipe (Apply) */}
          <div className="pt-4 border-t border-slate-800/80 flex items-center justify-around gap-3">
            {/* Pass / Reject */}
            <button
              type="button"
              onClick={triggerLeftSwipe}
              aria-label="Reject job"
              className="w-12 h-12 sm:w-14 sm:h-14 rounded-full bg-slate-800 hover:bg-rose-950 border border-slate-700 hover:border-rose-500/80 text-slate-400 hover:text-rose-400 flex items-center justify-center shadow-lg transition-all active:scale-90"
            >
              <X className="w-6 h-6 stroke-[2.5]" />
            </button>

            {/* Super Like */}
            <button
              type="button"
              onClick={triggerSuperLike}
              aria-label="Super like and instant apply"
              className="w-10 h-10 sm:w-12 sm:h-12 rounded-full bg-slate-800 hover:bg-cyan-950 border border-slate-700 hover:border-cyan-500/80 text-slate-400 hover:text-cyan-400 flex items-center justify-center shadow-lg transition-all active:scale-90"
            >
              <Zap className="w-5 h-5 fill-current" />
            </button>

            {/* View Modal */}
            <button
              type="button"
              onClick={() => onViewDetails(currentJob)}
              aria-label="Job details"
              className="w-10 h-10 sm:w-12 sm:h-12 rounded-full bg-slate-800 hover:bg-blue-950 border border-slate-700 hover:border-blue-500/80 text-slate-400 hover:text-blue-400 flex items-center justify-center shadow-lg transition-all active:scale-90"
            >
              <Info className="w-5 h-5" />
            </button>

            {/* Apply / Right Swipe */}
            <button
              type="button"
              onClick={triggerRightSwipe}
              aria-label="Apply to job"
              className="w-12 h-12 sm:w-14 sm:h-14 rounded-full bg-slate-800 hover:bg-emerald-950 border border-slate-700 hover:border-emerald-500/80 text-slate-400 hover:text-emerald-400 flex items-center justify-center shadow-lg transition-all active:scale-90"
            >
              <Heart className="w-6 h-6 fill-current stroke-[2.5]" />
            </button>
          </div>
        </div>
      </div>

      {/* Swipe Navigation Hints for Mobile/Desktop */}
      <div className="mt-3 text-center text-[11px] text-slate-500 flex items-center justify-center gap-4">
        <span>👈 Swipe Left to Pass</span>
        <span>&bull;</span>
        <span>Swipe Right to Apply 👉</span>
      </div>
    </div>
  );
}
