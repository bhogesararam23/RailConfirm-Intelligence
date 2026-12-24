'use client';

import React, { useMemo, useState } from 'react';
import { MAX_PASSENGERS } from '@/lib/types';
import type { JourneyInput, PredictionRequest, PredictionTarget } from '@/lib/types';
import { usePassengerList, toPassengerInputs } from '@/hooks/usePassengerList';
import { usePrediction } from '@/hooks/usePrediction';
import { serverFieldToLocalKey, toOffsetIso, validateJourney, validatePassengers } from '@/lib/validation';
import { configuredApiUrl, isLoopbackApi } from '@/lib/api';
import { JourneyForm } from '@/components/prediction/JourneyForm';
import { PassengerList } from '@/components/prediction/PassengerList';
import { PredictionResult } from '@/components/prediction/PredictionResult';
import { TrackBookingPanel } from '@/components/journal/TrackBookingPanel';
import { LoadingSpinner } from '@/components/ui/LoadingSpinner';
import { ErrorBanner } from '@/components/ui/ErrorBanner';

/** Example values so the form is usable immediately. They are labelled as examples. */
const EXAMPLE_JOURNEY: JourneyInput = {
  train_number: '12301',
  journey_date: '',
  boarding_station: 'NDLS',
  destination_station: 'HWH',
  class_code: 'SL',
  quota_code: 'GN',
};

function defaultJourney(): JourneyInput {
  const inSevenDays = new Date(Date.now() + 7 * 86_400_000);
  return {
    ...EXAMPLE_JOURNEY,
    journey_date: inSevenDays.toISOString().slice(0, 10),
  };
}

/** datetime-local default: 24 hours from now, in the viewer's zone. */
function defaultPredictionLocal(): string {
  const when = new Date(Date.now() + 86_400_000);
  const local = new Date(when.getTime() - when.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

interface PresetScenario {
  id: string;
  title: string;
  tag: string;
  journey: Omit<JourneyInput, 'journey_date'>;
  passengers: { original_status: string; current_status: string }[];
}

const PRESET_SCENARIOS: PresetScenario[] = [
  {
    id: 'solo_wl',
    title: 'Solo Waitlist',
    tag: '1 pax · SL / GN',
    journey: {
      train_number: '12301',
      boarding_station: 'NDLS',
      destination_station: 'HWH',
      class_code: 'SL',
      quota_code: 'GN',
    },
    passengers: [{ original_status: 'GNWL/45', current_status: 'GNWL/12' }],
  },
  {
    id: 'family_mixed',
    title: 'Family Mixed WL & RAC',
    tag: '3 pax · 3A / GN',
    journey: {
      train_number: '12952',
      boarding_station: 'MMCT',
      destination_station: 'NDLS',
      class_code: '3A',
      quota_code: 'GN',
    },
    passengers: [
      { original_status: 'RAC 5', current_status: 'CNF' },
      { original_status: 'RAC 6', current_status: 'RAC 1' },
      { original_status: 'GNWL/8', current_status: 'RAC 2' },
    ],
  },
  {
    id: 'high_density',
    title: 'Full Group Booking',
    tag: '6 pax · SL / GN',
    journey: {
      train_number: '12840',
      boarding_station: 'HWH',
      destination_station: 'MAS',
      class_code: 'SL',
      quota_code: 'GN',
    },
    passengers: [
      { original_status: 'GNWL/101', current_status: 'GNWL/25' },
      { original_status: 'GNWL/102', current_status: 'GNWL/26' },
      { original_status: 'GNWL/103', current_status: 'GNWL/27' },
      { original_status: 'GNWL/104', current_status: 'GNWL/28' },
      { original_status: 'GNWL/105', current_status: 'GNWL/29' },
      { original_status: 'GNWL/106', current_status: 'GNWL/30' },
    ],
  },
  {
    id: 'tatkal_wl',
    title: 'Tatkal Quota WL',
    tag: '2 pax · 3A / TQ',
    journey: {
      train_number: '12259',
      boarding_station: 'SDAH',
      destination_station: 'BKN',
      class_code: '3A',
      quota_code: 'TQ',
    },
    passengers: [
      { original_status: 'TQWL/12', current_status: 'TQWL/5' },
      { original_status: 'TQWL/13', current_status: 'TQWL/6' },
    ],
  },
  {
    id: 'unmapped_code',
    title: 'Unmapped status code',
    tag: '1 pax · 3A / TQ',
    journey: {
      train_number: '12259',
      boarding_station: 'SDAH',
      destination_station: 'BKN',
      class_code: '3A',
      quota_code: 'TQ',
    },
    passengers: [{ original_status: 'CKWL/12', current_status: 'CKWL/5' }],
  },
];

export default function HomePage() {
  const [journey, setJourney] = useState<JourneyInput>(defaultJourney);
  const [predictionLocal, setPredictionLocal] = useState<string>(defaultPredictionLocal);
  const [target, setTarget] = useState<PredictionTarget>('final_chart_cnf');
  const [persist, setPersist] = useState(false);
  const [localErrors, setLocalErrors] = useState<Record<string, string>>({});
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  /** The request behind the report on screen, so tracking uses what was actually asked. */
  const [answered, setAnswered] = useState<PredictionRequest | null>(null);
  const [announcement, setAnnouncement] = useState<string>('');

  const {
    rows,
    addRow,
    duplicateRow,
    removeRow,
    updateRow,
    setAllRows,
    resetRows,
    limitReached,
  } = usePassengerList();
  const { state, result, failure, submit, reset } = usePrediction();

  const predictionAt = useMemo(
    () => toOffsetIso(predictionLocal),
    [predictionLocal],
  );

  const mergedErrors = useMemo(
    () => ({ ...localErrors, ...serverErrors }),
    [localErrors, serverErrors],
  );

  const passengerErrorsByIndex = useMemo(() => {
    const grouped: Record<number, Record<string, string>> = {};
    for (const [key, message] of Object.entries(mergedErrors)) {
      const match = key.match(/^passengers\[(\d+)\]\.(.+)$/);
      if (match) {
        const index = Number(match[1]);
        grouped[index] = { ...(grouped[index] ?? {}), [match[2]]: message };
      }
    }
    return grouped;
  }, [mergedErrors]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setServerErrors({});

    const journeyValidation = validateJourney(journey, predictionAt ?? '');
    const passengerValidation = validatePassengers(toPassengerInputs(rows));
    const merged: Record<string, string> = {
      ...journeyValidation.errors,
      ...passengerValidation.errors,
    };

    if (!journeyValidation.isValid || !passengerValidation.isValid || !predictionAt) {
      setLocalErrors(merged);
      return;
    }

    setLocalErrors({});

    const request: PredictionRequest = {
      journey: {
        ...journey,
        train_number: journey.train_number.trim(),
        boarding_station: journey.boarding_station.trim().toUpperCase(),
        destination_station: journey.destination_station.trim().toUpperCase(),
      },
      prediction_at: predictionAt,
      target,
      passengers: toPassengerInputs(rows),
      persist,
    };

    setAnswered(request);
    await submit(request);
  };

  const handleReset = () => {
    reset();
    setLocalErrors({});
    setServerErrors({});
    setAnnouncement('');
    resetRows();
  };

  const applyPreset = (preset: PresetScenario) => {
    // Runs on a click, never while rendering.
    // eslint-disable-next-line react-hooks/purity
    const inSevenDays = new Date(Date.now() + 7 * 86_400_000);
    setJourney({
      ...preset.journey,
      journey_date: inSevenDays.toISOString().slice(0, 10),
    });
    setAllRows(
      preset.passengers.map((p) => ({
        original_status: p.original_status,
        current_status: p.current_status,
        current_status_observed_at: null,
      })),
    );
    setLocalErrors({});
    setServerErrors({});
    setAnnouncement(`Loaded preset scenario: ${preset.title}`);
  };

  /**
   * A 422 carries dotted server field paths. Translating them to form keys marks
   * the input the user has to fix instead of showing one undifferentiated banner.
   */
  const handleDismissFailure = () => {
    reset();
    setServerErrors({});
  };

  React.useEffect(() => {
    if (failure?.kind === 'validation') {
      const mapped: Record<string, string> = {};
      for (const [field, message] of Object.entries(failure.fieldErrors)) {
        const local = serverFieldToLocalKey(field);
        if (local) mapped[local] = message;
      }
      setServerErrors(mapped);
    } else {
      setServerErrors({});
    }
  }, [failure]);

  const statusMessage =
    state === 'loading'
      ? 'Requesting an estimate from the backend…'
      : state === 'error'
        ? 'The request did not succeed.'
        : state === 'success' && result
          ? `Response received: ${result.evidence_coverage} evidence for ${result.passenger_count} passenger(s).`
          : '';

  return (
    <div className="space-y-8">
      <div className="border-b border-gray-200 pb-6">
        <h1 className="text-2xl font-bold tracking-tight text-gray-900 sm:text-3xl">
          Railway confirmation likelihood
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-gray-600">
          Estimates outcomes for Indian Railways waitlist and RAC tickets at final
          chart preparation, from approved local data only. Where the evidence does
          not support an estimate, this page says so instead of showing a number.
        </p>
      </div>

      <p aria-live="polite" role="status" className="sr-only">
        {statusMessage}
      </p>

      {failure && (
        <ErrorBanner
          message={failure.message}
          code={failure.code}
          requestId={failure.requestId}
          onDismiss={handleDismissFailure}
        />
      )}

      {Object.keys(localErrors).length > 0 && state !== 'loading' && (
        <div
          role="alert"
          className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800"
        >
          <p className="font-semibold">Fix these before sending:</p>
          <ul className="mt-1 list-inside list-disc text-xs">
            {Object.entries(localErrors).map(([key, message]) => (
              <li key={key}>{message}</li>
            ))}
          </ul>
        </div>
      )}

      {state === 'success' && result ? (
        <>
          <PredictionResult result={result} onReset={handleReset} />
          {answered && <TrackBookingPanel request={answered} />}
        </>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-6" noValidate>
          <div className="rounded-lg border border-blue-100 bg-blue-50/60 p-4 text-xs text-blue-900">
            <p className="font-semibold text-blue-950">Quick test scenarios:</p>
            <p className="mt-0.5 text-blue-700">
              Load realistic sample journeys and multi-passenger bookings to explore different status combinations:
            </p>
            <div className="mt-2.5 flex flex-wrap gap-2">
              {PRESET_SCENARIOS.map((preset) => (
                <button
                  key={preset.id}
                  type="button"
                  onClick={() => applyPreset(preset)}
                  className="rounded-md border border-blue-200 bg-white px-2.5 py-1 text-xs font-medium text-blue-900 shadow-sm hover:bg-blue-50 focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <span className="font-semibold">{preset.title}</span>{' '}
                  <span className="text-[11px] text-blue-600">({preset.tag})</span>
                </button>
              ))}
            </div>
            {announcement && (
              <p aria-live="polite" className="mt-2 text-xs font-medium text-emerald-800">
                ✓ {announcement}
              </p>
            )}
          </div>

          <JourneyForm
            value={journey}
            predictionLocalValue={predictionLocal}
            target={target}
            onChange={(updates) => setJourney((prev) => ({ ...prev, ...updates }))}
            onPredictionTimeChange={setPredictionLocal}
            onTargetChange={setTarget}
            errors={mergedErrors}
          />

          <PassengerList
            rows={rows}
            onAdd={addRow}
            onDuplicate={duplicateRow}
            onRemove={removeRow}
            onChange={updateRow}
            limitReached={limitReached}
            errors={passengerErrorsByIndex}
          />

          <div className="space-y-3 pt-2">
            <div className="flex items-start gap-2">
              <input
                id="keep-report"
                type="checkbox"
                checked={persist}
                onChange={(event) => setPersist(event.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-2 focus:ring-blue-500 focus:ring-offset-1"
              />
              <label htmlFor="keep-report" className="text-xs text-gray-700">
                Keep this report on this machine so I can reopen it later.
                <span className="block text-[11px] text-gray-500">
                  Storage happens only if this backend has history enabled, and a kept
                  report stops being retrievable after its retention window. The response
                  below says whether it was actually kept.
                </span>
              </label>
            </div>

            <div className="flex flex-col items-start justify-between gap-3 sm:flex-row sm:items-center">
              <span className="text-xs text-gray-500">
                {isLoopbackApi() ? (
                  <>
                    Requests go to {configuredApiUrl()} on this machine only. Nothing is
                    sent to a third-party service.
                  </>
                ) : (
                  <>
                    Requests are sent to the configured backend at{' '}
                    {configuredApiUrl()}, which is not a loopback address. The journey
                    and statuses you enter leave this device.
                  </>
                )}
              </span>
              <button
                type="submit"
                disabled={state === 'loading' || rows.length > MAX_PASSENGERS}
                className="inline-flex items-center gap-2 rounded-md bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:bg-blue-400"
              >
                {state === 'loading' ? (
                  <>
                    <LoadingSpinner size="sm" />
                    Requesting estimate…
                  </>
                ) : (
                  'Request estimate'
                )}
              </button>
            </div>
          </div>
        </form>
      )}
    </div>
  );
}
