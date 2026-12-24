/**
 * Labels for figures computed from generated data (ADR-0053).
 *
 * A demonstration number must never appear without one of these beside it: the same
 * layout shows real estimates, so nothing else on the page tells the two apart.
 */

/** Version prefix the backend requires on every demonstration artifact. */
export const DEMONSTRATION_VERSION_PREFIX = 'demo_';

export const DEMONSTRATION_FALLBACK_NOTICE =
  'SYNTHETIC DEMONSTRATION: this figure was computed from computer-generated bookings, not railway records. Do not use it to make a travel decision.';

/** The history list carries no payload, so the version is the only evidence it has. */
export function isDemonstrationVersion(modelVersion: string): boolean {
  return modelVersion.startsWith(DEMONSTRATION_VERSION_PREFIX);
}
