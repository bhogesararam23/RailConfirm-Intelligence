'use client';

import React, { useEffect, useState } from 'react';
import { checkHealth } from '@/lib/api';

/**
 * Says on every page that this server answers from generated data.
 *
 * Read from the server's own health report rather than a build flag, so a page cannot
 * claim a mode the backend is not in. When health cannot be read nothing is claimed:
 * every demonstration report still carries its own notice.
 */
export function DemonstrationBanner() {
  const [active, setActive] = useState(false);

  useEffect(() => {
    let mounted = true;
    checkHealth()
      .then((health) => {
        if (mounted) setActive(health.demonstration_mode === true);
      })
      .catch(() => {
        // The page that needs the backend reports the failure in its own words.
      });
    return () => {
      mounted = false;
    };
  }, []);

  if (!active) return null;

  return (
    <aside
      aria-label="Demonstration mode"
      className="border-b border-amber-400 bg-amber-100 text-sm text-amber-950"
    >
      <div className="mx-auto max-w-5xl px-4 py-2.5 sm:px-6">
        <strong>Synthetic demonstration.</strong> Every percentage here comes from
        computer-generated bookings, not railway records. Do not plan travel with it.
      </div>
    </aside>
  );
}
