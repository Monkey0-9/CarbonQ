import React from 'react';

export function LogoIcon() {
  return (
    <div
      style={{
        width: '13px',
        height: '13px',
        backgroundColor: '#0D9488',
        borderRadius: '3px',
        display: 'inline-block',
        flexShrink: 0,
      }}
    />
  );
}

export function OverviewIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
      <rect x="2" y="2" width="16" height="16" rx="4" fill="#F1F5F9" />
      <rect x="5" y="10" width="2.5" height="5" rx="1" fill="#3B82F6" />
      <rect x="8.75" y="6" width="2.5" height="9" rx="1" fill="#10B981" />
      <rect x="12.5" y="8" width="2.5" height="7" rx="1" fill="#6366F1" />
    </svg>
  );
}

export function ActivitiesIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
      <rect x="2" y="2" width="16" height="16" rx="4" fill="#FEF3C7" />
      <path
        d="M10 5L13 9H11V14H9V9H7L10 5Z"
        fill="#D97706"
      />
      <circle cx="10" cy="14.5" r="1.5" fill="#B45309" />
    </svg>
  );
}

export function EmissionsIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
      <rect x="2" y="2" width="16" height="16" rx="4" fill="#F5F3FF" />
      <path
        d="M7 6H13V8L11.5 10V13.5C11.5 14.33 10.83 15 10 15C9.17 15 8.5 14.33 8.5 13.5V10L7 8V6Z"
        fill="#8B5CF6"
      />
      <circle cx="10" cy="12" r="1" fill="#C4B5FD" />
    </svg>
  );
}

export function InsightsIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
      <rect x="2" y="2" width="16" height="16" rx="4" fill="#FEF9C3" />
      <path
        d="M10 5C8.34 5 7 6.34 7 8C7 9.1 7.6 10.05 8.5 10.55V12.5C8.5 12.78 8.72 13 9 13H11C11.28 13 11.5 12.78 11.5 12.5V10.55C12.4 10.05 13 9.1 13 8C13 6.34 11.66 5 10 5Z"
        fill="#EAB308"
      />
      <rect x="9" y="14" width="2" height="1" rx="0.5" fill="#CA8A04" />
    </svg>
  );
}

export function ForecastIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
      <rect x="2" y="2" width="16" height="16" rx="4" fill="#EFF6FF" />
      <path
        d="M5 13L8.5 9.5L11 12L15 7.5"
        stroke="#2563EB"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M12.5 7.5H15V10"
        stroke="#2563EB"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function WhatIfIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
      <rect x="2" y="2" width="16" height="16" rx="4" fill="#FFF7ED" />
      <path
        d="M10 5V15M6 8L10 6L14 8M5 11L7 11M13 11L15 11"
        stroke="#EA580C"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
      <circle cx="6" cy="11" r="1.5" fill="#FB923C" />
      <circle cx="14" cy="11" r="1.5" fill="#FB923C" />
    </svg>
  );
}

export function AssistantIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
      <rect x="2" y="2" width="16" height="16" rx="4" fill="#FDF2F8" />
      <rect x="5.5" y="7.5" width="9" height="7" rx="2" fill="#DB2777" />
      <circle cx="8" cy="10.5" r="1" fill="#FFFFFF" />
      <circle cx="12" cy="10.5" r="1" fill="#FFFFFF" />
      <line x1="10" y1="5.5" x2="10" y2="7.5" stroke="#DB2777" strokeWidth="1.5" />
      <circle cx="10" cy="5.5" r="1" fill="#DB2777" />
    </svg>
  );
}

export function FactorsIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
      <rect x="2" y="2" width="16" height="16" rx="4" fill="#ECFDF5" />
      <path
        d="M5.5 6C5.5 5.45 5.95 5 6.5 5H13.5C14.05 5 14.5 5.45 14.5 6V14C14.5 14.55 14.05 15 13.5 15H6.5C5.95 15 5.5 14.55 5.5 14V6Z"
        fill="#059669"
      />
      <line x1="7.5" y1="8" x2="12.5" y2="8" stroke="#A7F3D0" strokeWidth="1.2" strokeLinecap="round" />
      <line x1="7.5" y1="10.5" x2="12.5" y2="10.5" stroke="#A7F3D0" strokeWidth="1.2" strokeLinecap="round" />
      <line x1="7.5" y1="13" x2="10.5" y2="13" stroke="#A7F3D0" strokeWidth="1.2" strokeLinecap="round" />
    </svg>
  );
}

export function ResearchIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
      <rect x="2" y="2" width="16" height="16" rx="4" fill="#F0FDF4" />
      <path
        d="M8.5 5H11.5M9.5 5V9.5L6.5 14.5C6.1 15.15 6.57 16 7.33 16H12.67C13.43 16 13.9 15.15 13.5 14.5L10.5 9.5V5"
        stroke="#16A34A"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M8 12.5H12" stroke="#86EFAC" strokeWidth="1.2" strokeLinecap="round" />
    </svg>
  );
}

export function SearchIcon({ className = "w-4 h-4" }: { className?: string }) {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <circle cx="11" cy="11" r="8" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </svg>
  );
}

export function CalendarIcon({ className = "w-3.5 h-3.5" }: { className?: string }) {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
      <line x1="16" y1="2" x2="16" y2="6" />
      <line x1="8" y1="2" x2="8" y2="6" />
      <line x1="3" y1="10" x2="21" y2="10" />
    </svg>
  );
}

export function LocationIcon({ className = "w-3.5 h-3.5" }: { className?: string }) {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" />
      <circle cx="12" cy="10" r="3" />
    </svg>
  );
}

export function SettingsIcon({ className = "w-4 h-4" }: { className?: string }) {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z" />
    </svg>
  );
}

export function CheckIcon({ className = "w-4 h-4" }: { className?: string }) {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <polyline points="20 6 9 17 4 12" />
    </svg>
  );
}

export function CloseIcon({ className = "w-4 h-4" }: { className?: string }) {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <line x1="18" y1="6" x2="6" y2="18" />
      <line x1="6" y1="6" x2="18" y2="18" />
    </svg>
  );
}

export function CopyIcon({ className = "w-3.5 h-3.5" }: { className?: string }) {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
    </svg>
  );
}
