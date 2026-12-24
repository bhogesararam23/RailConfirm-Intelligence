import React from 'react';
import type { Metadata } from 'next';
import { JournalList } from '@/components/journal/JournalList';

export const metadata: Metadata = {
  title: 'Tracked bookings — RailConfirm Intelligence',
  description: 'Bookings tracked from before their chart was prepared, and what the chart said.',
};

export default function JournalPage() {
  return (
    <div className="mx-auto w-full max-w-4xl">
      <h1 className="text-2xl font-bold text-gray-900">Tracked bookings</h1>
      <p className="mb-5 mt-2 max-w-2xl text-sm text-gray-700">
        Add a status each time you check, then record what the final chart said. The estimate
        beside each passenger is the one given when tracking began.
      </p>
      <JournalList />
    </div>
  );
}
