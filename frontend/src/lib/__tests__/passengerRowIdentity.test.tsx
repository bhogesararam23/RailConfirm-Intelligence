import { renderHook } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { usePassengerList } from '@/hooks/usePassengerList';

describe('passenger row identity', () => {
  it('gives the first row the same id on every render, as the server and browser must agree', () => {
    const onServer = renderHook(() => usePassengerList());
    const inBrowser = renderHook(() => usePassengerList());
    expect(inBrowser.result.current.rows[0].rowId).toBe(onServer.result.current.rows[0].rowId);
  });
});
