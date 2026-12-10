'use client';

import React, { useEffect, useRef, useState } from 'react';

export interface Forecast3DPoint {
  date: string;
  displayDate: string;
  isFuture: boolean;
  isToday: boolean;
  value: number;
  lower?: number;
  upper?: number;
  width?: number;
}

interface Props {
  points: Forecast3DPoint[];
  height?: string;
  compact?: boolean;
}

interface Vec3 {
  x: number;
  y: number;
  z: number;
}

interface Projected {
  sx: number;
  sy: number;
  depth: number;
}

const DEFAULT_YAW = 0.66;
const DEFAULT_PITCH = 0.36;
const DEFAULT_ZOOM = 1.0;

function projectPoint(
  p: Vec3,
  yaw: number,
  pitch: number,
  cx: number,
  cy: number,
  scale: number
): Projected {
  const cosY = Math.cos(yaw);
  const sinY = Math.sin(yaw);
  const cosP = Math.cos(pitch);
  const sinP = Math.sin(pitch);

  const x1 = p.x * cosY - p.z * sinY;
  const z1 = p.x * sinY + p.z * cosY;
  const y2 = p.y * cosP - z1 * sinP;
  const z2 = p.y * sinP + z1 * cosP;

  const persp = 20 / (20 + z2);
  return {
    sx: cx + x1 * scale * persp,
    sy: cy - y2 * scale * persp,
    depth: z2,
  };
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function heightToRgb(tRaw: number): [number, number, number] {
  const t = Math.max(0, Math.min(1, tRaw));
  // White, Blue & Orange scientific surface ramp:
  // 0.00 -> Deep Cobalt Blue (#1D4ED8)
  // 0.35 -> Sky Blue (#38BDF8)
  // 0.60 -> Crisp Ice White (#EFF6FF)
  // 0.80 -> Warm Amber (#F59E0B)
  // 1.00 -> Vivid Orange (#EA580C)
  const stops: Array<[number, [number, number, number]]> = [
    [0.0, [29, 78, 216]],
    [0.35, [56, 189, 248]],
    [0.6, [239, 246, 255]],
    [0.8, [245, 158, 11]],
    [1.0, [234, 88, 12]],
  ];

  for (let i = 0; i < stops.length - 1; i += 1) {
    const [t0, c0] = stops[i];
    const [t1, c1] = stops[i + 1];
    if (t >= t0 && t <= t1) {
      const u = (t - t0) / (t1 - t0 || 1);
      return [
        Math.round(lerp(c0[0], c1[0], u)),
        Math.round(lerp(c0[1], c1[1], u)),
        Math.round(lerp(c0[2], c1[2], u)),
      ];
    }
  }
  return [234, 88, 12];
}

function shadeSurfaceColor(
  tHeight: number,
  v00: Vec3,
  v10: Vec3,
  v01: Vec3,
  alpha = 0.95
): string {
  const [r, g, b] = heightToRgb(tHeight);

  // Compute quad normal for subtle directional 3D lighting
  const ax = v10.x - v00.x;
  const ay = v10.y - v00.y;
  const az = v10.z - v00.z;
  const bx = v01.x - v00.x;
  const by = v01.y - v00.y;
  const bz = v01.z - v00.z;

  let nx = ay * bz - az * by;
  let ny = az * bx - ax * bz;
  let nz = ax * by - ay * bx;
  if (ny < 0) {
    nx = -nx;
    ny = -ny;
    nz = -nz;
  }
  const len = Math.hypot(nx, ny, nz) || 1;
  nx /= len;
  ny /= len;
  nz /= len;

  // Normalized light direction from upper-left-front
  const lx = -0.42;
  const ly = 0.82;
  const lz = -0.39;
  const dot = Math.max(0, nx * lx + ny * ly + nz * lz);
  const shade = 0.84 + dot * 0.24;

  const sr = Math.min(255, Math.max(0, Math.round(r * shade)));
  const sg = Math.min(255, Math.max(0, Math.round(g * shade)));
  const sb = Math.min(255, Math.max(0, Math.round(b * shade)));
  return `rgba(${sr}, ${sg}, ${sb}, ${alpha})`;
}

function samplePointAt(points: Forecast3DPoint[], u: number): {
  value: number;
  lower: number;
  upper: number;
} {
  if (points.length === 0) return { value: 0, lower: 0, upper: 0 };
  if (points.length === 1) {
    const p = points[0];
    return {
      value: p.value,
      lower: p.lower ?? p.value * 0.85,
      upper: p.upper ?? p.value * 1.15,
    };
  }
  const scaled = Math.max(0, Math.min(points.length - 1, u * (points.length - 1)));
  const idx0 = Math.floor(scaled);
  const idx1 = Math.min(points.length - 1, idx0 + 1);
  const frac = scaled - idx0;
  const p0 = points[idx0];
  const p1 = points[idx1];
  const v0 = p0.value;
  const v1 = p1.value;
  const l0 = p0.lower ?? v0 * 0.86;
  const l1 = p1.lower ?? v1 * 0.86;
  const u0 = p0.upper ?? v0 * 1.14;
  const u1 = p1.upper ?? v1 * 1.14;
  return {
    value: lerp(v0, v1, frac),
    lower: lerp(l0, l1, frac),
    upper: lerp(u0, u1, frac),
  };
}

/**
 * Computes surface height (kg CO2e) across:
 *   u in [0, 1] -> time horizon (past -> TODAY -> Day +7)
 *   v in [0, 1] -> quantile / regime slice (0 = q05 lower, 0.5 = point forecast, 1 = q95 upper)
 */
function evaluateSurface(points: Forecast3DPoint[], u: number, v: number): number {
  const s = samplePointAt(points, u);
  if (v <= 0.5) {
    const t = v / 0.5;
    return lerp(s.lower, s.value, Math.pow(t, 0.85));
  }
  const t = (v - 0.5) / 0.5;
  return lerp(s.value, s.upper, Math.pow(t, 1.18));
}

export default function ForecastManifold3DCanvas({ points, height, compact = false }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [hoveredDate, setHoveredDate] = useState<string | null>(null);
  const [reducedMotion, setReducedMotion] = useState(false);

  const yawRef = useRef(DEFAULT_YAW);
  const pitchRef = useRef(DEFAULT_PITCH);
  const zoomRef = useRef(DEFAULT_ZOOM);
  const dragRef = useRef<{ active: boolean; x: number; y: number }>({ active: false, x: 0, y: 0 });
  const hitTargetsRef = useRef<Array<{ date: string; x: number; y: number }>>([]);
  const visibleRef = useRef(true);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReducedMotion(mq.matches);
    const handler = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener('change', handler);
    return () => mq.removeEventListener('change', handler);
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || points.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        visibleRef.current = entries[0]?.isIntersecting ?? true;
      },
      { threshold: 0.05 }
    );
    observer.observe(canvas);

    let rafId = 0;
    let lastTime = 0;

    const renderFrame = (ts: number) => {
      if (visibleRef.current && ts - lastTime >= 32) {
        lastTime = ts;
        const rect = canvas.getBoundingClientRect();
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        const w = Math.max(360, Math.floor(rect.width));
        const h = Math.max(360, Math.floor(rect.height));
        if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
          canvas.width = w * dpr;
          canvas.height = h * dpr;
        }
        const ctx = canvas.getContext('2d');
        if (ctx) {
          ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
          ctx.clearRect(0, 0, w, h);

          const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
          const cx = w * 0.43;
          const cy = h * 0.62;
          const scale = Math.min(w * 0.84, h * 1.18) * 0.155 * zoomRef.current;
          const yaw = yawRef.current;
          const pitch = pitchRef.current;

          const minVal = 0;
          const maxVal = Math.max(
            4.0,
            ...points.map((p) => Math.max(p.value, p.upper ?? p.value * 1.15))
          );
          const normY = (v: number) => ((v - minVal) / (maxVal - minVal)) * 2.75;

          const xMin = -3.0;
          const xMax = 3.0;
          const zMin = -2.1;
          const zMax = 2.1;
          const yMax = 2.75;

          // Determine which X wall and Z wall are farthest from camera so walls always stay behind the surface
          const dZMin = projectPoint({ x: 0, y: 1.3, z: zMin }, yaw, pitch, cx, cy, scale).depth;
          const dZMax = projectPoint({ x: 0, y: 1.3, z: zMax }, yaw, pitch, cx, cy, scale).depth;
          const zBack = dZMin >= dZMax ? zMin : zMax;
          const zFront = zBack === zMin ? zMax : zMin;

          const dXMin = projectPoint({ x: xMin, y: 1.3, z: 0 }, yaw, pitch, cx, cy, scale).depth;
          const dXMax = projectPoint({ x: xMax, y: 1.3, z: 0 }, yaw, pitch, cx, cy, scale).depth;
          const xBack = dXMin >= dXMax ? xMin : xMax;
          const xFront = xBack === xMin ? xMax : xMin;

          const gridStroke = isDark ? 'rgba(148, 163, 184, 0.16)' : 'rgba(30, 58, 138, 0.11)';
          const axisStroke = isDark ? 'rgba(241, 245, 249, 0.30)' : 'rgba(15, 23, 42, 0.28)';
          const wallTint = isDark ? 'rgba(17, 24, 39, 0.55)' : 'rgba(241, 245, 249, 0.72)';
          const floorTint = isDark ? 'rgba(15, 23, 42, 0.74)' : 'rgba(226, 232, 240, 0.58)';
          const labelColor = isDark ? '#CBD5E1' : '#1E293B';
          const mutedLabel = isDark ? '#94A3B8' : '#475569';

          // 1. Floor + Two Back Walls
          const drawWallQuad = (v0: Vec3, v1: Vec3, v2: Vec3, v3: Vec3, fill: string) => {
            const p0 = projectPoint(v0, yaw, pitch, cx, cy, scale);
            const p1 = projectPoint(v1, yaw, pitch, cx, cy, scale);
            const p2 = projectPoint(v2, yaw, pitch, cx, cy, scale);
            const p3 = projectPoint(v3, yaw, pitch, cx, cy, scale);
            ctx.beginPath();
            ctx.moveTo(p0.sx, p0.sy);
            ctx.lineTo(p1.sx, p1.sy);
            ctx.lineTo(p2.sx, p2.sy);
            ctx.lineTo(p3.sx, p3.sy);
            ctx.closePath();
            ctx.fillStyle = fill;
            ctx.fill();
            ctx.strokeStyle = axisStroke;
            ctx.lineWidth = 1;
            ctx.stroke();
          };

          drawWallQuad(
            { x: xMin, y: 0, z: zMin },
            { x: xMax, y: 0, z: zMin },
            { x: xMax, y: 0, z: zMax },
            { x: xMin, y: 0, z: zMax },
            floorTint
          );
          drawWallQuad(
            { x: xMin, y: 0, z: zBack },
            { x: xMin, y: yMax, z: zBack },
            { x: xMax, y: yMax, z: zBack },
            { x: xMax, y: 0, z: zBack },
            wallTint
          );
          drawWallQuad(
            { x: xBack, y: 0, z: zMin },
            { x: xBack, y: yMax, z: zMin },
            { x: xBack, y: yMax, z: zMax },
            { x: xBack, y: 0, z: zMax },
            wallTint
          );

          // Wireframe Gridlines on Floor & Back Walls
          ctx.strokeStyle = gridStroke;
          ctx.lineWidth = 1;
          for (const yf of [0.2, 0.4, 0.6, 0.8, 1.0]) {
            const yg = yf * yMax;
            const a = projectPoint({ x: xMin, y: yg, z: zBack }, yaw, pitch, cx, cy, scale);
            const b = projectPoint({ x: xMax, y: yg, z: zBack }, yaw, pitch, cx, cy, scale);
            const c = projectPoint({ x: xBack, y: yg, z: zMin }, yaw, pitch, cx, cy, scale);
            const d = projectPoint({ x: xBack, y: yg, z: zMax }, yaw, pitch, cx, cy, scale);
            ctx.beginPath();
            ctx.moveTo(a.sx, a.sy);
            ctx.lineTo(b.sx, b.sy);
            ctx.moveTo(c.sx, c.sy);
            ctx.lineTo(d.sx, d.sy);
            ctx.stroke();
          }

          for (let i = 1; i < 6; i += 1) {
            const xf = lerp(xMin, xMax, i / 6);
            const t1 = projectPoint({ x: xf, y: yMax, z: zBack }, yaw, pitch, cx, cy, scale);
            const b1 = projectPoint({ x: xf, y: 0, z: zBack }, yaw, pitch, cx, cy, scale);
            const f1 = projectPoint({ x: xf, y: 0, z: zFront }, yaw, pitch, cx, cy, scale);
            ctx.beginPath();
            ctx.moveTo(t1.sx, t1.sy);
            ctx.lineTo(b1.sx, b1.sy);
            ctx.lineTo(f1.sx, f1.sy);
            ctx.stroke();

            const zf = lerp(zMin, zMax, i / 6);
            const t2 = projectPoint({ x: xBack, y: yMax, z: zf }, yaw, pitch, cx, cy, scale);
            const b2 = projectPoint({ x: xBack, y: 0, z: zf }, yaw, pitch, cx, cy, scale);
            const f2 = projectPoint({ x: xFront, y: 0, z: zf }, yaw, pitch, cx, cy, scale);
            ctx.beginPath();
            ctx.moveTo(t2.sx, t2.sy);
            ctx.lineTo(b2.sx, b2.sy);
            ctx.lineTo(f2.sx, f2.sy);
            ctx.stroke();
          }

          // 2. Back-Wall Projected 2D Curves (Horizon Structure & Quantile Skew)
          const wallSlicesV = [
            { v: 0.0, color: '#1D4ED8' },
            { v: 0.25, color: '#2563EB' },
            { v: 0.5, color: '#38BDF8' },
            { v: 0.75, color: '#F59E0B' },
            { v: 1.0, color: '#EA580C' },
          ];
          const nxProj = 32;
          for (const sl of wallSlicesV) {
            ctx.beginPath();
            for (let i = 0; i <= nxProj; i += 1) {
              const u = i / nxProj;
              const val = evaluateSurface(points, u, sl.v);
              const pt = projectPoint(
                { x: lerp(xMin, xMax, u), y: normY(val), z: zBack },
                yaw,
                pitch,
                cx,
                cy,
                scale
              );
              if (i === 0) ctx.moveTo(pt.sx, pt.sy);
              else ctx.lineTo(pt.sx, pt.sy);
            }
            ctx.strokeStyle = sl.color;
            ctx.lineWidth = 1.4;
            ctx.stroke();
          }

          const skewDatesU = [
            { u: 0.0, color: '#1D4ED8' },
            { u: 0.35, color: '#2563EB' },
            { u: 0.6, color: '#38BDF8' },
            { u: 0.85, color: '#F59E0B' },
            { u: 1.0, color: '#EA580C' },
          ];
          const nzProj = 18;
          for (const sd of skewDatesU) {
            ctx.beginPath();
            for (let j = 0; j <= nzProj; j += 1) {
              const v = j / nzProj;
              const val = evaluateSurface(points, sd.u, v);
              const pt = projectPoint(
                { x: xBack, y: normY(val), z: lerp(zMin, zMax, v) },
                yaw,
                pitch,
                cx,
                cy,
                scale
              );
              if (j === 0) ctx.moveTo(pt.sx, pt.sy);
              else ctx.lineTo(pt.sx, pt.sy);
            }
            ctx.strokeStyle = sd.color;
            ctx.lineWidth = 1.4;
            ctx.stroke();
          }

          // Back-wall Headers
          const zWallTitle = projectPoint(
            { x: (xMin + xMax) / 2, y: yMax + 0.18, z: zBack },
            yaw,
            pitch,
            cx,
            cy,
            scale
          );
          ctx.fillStyle = labelColor;
          ctx.font = '600 10.5px Inter, sans-serif';
          ctx.textAlign = 'center';
          ctx.fillText('Horizon Structure', zWallTitle.sx, zWallTitle.sy);

          const xWallTitle = projectPoint(
            { x: xBack, y: yMax + 0.18, z: (zMin + zMax) / 2 },
            yaw,
            pitch,
            cx,
            cy,
            scale
          );
          ctx.fillText('Quantile Skew', xWallTitle.sx, xWallTitle.sy);

          // 3. Continuous 3D Surface Manifold Mesh with Directional Lighting
          const nx = Math.max(28, (points.length - 1) * 3);
          const nz = 16;
          const gridPts: Array<Array<{ proj: Projected; vec: Vec3; val: number }>> = [];

          for (let ix = 0; ix <= nx; ix += 1) {
            const u = ix / nx;
            const row: Array<{ proj: Projected; vec: Vec3; val: number }> = [];
            for (let iz = 0; iz <= nz; iz += 1) {
              const v = iz / nz;
              const val = evaluateSurface(points, u, v);
              const vec: Vec3 = {
                x: lerp(xMin, xMax, u),
                y: normY(val),
                z: lerp(zMin, zMax, v),
              };
              const proj = projectPoint(vec, yaw, pitch, cx, cy, scale);
              row.push({ proj, vec, val });
            }
            gridPts.push(row);
          }

          interface MeshQuad {
            p0: Projected;
            p1: Projected;
            p2: Projected;
            p3: Projected;
            v0: Vec3;
            v1: Vec3;
            v3: Vec3;
            avgVal: number;
            depth: number;
          }
          const quads: MeshQuad[] = [];
          for (let ix = 0; ix < nx; ix += 1) {
            for (let iz = 0; iz < nz; iz += 1) {
              const a = gridPts[ix][iz];
              const b = gridPts[ix + 1][iz];
              const c = gridPts[ix + 1][iz + 1];
              const d = gridPts[ix][iz + 1];
              const avgVal = (a.val + b.val + c.val + d.val) / 4;
              const depth = (a.proj.depth + b.proj.depth + c.proj.depth + d.proj.depth) / 4;
              quads.push({
                p0: a.proj,
                p1: b.proj,
                p2: c.proj,
                p3: d.proj,
                v0: a.vec,
                v1: b.vec,
                v3: d.vec,
                avgVal,
                depth,
              });
            }
          }

          quads.sort((q1, q2) => q2.depth - q1.depth);

          for (const q of quads) {
            const normHeight = (q.avgVal - minVal) / (maxVal - minVal || 1);
            ctx.beginPath();
            ctx.moveTo(q.p0.sx, q.p0.sy);
            ctx.lineTo(q.p1.sx, q.p1.sy);
            ctx.lineTo(q.p2.sx, q.p2.sy);
            ctx.lineTo(q.p3.sx, q.p3.sy);
            ctx.closePath();
            ctx.fillStyle = shadeSurfaceColor(normHeight, q.v0, q.v1, q.v3, 0.95);
            ctx.fill();
            ctx.strokeStyle = isDark ? 'rgba(15, 23, 42, 0.25)' : 'rgba(15, 23, 42, 0.12)';
            ctx.lineWidth = 0.6;
            ctx.stroke();
          }

          // TODAY 3D Cross-Section Highlight on the Surface
          const todayIdx = points.findIndex((p) => p.isToday);
          if (todayIdx >= 0 && points.length > 1) {
            const uToday = todayIdx / (points.length - 1);
            ctx.beginPath();
            for (let iz = 0; iz <= nz; iz += 1) {
              const v = iz / nz;
              const val = evaluateSurface(points, uToday, v);
              const pt = projectPoint(
                { x: lerp(xMin, xMax, uToday), y: normY(val) + 0.025, z: lerp(zMin, zMax, v) },
                yaw,
                pitch,
                cx,
                cy,
                scale
              );
              if (iz === 0) ctx.moveTo(pt.sx, pt.sy);
              else ctx.lineTo(pt.sx, pt.sy);
            }
            ctx.strokeStyle = '#EA580C';
            ctx.lineWidth = 2.2;
            ctx.stroke();
          }

          // Center Forecast Ridge (v = 0.5) & Hit Targets for Hover Inspection
          const pointHits: Array<{ date: string; x: number; y: number }> = [];
          ctx.beginPath();
          points.forEach((p, idx) => {
            const u = points.length <= 1 ? 0 : idx / (points.length - 1);
            const pt = projectPoint(
              { x: lerp(xMin, xMax, u), y: normY(p.value) + 0.025, z: lerp(zMin, zMax, 0.5) },
              yaw,
              pitch,
              cx,
              cy,
              scale
            );
            pointHits.push({ date: p.date, x: pt.sx, y: pt.sy });
            if (idx === 0) ctx.moveTo(pt.sx, pt.sy);
            else ctx.lineTo(pt.sx, pt.sy);
          });
          ctx.strokeStyle = '#0F172A';
          ctx.lineWidth = 1.8;
          ctx.stroke();

          points.forEach((p, idx) => {
            if (p.isToday || hoveredDate === p.date) {
              const t = pointHits[idx];
              ctx.beginPath();
              ctx.arc(t.x, t.y, p.isToday ? 5.2 : 4.6, 0, Math.PI * 2);
              ctx.fillStyle = p.isToday ? '#EA580C' : '#FFFFFF';
              ctx.fill();
              ctx.strokeStyle = '#0F172A';
              ctx.lineWidth = 1.6;
              ctx.stroke();
            }
          });
          hitTargetsRef.current = pointHits;

          // 4. Axis Ticks & Labels
          const yEdgeX = xFront === xMax ? xMax : xMin;
          const yEdgeZ = zBack;
          for (const yf of [0, 0.25, 0.5, 0.75, 1.0]) {
            const val = minVal + yf * (maxVal - minVal);
            const tp = projectPoint(
              { x: yEdgeX, y: yf * yMax, z: yEdgeZ },
              yaw,
              pitch,
              cx,
              cy,
              scale
            );
            ctx.strokeStyle = axisStroke;
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(tp.sx, tp.sy);
            ctx.lineTo(tp.sx + 4, tp.sy);
            ctx.stroke();

            ctx.fillStyle = mutedLabel;
            ctx.font = '600 9.5px JetBrains Mono, monospace';
            ctx.textAlign = 'left';
            ctx.fillText(val.toFixed(1), tp.sx + 7, tp.sy + 3);
          }

          // Date labels along front X edge
          for (let idx = 0; idx < points.length; idx += 1) {
            const p = points[idx];
            if (p.isToday || idx === 0 || idx === points.length - 1 || idx % 3 === 0) {
              const u = points.length <= 1 ? 0 : idx / (points.length - 1);
              const lp = projectPoint(
                { x: lerp(xMin, xMax, u), y: -0.06, z: zFront + (zFront > 0 ? 0.30 : -0.30) },
                yaw,
                pitch,
                cx,
                cy,
                scale
              );
              ctx.fillStyle = p.isToday ? '#EA580C' : mutedLabel;
              ctx.font = p.isToday
                ? '700 9.5px JetBrains Mono, monospace'
                : '500 9px JetBrains Mono, monospace';
              ctx.textAlign = 'center';
              ctx.fillText(p.isToday ? 'TODAY' : p.displayDate, lp.sx, lp.sy + 4);
            }
          }

          // Axis title along X
          const xTitlePos = projectPoint(
            { x: 0, y: -0.14, z: zFront + (zFront > 0 ? 0.62 : -0.62) },
            yaw,
            pitch,
            cx,
            cy,
            scale
          );
          ctx.fillStyle = labelColor;
          ctx.font = '600 10px Inter, sans-serif';
          ctx.textAlign = 'center';
          ctx.fillText('Horizon (Date)', xTitlePos.sx, xTitlePos.sy + 4);

          // Quantile labels along front Z edge
          const zLabels = [
            { v: 0.0, text: 'q05' },
            { v: 0.5, text: 'q50' },
            { v: 1.0, text: 'q95' },
          ];
          for (const zl of zLabels) {
            const zp = projectPoint(
              { x: xFront + (xFront > 0 ? 0.32 : -0.32), y: -0.06, z: lerp(zMin, zMax, zl.v) },
              yaw,
              pitch,
              cx,
              cy,
              scale
            );
            ctx.fillStyle = zl.v === 1.0 ? '#EA580C' : zl.v === 0.0 ? '#1D4ED8' : mutedLabel;
            ctx.font = '600 9.5px JetBrains Mono, monospace';
            ctx.textAlign = 'left';
            ctx.fillText(zl.text, zp.sx, zp.sy + 4);
          }

          // 5. Vertical Colorbar Legend on Far Right
          const cbX = w - 62;
          const cbTop = 28;
          const cbH = h - 86;
          const cbW = 14;
          const grad = ctx.createLinearGradient(0, cbTop, 0, cbTop + cbH);
          grad.addColorStop(0.0, '#EA580C');
          grad.addColorStop(0.2, '#F59E0B');
          grad.addColorStop(0.4, '#EFF6FF');
          grad.addColorStop(0.65, '#38BDF8');
          grad.addColorStop(1.0, '#1D4ED8');
          ctx.fillStyle = grad;
          ctx.fillRect(cbX, cbTop, cbW, cbH);
          ctx.strokeStyle = axisStroke;
          ctx.lineWidth = 1;
          ctx.strokeRect(cbX, cbTop, cbW, cbH);

          ctx.fillStyle = labelColor;
          ctx.font = '600 9.5px Inter, sans-serif';
          ctx.textAlign = 'center';
          ctx.fillText('kg CO₂e', cbX + cbW / 2, cbTop - 10);

          ctx.fillStyle = mutedLabel;
          ctx.font = '600 9px JetBrains Mono, monospace';
          ctx.textAlign = 'left';
          for (const f of [0, 0.25, 0.5, 0.75, 1.0]) {
            const val = maxVal * (1 - f);
            const ty = cbTop + f * cbH;
            ctx.fillText(val.toFixed(1), cbX + cbW + 6, ty + 3);
          }
        }
      }
      rafId = window.requestAnimationFrame(renderFrame);
    };

    rafId = window.requestAnimationFrame(renderFrame);
    return () => {
      window.cancelAnimationFrame(rafId);
      observer.disconnect();
    };
  }, [points, hoveredDate, reducedMotion]);

  const activePoint =
    points.find((p) => p.date === hoveredDate) ?? points.find((p) => p.isToday) ?? points[0];

  return (
    <div className="manifold-wrap">
      {!compact && (
        <div className="manifold-header">
          <div>
            <div className="card-eyebrow">3D CONFORMAL TRAJECTORY MANIFOLD</div>
            <div className="manifold-subtitle">
              Drag to orbit · Scroll to zoom · Continuous 3D horizon × quantile surface with back-wall projections
            </div>
          </div>
          <div className="manifold-controls">
            <span className="pill-badge pill-badge-blue">LOW CO₂e (BLUE)</span>
            <span className="pill-badge pill-badge-amber">PEAK CO₂e (ORANGE)</span>
            <button
              type="button"
              className="btn-secondary btn-xs"
              onClick={() => {
                yawRef.current = DEFAULT_YAW;
                pitchRef.current = DEFAULT_PITCH;
                zoomRef.current = DEFAULT_ZOOM;
              }}
            >
              Reset View
            </button>
          </div>
        </div>
      )}

      <div className="manifold-stage" style={{ height: height ?? 'clamp(420px, 56vh, 540px)' }}>
        <canvas
          ref={canvasRef}
          className="manifold-canvas"
          aria-label="Interactive 3D conformal surface manifold of 7-day carbon forecast with back-wall projections"
          onWheel={(e) => {
            e.preventDefault();
            const delta = e.deltaY > 0 ? -0.06 : 0.06;
            zoomRef.current = Math.max(0.76, Math.min(1.45, zoomRef.current + delta));
          }}
          onPointerDown={(e) => {
            dragRef.current = { active: true, x: e.clientX, y: e.clientY };
          }}
          onPointerMove={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            if (dragRef.current.active) {
              const dx = e.clientX - dragRef.current.x;
              const dy = e.clientY - dragRef.current.y;
              dragRef.current.x = e.clientX;
              dragRef.current.y = e.clientY;
              yawRef.current += dx * 0.01;
              pitchRef.current = Math.max(0.12, Math.min(0.95, pitchRef.current + dy * 0.008));
            } else {
              const mx = e.clientX - rect.left;
              const my = e.clientY - rect.top;
              let closest: string | null = null;
              let bestD = 32;
              for (const t of hitTargetsRef.current) {
                const d = Math.hypot(t.x - mx, t.y - my);
                if (d < bestD) {
                  bestD = d;
                  closest = t.date;
                }
              }
              if (closest !== hoveredDate) setHoveredDate(closest);
            }
          }}
          onPointerUp={() => {
            dragRef.current.active = false;
          }}
          onPointerLeave={() => {
            dragRef.current.active = false;
            setHoveredDate(null);
          }}
        />
        {activePoint && (
          <div className="manifold-inspector tabular-nums">
            <span className="manifold-inspector-title">
              {activePoint.isToday ? `${activePoint.displayDate} (TODAY)` : activePoint.displayDate}
            </span>
            <span>
              {activePoint.isFuture ? 'Predicted' : 'Observed'}: {activePoint.value.toFixed(2)} kg
            </span>
            {activePoint.isFuture &&
              activePoint.lower !== undefined &&
              activePoint.upper !== undefined && (
                <span>
                  90% CQR: [{activePoint.lower.toFixed(2)}, {activePoint.upper.toFixed(2)}] kg (w=
                  {activePoint.width?.toFixed(2)})
                </span>
              )}
          </div>
        )}
      </div>
    </div>
  );
}
