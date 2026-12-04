import type { Metadata, Viewport } from 'next';
import { Plus_Jakarta_Sans, JetBrains_Mono } from 'next/font/google';
import { Toaster } from 'sonner';
import './globals.css';
import Navigation from '@/components/Navigation';

const plusJakartaSans = Plus_Jakarta_Sans({
  subsets: ['latin'],
  weight: ['400', '500', '600', '700'],
  variable: '--font-sans',
  display: 'swap',
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ['latin'],
  weight: ['400', '500', '600'],
  variable: '--font-mono',
  display: 'swap',
});

export const metadata: Metadata = {
  title: 'AgentHunt — Autonomous Job Search & Application Workbench',
  description: 'Autonomous AI-powered job discovery, verification, ATS resume tailoring, and direct outreach workbench.',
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
  return (
    <html
      lang="en"
      className={`h-full bg-canvas ${plusJakartaSans.variable} ${jetbrainsMono.variable}`}
    >
      <body className="h-full flex flex-col md:flex-row overflow-hidden font-sans text-ink bg-canvas antialiased selection:bg-brand-600 selection:text-white">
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
      </body>
    </html>
  );
}
