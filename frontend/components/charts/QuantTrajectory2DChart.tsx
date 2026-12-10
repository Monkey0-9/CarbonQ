'use client';

import React, { useMemo, useState } from 'react';
import type { Forecast3DPoint } from '../three/ForecastManifold3D';

interface Props {
  points: Forecast3DPoint[];
  height?: number;
}

export function QuantTrajectory2DChart({ points, height = 350 }: Props) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  const computed = useMemo(() => {
    if (points.length === 0) return null;

    const vw = 680;
    const vh = height;
    const padL = 52;
    const padR = 18;
    const padT = 18;
    const padB = 34;
    const plotW = vw - padL - padR;
    const availH = vh - padT - padB;

    // 3-pane QuantStats-style vertical split:
    // Pane 1 (Top):    52% -> Emissions Trajectory + 90% CQR Ribbon
    // Pane 2 (Middle): 24% -> Drawdown vs. Window Peak (shaded area)
    // Pane 3 (Bottom): 24% -> Day-over-Day Delta Bars (Δ kg CO2e)
    const gap = 12;
    const p1Top = padT;
    const p1H = Math.round((availH - gap * 2) * 0.52);
    const p2Top = p1Top + p1H + gap;
    const p2H = Math.round((availH - gap * 2) * 0.24);
    const p3Top = p2Top + p2H + gap;
    const p3H = availH - p1H - p2H - gap * 2;

    const xFor = (i: number) =>
      padL + (points.length <= 1 ? plotW / 2 : (i / (points.length - 1)) * plotW);

    // Pane 1 scale
    const allVals = points.flatMap((p) => [p.value, p.lower ?? p.value, p.upper ?? p.value]);
    let y1Min = Math.min(...allVals);
    let y1Max = Math.max(...allVals);
    if (y1Max - y1Min < 0.8) {
      y1Min = Math.max(0, y1Min - 0.5);
      y1Max += 0.5;
    } else {
      const pad = (y1Max - y1Min) * 0.14;
      y1Min = Math.max(0, y1Min - pad);
      y1Max += pad;
    }
    const y1For = (v: number) => p1Top + p1H - ((v - y1Min) / (y1Max - y1Min || 1)) * p1H;

    // Pane 2: Drawdown / Reduction vs. Rolling Peak (<= 0)
    let rollingPeak = points[0].value;
    const drawdowns = points.map((p) => {
      if (p.value > rollingPeak) rollingPeak = p.value;
      return p.value - rollingPeak; // <= 0
    });
    const minDD = Math.min(-0.5, ...drawdowns);
    const ddRange = Math.abs(minDD) * 1.15 || 1;
    const y2For = (dd: number) => p2Top + (Math.abs(dd) / ddRange) * p2H;

    // Pane 3: Daily Delta (Δ kg CO2e)
    const deltas = points.map((p, i) => (i === 0 ? 0 : p.value - points[i - 1].value));
    const maxAbsDelta = Math.max(0.4, ...deltas.map((d) => Math.abs(d))) * 1.18;
    const p3ZeroY = p3Top + p3H / 2;
    const y3For = (d: number) => p3ZeroY - (d / maxAbsDelta) * (p3H / 2);

    const todayIdx = points.findIndex((p) => p.isToday);
    const firstFutureIdx = points.findIndex((p) => p.isFuture);
    const splitIdx = todayIdx >= 0 ? todayIdx : firstFutureIdx > 0 ? firstFutureIdx - 1 : points.length - 1;

    const observedPts = points
      .slice(0, splitIdx + 1)
      .map((p, i) => ({ x: xFor(i), y: y1For(p.value), p, idx: i }));

    const futurePts = points
      .slice(splitIdx)
      .map((p, offset) => {
        const i = splitIdx + offset;
        return {
          x: xFor(i),
          y: y1For(p.value),
          yLow: y1For(p.lower ?? p.value),
          yHigh: y1For(p.upper ?? p.value),
          p,
          idx: i,
        };
      });

    const ribbonPoints =
      futurePts.length > 1
        ? [
            ...futurePts.map((pt) => `${pt.x},${pt.yHigh}`),
            ...futurePts.slice().reverse().map((pt) => `${pt.x},${pt.yLow}`),
          ].join(' ')
        : '';

    const ddAreaPoints = [
      `${xFor(0)},${p2Top}`,
      ...drawdowns.map((dd, i) => `${xFor(i)},${y2For(dd)}`),
      `${xFor(points.length - 1)},${p2Top}`,
    ].join(' ');

    const ddLinePoints = drawdowns.map((dd, i) => `${xFor(i)},${y2For(dd)}`).join(' ');

    return {
      vw,
      vh,
      padL,
      padR,
      plotW,
      p1Top,
      p1H,
      p2Top,
      p2H,
      p3Top,
      p3H,
      p3ZeroY,
      y1Min,
      y1Max,
      minDD,
      maxAbsDelta,
      xFor,
      y1For,
      y2For,
      y3For,
      drawdowns,
      deltas,
      observedPts,
      futurePts,
      ribbonPoints,
      ddAreaPoints,
      ddLinePoints,
      todayIdx,
    };
  }, [points, height]);

  if (!computed) {
    return (
      <div
        style={{
          height: `${height}px`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontSize: '12px',
          color: 'var(--text-muted)',
        }}
      >
        No trajectory data available.
      </div>
    );
  }

  const activeIdx = hoverIdx !== null ? hoverIdx : computed.todayIdx >= 0 ? computed.todayIdx : points.length - 1;
  const activePt = points[activeIdx];
  const activeDD = computed.drawdowns[activeIdx] ?? 0;
  const activeDelta = computed.deltas[activeIdx] ?? 0;

  return (
    <div style={{ position: 'relative', width: '100%' }}>
      <svg
        viewBox={`0 0 ${computed.vw} ${computed.vh}`}
        role="img"
        aria-label="Observed historical emissions with seven-day predicted values and a 90% conformal interval band"
        style={{ width: '100%', height: `${height}px`, display: 'block', userSelect: 'none' }}
        onMouseMove={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const mx = ((e.clientX - rect.left) / rect.width) * computed.vw;
          let bestIdx = 0;
          let bestDist = Infinity;
          for (let i = 0; i < points.length; i += 1) {
            const d = Math.abs(computed.xFor(i) - mx);
            if (d < bestDist) {
              bestDist = d;
              bestIdx = i;
            }
          }
          setHoverIdx(bestIdx);
        }}
        onMouseLeave={() => setHoverIdx(null)}
      >
        <defs>
          <linearGradient id="quantRibbonGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#2563EB" stopOpacity="0.22" />
            <stop offset="100%" stopColor="#38BDF8" stopOpacity="0.06" />
          </linearGradient>
          <linearGradient id="quantDrawdownGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#EA580C" stopOpacity="0.06" />
            <stop offset="100%" stopColor="#EA580C" stopOpacity="0.26" />
          </linearGradient>
        </defs>

        {/* Vertical gridlines spanning all 3 panes */}
        {points.map((p, i) => {
          if (i !== 0 && i !== points.length - 1 && !p.isToday && i % 2 !== 0) return null;
          const x = computed.xFor(i);
          return (
            <line
              key={`vx-${p.date}-${i}`}
              x1={x}
              y1={computed.p1Top}
              x2={x}
              y2={computed.p3Top + computed.p3H}
              stroke={p.isToday ? 'rgba(234, 88, 12, 0.38)' : 'var(--border-hairline)'}
              strokeWidth={p.isToday ? 1.4 : 1}
              strokeDasharray={p.isToday ? '4 3' : undefined}
            />
          );
        })}

        {/* PANE 1: Emissions Trajectory + CQR Band */}
        {[0, 0.33, 0.66, 1].map((f) => {
          const val = computed.y1Min + f * (computed.y1Max - computed.y1Min);
          const y = computed.y1For(val);
          return (
            <g key={`p1-g-${f}`}>
              <line
                x1={computed.padL}
                y1={y}
                x2={computed.padL + computed.plotW}
                y2={y}
                stroke="var(--border-hairline)"
                strokeWidth="1"
              />
              <text
                x={computed.padL - 7}
                y={y + 3}
                textAnchor="end"
                fontSize="9.5"
                fontFamily="var(--font-mono)"
                fill="var(--text-muted)"
              >
                {val.toFixed(1)}
              </text>
            </g>
          );
        })}

        <text
          x={computed.padL + 6}
          y={computed.p1Top + 11}
          fontSize="9.5"
          fontWeight="700"
          fill="var(--text-secondary)"
        >
          EMISSIONS (kg CO₂e) &amp; 90% CQR BAND
        </text>

        {computed.ribbonPoints && (
          <polygon points={computed.ribbonPoints} fill="url(#quantRibbonGrad)" />
        )}

        {computed.observedPts.length > 1 && (
          <polyline
            points={computed.observedPts.map((pt) => `${pt.x},${pt.y}`).join(' ')}
            fill="none"
            stroke="#1D4ED8"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        )}

        {computed.futurePts.length > 1 && (
          <polyline
            points={computed.futurePts.map((pt) => `${pt.x},${pt.y}`).join(' ')}
            fill="none"
            stroke="#38BDF8"
            strokeWidth="2.2"
            strokeDasharray="5 4"
            strokeLinecap="round"
          />
        )}

        {/* TODAY Marker Badge on Top Edge */}
        {computed.todayIdx >= 0 && (
          <g>
            <rect
              x={computed.xFor(computed.todayIdx) - 22}
              y={computed.p1Top - 1}
              width="44"
              height="14"
              rx="3"
              fill="#EA580C"
            />
            <text
              x={computed.xFor(computed.todayIdx)}
              y={computed.p1Top + 9}
              textAnchor="middle"
              fontSize="8.5"
              fontWeight="700"
              fontFamily="var(--font-mono)"
              fill="#FFFFFF"
            >
              TODAY
            </text>
          </g>
        )}

        {/* PANE 2: Abatement / Drawdown vs Peak */}
        <line
          x1={computed.padL}
          y1={computed.p2Top}
          x2={computed.padL + computed.plotW}
          y2={computed.p2Top}
          stroke="var(--border-strong)"
          strokeWidth="1"
        />
        <line
          x1={computed.padL}
          y1={computed.p2Top + computed.p2H}
          x2={computed.padL + computed.plotW}
          y2={computed.p2Top + computed.p2H}
          stroke="var(--border-hairline)"
          strokeWidth="1"
        />
        <text
          x={computed.padL - 7}
          y={computed.p2Top + 4}
          textAnchor="end"
          fontSize="9"
          fontFamily="var(--font-mono)"
          fill="var(--text-muted)"
        >
          0.0
        </text>
        <text
          x={computed.padL - 7}
          y={computed.p2Top + computed.p2H}
          textAnchor="end"
          fontSize="9"
          fontFamily="var(--font-mono)"
          fill="var(--text-muted)"
        >
          {computed.minDD.toFixed(1)}
        </text>
        <text
          x={computed.padL + 6}
          y={computed.p2Top + 12}
          fontSize="9"
          fontWeight="700"
          fill="#EA580C"
        >
          DRAWDOWN VS. PEAK (kg)
        </text>
        <polygon points={computed.ddAreaPoints} fill="url(#quantDrawdownGrad)" />
        <polyline
          points={computed.ddLinePoints}
          fill="none"
          stroke="#EA580C"
          strokeWidth="1.6"
          strokeLinejoin="round"
        />

        {/* PANE 3: Daily Delta Bars (Δ kg CO2e) */}
        <line
          x1={computed.padL}
          y1={computed.p3ZeroY}
          x2={computed.padL + computed.plotW}
          y2={computed.p3ZeroY}
          stroke="var(--border-strong)"
          strokeWidth="1"
          strokeDasharray="3 3"
        />
        <text
          x={computed.padL - 7}
          y={computed.p3Top + 6}
          textAnchor="end"
          fontSize="8.5"
          fontFamily="var(--font-mono)"
          fill="var(--text-muted)"
        >
          +{computed.maxAbsDelta.toFixed(1)}
        </text>
        <text
          x={computed.padL - 7}
          y={computed.p3ZeroY + 3}
          textAnchor="end"
          fontSize="8.5"
          fontFamily="var(--font-mono)"
          fill="var(--text-muted)"
        >
          0
        </text>
        <text
          x={computed.padL - 7}
          y={computed.p3Top + computed.p3H}
          textAnchor="end"
          fontSize="8.5"
          fontFamily="var(--font-mono)"
          fill="var(--text-muted)"
        >
          -{computed.maxAbsDelta.toFixed(1)}
        </text>
        <text
          x={computed.padL + 6}
          y={computed.p3Top + 11}
          fontSize="9"
          fontWeight="700"
          fill="var(--text-secondary)"
        >
          DAILY DELTA (Δ kg)
        </text>

        {computed.deltas.map((d, i) => {
          const x = computed.xFor(i);
          const yVal = computed.y3For(d);
          const barH = Math.max(1.5, Math.abs(yVal - computed.p3ZeroY));
          const barY = d >= 0 ? computed.p3ZeroY - barH : computed.p3ZeroY;
          const barW = Math.max(4, Math.min(14, (computed.plotW / Math.max(1, points.length)) * 0.48));
          return (
            <rect
              key={`delta-${i}`}
              x={x - barW / 2}
              y={barY}
              width={barW}
              height={barH}
              rx="1.5"
              fill={d >= 0 ? '#F59E0B' : '#2563EB'}
              opacity={activeIdx === i ? 1 : 0.82}
            />
          );
        })}

        {/* Shared X-Axis Date Labels */}
        {points.map((p, i) => {
          if (i !== 0 && i !== points.length - 1 && !p.isToday && i % 2 !== 0) return null;
          return (
            <text
              key={`xl-${p.date}-${i}`}
              x={computed.xFor(i)}
              y={computed.vh - 10}
              textAnchor="middle"
              fontSize="9.5"
              fontFamily="var(--font-mono)"
              fontWeight={p.isToday ? '700' : '500'}
              fill={p.isToday ? '#EA580C' : 'var(--text-muted)'}
            >
              {p.isToday ? 'TODAY' : p.displayDate}
            </text>
          );
        })}

        {/* Synchronized Hover Crosshair */}
        {hoverIdx !== null && (
          <g>
            <line
              x1={computed.xFor(hoverIdx)}
              y1={computed.p1Top}
              x2={computed.xFor(hoverIdx)}
              y2={computed.p3Top + computed.p3H}
              stroke="#0F172A"
              strokeWidth="1"
              strokeDasharray="2 2"
            />
            <circle
              cx={computed.xFor(hoverIdx)}
              cy={computed.y1For(points[hoverIdx].value)}
              r="4.2"
              fill={points[hoverIdx].isFuture ? '#38BDF8' : '#1D4ED8'}
              stroke="#FFFFFF"
              strokeWidth="1.5"
            />
          </g>
        )}
      </svg>

      {activePt && (
        <div
          className="font-mono tabular-nums"
          style={{
            marginTop: '6px',
            display: 'flex',
            flexWrap: 'wrap',
            gap: '14px',
            alignItems: 'center',
            padding: '6px 10px',
            borderRadius: '6px',
            backgroundColor: 'var(--bg-elevated)',
            border: '1px solid var(--border-hairline)',
            fontSize: '11px',
            color: 'var(--text-primary)',
          }}
        >
          <span style={{ fontWeight: 700, color: activePt.isToday ? '#EA580C' : '#1D4ED8' }}>
            {activePt.isToday ? `${activePt.displayDate} (TODAY)` : activePt.displayDate}
          </span>
          <span>
            {activePt.isFuture ? 'Forecast' : 'Observed'}: <strong>{activePt.value.toFixed(2)} kg</strong>
          </span>
          <span style={{ color: '#EA580C' }}>
            Drawdown: <strong>{activeDD.toFixed(2)} kg</strong>
          </span>
          <span style={{ color: activeDelta >= 0 ? '#D97706' : '#2563EB' }}>
            Daily Δ: <strong>{activeDelta >= 0 ? `+${activeDelta.toFixed(2)}` : activeDelta.toFixed(2)} kg</strong>
          </span>
          {activePt.isFuture && activePt.lower !== undefined && activePt.upper !== undefined && (
            <span style={{ color: 'var(--text-secondary)' }}>
              90% CQR: [{activePt.lower.toFixed(2)}, {activePt.upper.toFixed(2)}]
            </span>
          )}
        </div>
      )}
    </div>
  );
}
