import React from 'react';

/**
 * `syntheticOnly` comes from the server. Once a contributed cohort is in the workspace,
 * saying "synthetic fixtures only" would be false in the way that matters most.
 */
export function OperatorBanner({ syntheticOnly = true }: { syntheticOnly?: boolean }) {
  if (!syntheticOnly) {
    return (
      <div
        role="region"
        aria-label="Operator safety and privacy notice"
        className="mb-6 rounded-lg border-2 border-amber-300 bg-amber-50 p-4 text-sm text-amber-900"
      >
        <p className="font-semibold">This workspace holds contributed bookings</p>
        <p className="mt-1">
          <code>JOURNAL_COHORT</code> came from people who consented to research use. Their
          outcomes are self-reported, so approve one only after checking it. Approval here does{' '}
          <strong>not</strong> approve the dataset: that is a separate, signed manifest.
        </p>
      </div>
    );
  }

  return (
    <div
      role="region"
      aria-label="Operator safety and privacy notice"
      className="mb-6 rounded-lg border-2 border-amber-300 bg-amber-50 p-4 text-amber-950 shadow-sm"
    >
      <div className="flex items-start gap-3">
        <span className="mt-0.5 text-xl font-bold" aria-hidden="true">
          ⚠️
        </span>
        <div className="space-y-1 text-sm">
          <p className="font-semibold text-amber-900">
            Local Operator Workbench — Offline Governance Simulation
          </p>
          <p className="text-amber-800">
            This tool operates strictly on local synthetic fixtures. Synthetic rehearsal outcomes
            do <strong>not</strong> represent real railway evidence, and software rehearsal
            success does <strong>not</strong> authorize a real-world pilot.
          </p>
          <p className="text-xs text-amber-700">
            No external APIs, IRCTC services, real participant data, or unauthorized credentials are used.
          </p>
        </div>
      </div>
    </div>
  );
}

