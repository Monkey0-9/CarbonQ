'use client';

import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';

export const REGION_OPTIONS = [
  { code: 'IN-KA', label: 'Bengaluru, IN' },
  { code: 'IN-DL', label: 'New Delhi, IN' },
  { code: 'IN-MH', label: 'Mumbai, IN' },
  { code: 'US-CA', label: 'San Francisco, US' },
];

interface AppFilterValue {
  selectedDate: string; // ISO YYYY-MM-DD
  region: string;
  setSelectedDate: (date: string) => void;
  setRegion: (region: string) => void;
}

const AppFilterContext = createContext<AppFilterValue | null>(null);

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

export function AppFilterProvider({ children }: { children: React.ReactNode }) {
  const [selectedDate, setSelectedDateState] = useState<string>(todayIso());
  const [region, setRegionState] = useState<string>('IN-KA');

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const storedDate = window.localStorage.getItem('carbonq_filter_date');
    const storedRegion = window.localStorage.getItem('carbonq_filter_region');
    if (storedDate) setSelectedDateState(storedDate);
    if (storedRegion) setRegionState(storedRegion);
  }, []);

  const setSelectedDate = useCallback((date: string) => {
    setSelectedDateState(date);
    if (typeof window !== 'undefined') window.localStorage.setItem('carbonq_filter_date', date);
  }, []);

  const setRegion = useCallback((next: string) => {
    setRegionState(next);
    if (typeof window !== 'undefined') window.localStorage.setItem('carbonq_filter_region', next);
  }, []);

  return (
    <AppFilterContext.Provider value={{ selectedDate, region, setSelectedDate, setRegion }}>
      {children}
    </AppFilterContext.Provider>
  );
}

export function useAppFilter(): AppFilterValue {
  const ctx = useContext(AppFilterContext);
  if (!ctx) throw new Error('useAppFilter must be used inside <AppFilterProvider>');
  return ctx;
}

export function formatDisplayDate(iso: string): string {
  const date = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}
