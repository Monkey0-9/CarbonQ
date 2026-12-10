'use client';

import React, { useEffect, useRef, useState } from 'react';

export interface ManifoldSector {
  key: string;
  label: string;
  baseline: number;
  residual: number;
  lower: number;
  upper: number;
}

interface Props {
  sectors: ManifoldSector[];
  oodStatus?: string;
}

interface Vec3 {
  x: number;
  y: number;
  z: number;
}

function projectPoint(
  p: Vec3,
  yaw: number,
  pitch: number,
  cx: number,
  cy: number,
  scale: number
): { sx: number; sy: number; depth: number } {
  const cosY = Math.cos(yaw);
  const sinY = Math.sin(yaw);
  const cosP = Math.cos(pitch);
  const sinP = Math.sin(pitch);

  const x1 = p.x * cosY - p.z * sinY;
  const z1 = p.x * sinY + p.z * cosY;
  const y2 = p.y * cosP - z1 * sinP;
  const z2 = p.y * sinP + z1 * cosP;

  const persp = 14 / (14 + z2);
  return {
    sx: cx + x1 * scale * persp,
    sy: cy - y2 * scale * persp,
    depth: z2,
  };
}

function drawPrism(
  ctx: CanvasRenderingContext2D,
  x0: number,
  x1: number,
  y0: number,
  y1: number,
  z0: number,
  z1: number,
  yaw: number,
  pitch: number,
  cx: number,
  cy: number,
  scale: number,
  colors: { top: string; left: string; right: string; stroke?: string }
) {
  const corners: Vec3[] = [
    { x: x0, y: y0, z: z0 },
    { x: x1, y: y0, z: z0 },
    { x: x1, y: y0, z: z1 },
    { x: x0, y: y0, z: z1 },
    { x: x0, y: y1, z: z0 },
    { x: x1, y: y1, z: z0 },
    { x: x1, y: y1, z: z1 },
    { x: x0, y: y1, z: z1 },
  ];
  const pts = corners.map((c) => projectPoint(c, yaw, pitch, cx, cy, scale));
  const faces = [
    { idx: [4, 5, 6, 7], color: colors.top },
    { idx: [0, 1, 5, 4], color: colors.left },
    { idx: [1, 2, 6, 5], color: colors.right },
    { idx: [2, 3, 7, 6], color: colors.left },
    { idx: [3, 0, 4, 7], color: colors.right },
  ].map((f) => ({
    ...f,
    avgDepth: f.idx.reduce((s, i) => s + pts[i].depth, 0) / 4,
  }));

  faces.sort((a, b) => b.avgDepth - a.avgDepth);

  for (const face of faces) {
    ctx.beginPath();
    face.idx.forEach((pi, k) => {
      const p = pts[pi];
      if (k === 0) ctx.moveTo(p.sx, p.sy);
      else ctx.lineTo(p.sx, p.sy);
    });
    ctx.closePath();
    ctx.fillStyle = face.color;
    ctx.fill();
    if (colors.stroke) {
      ctx.strokeStyle = colors.stroke;
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  }

  return {
    centerX: (pts[4].sx + pts[6].sx) / 2,
    centerY: (pts[4].sy + pts[6].sy) / 2,
  };
}

export default function EmissionManifoldCanvas({ sectors, oodStatus = 'IN_DISTRIBUTION' }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [viewMode, setViewMode] = useState<'3d' | '2d'>('3d');
  const [hoveredKey, setHoveredKey] = useState<string | null>(null);
  const [reducedMotion, setReducedMotion] = useState(false);

  const yawRef = useRef(0.62);
  const pitchRef = useRef(0.42);
  const zoomRef = useRef(1.0);
  const dragRef = useRef<{ active: boolean; x: number; y: number }>({ active: false, x: 0, y: 0 });
  const hitTargetsRef = useRef<Array<{ key: string; x: number; y: number }>>([]);
  const visibleRef = useRef(true);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReducedMotion(mq.matches);
    if (mq.matches) setViewMode('2d');
    const handler = (e: MediaQueryListEvent) => {
      setReducedMotion(e.matches);
      if (e.matches) setViewMode('2d');
    };
    mq.addEventListener('change', handler);
    return () => mq.removeEventListener('change', handler);
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || viewMode !== '3d') return;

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
        if (!dragRef.current.active && !reducedMotion) {
          yawRef.current += 0.0025;
        }
        const rect = canvas.getBoundingClientRect();
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        const w = Math.max(280, Math.floor(rect.width));
        const h = Math.max(200, Math.floor(rect.height));
        if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
          canvas.width = w * dpr;
          canvas.height = h * dpr;
        }
        const ctx = canvas.getContext('2d');
        if (ctx) {
          ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
          ctx.clearRect(0, 0, w, h);

          const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
          const cx = w / 2;
          const cy = h * 0.57;
          const scale = Math.min(w, h) * 0.215 * zoomRef.current;
          const yaw = yawRef.current;
          const pitch = pitchRef.current;

          // Subtle isometric reference grid
          ctx.strokeStyle = isDark ? 'rgba(148, 163, 184, 0.16)' : 'rgba(30, 58, 138, 0.10)';
          ctx.lineWidth = 1;
          for (let g = -2; g <= 2; g += 1) {
            const pA = projectPoint({ x: g * 1.25, y: 0, z: -2.4 }, yaw, pitch, cx, cy, scale);
            const pB = projectPoint({ x: g * 1.25, y: 0, z: 2.4 }, yaw, pitch, cx, cy, scale);
            ctx.beginPath();
            ctx.moveTo(pA.sx, pA.sy);
            ctx.lineTo(pB.sx, pB.sy);
            ctx.stroke();

            const pC = projectPoint({ x: -2.5, y: 0, z: g * 1.2 }, yaw, pitch, cx, cy, scale);
            const pD = projectPoint({ x: 2.5, y: 0, z: g * 1.2 }, yaw, pitch, cx, cy, scale);
            ctx.beginPath();
            ctx.moveTo(pC.sx, pC.sy);
            ctx.lineTo(pD.sx, pD.sy);
            ctx.stroke();
          }

          const items = sectors.slice(0, 4);
          const maxVal = Math.max(
            2.0,
            ...items.map((s) => Math.max(s.upper, s.baseline + Math.max(0, s.residual)))
          );
          const normH = (v: number) => (v / maxVal) * 2.5;
          const spacing = 1.45;
          const startX = -((items.length - 1) * spacing) / 2;
          const targets: Array<{ key: string; x: number; y: number }> = [];

          // Vertical Y-axis scale guide on back-left edge
          const yAxisX = -2.5;
          const yAxisZ = -2.4;
          const yBot = projectPoint({ x: yAxisX, y: 0, z: yAxisZ }, yaw, pitch, cx, cy, scale);
          const yTop = projectPoint({ x: yAxisX, y: 2.5, z: yAxisZ }, yaw, pitch, cx, cy, scale);
          ctx.strokeStyle = isDark ? 'rgba(241, 245, 249, 0.24)' : 'rgba(15, 23, 42, 0.24)';
          ctx.beginPath();
          ctx.moveTo(yBot.sx, yBot.sy);
          ctx.lineTo(yTop.sx, yTop.sy);
          ctx.stroke();
          for (const f of [0, 0.5, 1.0]) {
            const tp = projectPoint({ x: yAxisX, y: f * 2.5, z: yAxisZ }, yaw, pitch, cx, cy, scale);
            ctx.fillStyle = isDark ? '#94A3B8' : '#475569';
            ctx.font = '600 9px JetBrains Mono, monospace';
            ctx.textAlign = 'right';
            ctx.fillText(`${(maxVal * f).toFixed(1)}`, tp.sx - 6, tp.sy + 3);
          }

          // Painter's sort by rotated depth
          const sorted = items
            .map((s, idx) => {
              const xPos = startX + idx * spacing;
              const proj = projectPoint({ x: xPos, y: 0, z: 0 }, yaw, pitch, cx, cy, scale);
              return { s, xPos, depth: proj.depth };
            })
            .sort((a, b) => b.depth - a.depth);

          for (const { s, xPos } of sorted) {
            const halfW = 0.38;
            const hBase = Math.max(0.08, normH(s.baseline));
            const isHovered = hoveredKey === s.key;
            const baseStroke = isHovered ? '#38BDF8' : isDark ? 'rgba(255,255,255,0.12)' : 'rgba(15,23,42,0.12)';

            // 1. E_base prism (cool slate-blue)
            const topCenter = drawPrism(
              ctx,
              xPos - halfW,
              xPos + halfW,
              0,
              hBase,
              -halfW,
              halfW,
              yaw,
              pitch,
              cx,
              cy,
              scale,
              {
                top: isDark ? '#60A5FA' : '#3B82F6',
                left: isDark ? '#2563EB' : '#1D4ED8',
                right: isDark ? '#1E40AF' : '#1E3A8A',
                stroke: baseStroke,
              }
            );

            // 2. Bounded residual cap (+orange penalty or -sky-blue reduction)
            const rHeight = normH(Math.abs(s.residual));
            if (rHeight > 0.04) {
              const isPenalty = s.residual >= 0;
              drawPrism(
                ctx,
                xPos - halfW * 0.92,
                xPos + halfW * 0.92,
                hBase,
                hBase + rHeight,
                -halfW * 0.92,
                halfW * 0.92,
                yaw,
                pitch,
                cx,
                cy,
                scale,
                {
                  top: isPenalty ? '#FB923C' : '#38BDF8',
                  left: isPenalty ? '#EA580C' : '#0284C7',
                  right: isPenalty ? '#C2410C' : '#0369A1',
                  stroke: baseStroke,
                }
              );
            }

            // 3. Conformal [q05, q95] translucent blue envelope
            const hLow = Math.max(0.04, normH(s.lower));
            const hHigh = Math.max(hLow + 0.08, normH(s.upper));
            drawPrism(
              ctx,
              xPos - halfW * 1.15,
              xPos + halfW * 1.15,
              hLow,
              hHigh,
              -halfW * 1.15,
              halfW * 1.15,
              yaw,
              pitch,
              cx,
              cy,
              scale,
              {
                top: 'rgba(37, 99, 235, 0.10)',
                left: 'rgba(37, 99, 235, 0.08)',
                right: 'rgba(37, 99, 235, 0.05)',
                stroke: 'rgba(37, 99, 235, 0.45)',
              }
            );

            // Sector label cleanly in front of prism base (never colliding with bar or inspector)
            const lblPos = projectPoint({ x: xPos, y: -0.18, z: halfW + 0.55 }, yaw, pitch, cx, cy, scale);
            ctx.fillStyle = isDark ? '#E2E8F0' : '#0F172A';
            ctx.font = '600 10.5px Inter, sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText(s.label, lblPos.sx, lblPos.sy);

            targets.push({ key: s.key, x: topCenter.centerX, y: topCenter.centerY });
          }
          hitTargetsRef.current = targets;
        }
      }
      rafId = window.requestAnimationFrame(renderFrame);
    };

    rafId = window.requestAnimationFrame(renderFrame);
    return () => {
      window.cancelAnimationFrame(rafId);
      observer.disconnect();
    };
  }, [sectors, viewMode, hoveredKey, reducedMotion]);

  const activeSector = sectors.find((s) => s.key === hoveredKey) ?? sectors[0] ?? null;

  return (
    <div className="manifold-wrap">
      <div className="manifold-header">
        <div>
          <div className="card-eyebrow">SPATIAL EMISSION &amp; CONFORMAL MANIFOLD</div>
          <div className="manifold-subtitle">
            {viewMode === '3d'
              ? 'Drag to orbit · E_base core + R̂ residual cap + [q05, q95] conformal halo'
              : '2D accessible view · E_base vs. bounded residual & 90% conformal band'}
          </div>
        </div>
        <div className="manifold-controls">
          <span
            className={`pill-badge ${oodStatus === 'IN_DISTRIBUTION' ? 'pill-badge-green' : 'pill-badge-amber'}`}
          >
            {oodStatus}
          </span>
          <div className="segmented-control" role="group" aria-label="Manifold view mode">
            <button
              type="button"
              className={`segmented-btn ${viewMode === '3d' ? 'active' : ''}`}
              onClick={() => setViewMode('3d')}
            >
              3D
            </button>
            <button
              type="button"
              className={`segmented-btn ${viewMode === '2d' ? 'active' : ''}`}
              onClick={() => setViewMode('2d')}
            >
              2D
            </button>
          </div>
        </div>
      </div>

      {viewMode === '3d' ? (
        <div className="manifold-stage" style={{ height: '350px' }}>
          <canvas
            ref={canvasRef}
            className="manifold-canvas"
            aria-label="Interactive 3D emission and conformal uncertainty manifold"
            onWheel={(e) => {
              e.preventDefault();
              const delta = e.deltaY > 0 ? -0.06 : 0.06;
              zoomRef.current = Math.max(0.75, Math.min(1.45, zoomRef.current + delta));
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
                pitchRef.current = Math.max(0.15, Math.min(1.05, pitchRef.current + dy * 0.008));
              } else {
                const mx = e.clientX - rect.left;
                const my = e.clientY - rect.top;
                let closest: string | null = null;
                let bestD = 38;
                for (const t of hitTargetsRef.current) {
                  const d = Math.hypot(t.x - mx, t.y - my);
                  if (d < bestD) {
                    bestD = d;
                    closest = t.key;
                  }
                }
                if (closest !== hoveredKey) setHoveredKey(closest);
              }
            }}
            onPointerUp={() => {
              dragRef.current.active = false;
            }}
            onPointerLeave={() => {
              dragRef.current.active = false;
              setHoveredKey(null);
            }}
          />
          {activeSector && (
            <div className="manifold-inspector tabular-nums">
              <span className="manifold-inspector-title">{activeSector.label}</span>
              <span>Base: {activeSector.baseline.toFixed(2)} kg</span>
              <span>
                R̂: {activeSector.residual >= 0 ? '+' : ''}
                {activeSector.residual.toFixed(2)} kg
              </span>
              <span>
                90% CQR: [{activeSector.lower.toFixed(2)}, {activeSector.upper.toFixed(2)}]
              </span>
            </div>
          )}
        </div>
      ) : (
        <div className="manifold-2d-list">
          {sectors.map((s) => (
            <div key={s.key} className="manifold-2d-row">
              <div className="manifold-2d-label">{s.label}</div>
              <div className="manifold-2d-metrics tabular-nums">
                <span className="climate-text-baseline">Base {s.baseline.toFixed(2)}</span>
                <span className={s.residual >= 0 ? 'climate-text-penalty' : 'climate-text-abatement'}>
                  R̂ {s.residual >= 0 ? '+' : ''}
                  {s.residual.toFixed(2)}
                </span>
                <span className="manifold-2d-band">
                  [{s.lower.toFixed(2)} – {s.upper.toFixed(2)}] kg
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
