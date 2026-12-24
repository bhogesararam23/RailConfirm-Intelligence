import type { Metadata } from 'next';
import './globals.css';
import { Header } from '@/components/layout/Header';
import { DemonstrationBanner } from '@/components/layout/DemonstrationBanner';
import { Footer } from '@/components/layout/Footer';

export const metadata: Metadata = {
  title: 'RailConfirm Intelligence — Ticket Confirmation Estimator',
  description:
    'Research-backed, local-first Indian Railways WL/RAC ticket confirmation probability estimation. Abstains where the evidence does not support an estimate.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col justify-between bg-slate-50 text-slate-900 antialiased">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:shadow"
        >
          Skip to main content
        </a>
        <Header />
        <DemonstrationBanner />
        <main id="main" className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6">
          {children}
        </main>
        <Footer />
      </body>
    </html>
  );
}
