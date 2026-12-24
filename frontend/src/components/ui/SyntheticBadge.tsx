import React from 'react';

/** Sits beside any figure that came from generated data rather than railway records. */
export function SyntheticBadge() {
  return (
    <span className="rounded border border-amber-500 bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-950">
      Synthetic data
    </span>
  );
}
