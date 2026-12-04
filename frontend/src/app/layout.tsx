import type { Metadata, Viewport } from 'next';
import { Plus_Jakarta_Sans, JetBrains_Mono } from 'next/font/google';
import { ClerkProvider } from '@clerk/nextjs';
import { Toaster } from 'sonner';
import './globals.css';
import Navigation from '@/components/Navigation';
import ClerkBackendSync from '@/components/ClerkBackendSync';

const plusJakartaSans = Plus_Jakarta_Sans({
  subsets: ['latin'],
  variable: '--font-sans',
  display: 'swap',
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ['latin'],
  variable: '--font-mono',
  display: 'swap',
});

export const metadata: Metadata = {
  title: 'JobOrbit — Autonomous Job Search & Application Workbench',
  description:
    'Save 13+ hours a week with JobOrbit: autonomous multi-source job discovery, 5-check verification, zero-hallucination ATS resume tailoring, and direct founder outreach.',
  icons: {
    icon: '/joborbit-logo.png',
    apple: '/joborbit-logo.png',
  },
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  maximumScale: 5,
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const hasClerk = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);
  const content = (
    <>
      <ClerkBackendSync />
      <Navigation />
      <main className="flex-1 flex flex-col min-w-0 overflow-y-auto pb-16 md:pb-0">
        {children}
      </main>
      <Toaster
        position="bottom-right"
        richColors
        closeButton
        toastOptions={{
          className: 'font-sans text-sm border border-line shadow-dialog',
        }}
      />
    </>
  );

  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`h-full bg-canvas ${plusJakartaSans.variable} ${jetbrainsMono.variable}`}
    >
      <body
        suppressHydrationWarning
        className="h-full flex flex-col md:flex-row overflow-hidden font-sans text-ink bg-canvas antialiased selection:bg-brand-600 selection:text-white"
      >
        {hasClerk ? (
          <ClerkProvider
            signInUrl="/login"
            signUpUrl="/sign-up"
            afterSignOutUrl="/"
            appearance={{
              variables: {
                colorPrimary: '#1D4ED8',
                colorBackground: '#FFFFFF',
                colorForeground: '#141413',
                colorMutedForeground: '#57534E',
                colorInput: '#FFFFFF',
                colorInputForeground: '#141413',
                borderRadius: '0.375rem',
              },
              elements: {
                card: 'shadow-card border border-line rounded-lg',
                formButtonPrimary:
                  'bg-brand-600 hover:bg-brand-700 text-sm font-medium shadow-card',
                socialButtonsBlockButton:
                  'border border-line hover:bg-surface-subtle text-ink text-sm font-medium',
                footerActionLink: 'text-brand-600 hover:text-brand-700 font-medium',
              },
            }}
          >
            {content}
          </ClerkProvider>
        ) : (
          content
        )}
      </body>
    </html>
  );
}
