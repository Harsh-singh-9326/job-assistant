'use client';

import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-1 disabled:pointer-events-none disabled:opacity-50 active:translate-y-[0.5px] select-none',
  {
    variants: {
      variant: {
        primary:
          'bg-brand-600 text-white hover:bg-brand-700 shadow-card',
        dark:
          'bg-ink text-white hover:bg-neutral-800 shadow-card',
        secondary:
          'bg-surface-subtle text-ink hover:bg-surface-muted border border-line',
        outline:
          'bg-surface text-ink border border-line hover:bg-surface-subtle hover:border-line-strong shadow-card',
        ghost:
          'text-ink-secondary hover:text-ink hover:bg-surface-subtle',
        danger:
          'bg-rose-600 text-white hover:bg-rose-700 shadow-card',
        'danger-outline':
          'bg-surface text-rose-700 border border-rose-200 hover:bg-rose-50',
        success:
          'bg-emerald-700 text-white hover:bg-emerald-800 shadow-card',
      },
      size: {
        xs: 'h-7 px-2.5 text-xs',
        sm: 'h-8 px-3 text-xs',
        md: 'h-9 px-3.5 text-sm',
        lg: 'h-10 px-4 text-sm',
        icon: 'h-8 w-8 p-0',
      },
    },
    defaultVariants: {
      variant: 'primary',
      size: 'md',
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, type = 'button', ...props }, ref) => {
    return (
      <button
        ref={ref}
        type={type}
        className={cn(buttonVariants({ variant, size }), className)}
        {...props}
      />
    );
  }
);
Button.displayName = 'Button';

export { buttonVariants };
