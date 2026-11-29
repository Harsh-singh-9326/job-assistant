import type { Metadata, Viewport } from 'next';
import './globals.css';
import Navigation from '@/components/Navigation';

export const metadata: Metadata = {
  title: 'Autonomous AI Job Search & Application Agent',
  description: 'Production Autonomous AI-Powered Recruitment Assistant for Cloud, DevOps & Linux Engineers',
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
    <html lang="en" className="h-full bg-slate-50">
      <body className="h-full flex flex-col md:flex-row overflow-hidden text-slate-900 antialiased selection:bg-blue-500 selection:text-white">
        <Navigation />
        <main className="flex-1 flex flex-col min-w-0 overflow-y-auto pb-16 md:pb-0">
          {children}
        </main>
      </body>
    </html>
  );
}
