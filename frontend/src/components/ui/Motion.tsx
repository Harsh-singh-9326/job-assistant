'use client';

import * as React from 'react';
import {
  motion,
  useSpring,
  useTransform,
  useReducedMotion,
  AnimatePresence,
} from 'framer-motion';
import { cn } from '@/lib/utils';

/**
 * Inspired by motion-primitives AnimatedNumber.
 * Smoothly interpolates numeric KPI values while respecting prefers-reduced-motion.
 */
export function AnimatedNumber({
  value,
  className,
  suffix = '',
  prefix = '',
}: {
  value: number;
  className?: string;
  suffix?: string;
  prefix?: string;
}) {
  const prefersReduced = useReducedMotion();
  const spring = useSpring(0, { mass: 0.6, stiffness: 90, damping: 18 });
  const display = useTransform(spring, (current) =>
    `${prefix}${Math.round(current).toLocaleString()}${suffix}`
  );

  React.useEffect(() => {
    spring.set(Number.isFinite(value) ? value : 0);
  }, [spring, value]);

  if (prefersReduced) {
    return (
      <span className={cn('font-mono tabular-nums', className)}>
        {prefix}
        {Math.round(Number.isFinite(value) ? value : 0).toLocaleString()}
        {suffix}
      </span>
    );
  }

  return (
    <motion.span className={cn('font-mono tabular-nums', className)}>
      {display}
    </motion.span>
  );
}

/**
 * Subtle section / content entrance. Respects prefers-reduced-motion.
 */
export function FadeIn({
  children,
  className,
  delay = 0,
}: {
  children: React.ReactNode;
  className?: string;
  delay?: number;
}) {
  const prefersReduced = useReducedMotion();

  if (prefersReduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18, delay, ease: [0.16, 1, 0.3, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

/**
 * Inspired by motion-primitives TransitionPanel.
 * Clean crossfade between view states (e.g. Grid vs. Tinder Swipe).
 */
export function TransitionPanel({
  activeKey,
  children,
  className,
}: {
  activeKey: string;
  children: React.ReactNode;
  className?: string;
}) {
  const prefersReduced = useReducedMotion();

  if (prefersReduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        key={activeKey}
        initial={{ opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -4 }}
        transition={{ duration: 0.16, ease: 'easeOut' }}
        className={className}
      >
        {children}
      </motion.div>
    </AnimatePresence>
  );
}
