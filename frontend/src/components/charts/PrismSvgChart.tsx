import React, { useMemo, useRef, useState, useEffect } from 'react';

export interface PrismSvgSeries {
  key: string;
  label: string;
  color: string;
  strokeWidth?: number;
  dashArray?: string;
  fillArea?: boolean;
  fillOpacity?: number;
  formatValue?: (value: number, datum: any) => string;
}

export interface PrismSvgReferenceLine {
  y: number;
  label: string;
  color: string;
  dashArray?: string;
  strokeWidth?: number;
  labelPosition?: 'left' | 'right';
}

export interface PrismSvgBand {
  yMin: number;
  yMax: number;
  color: string;
  opacity?: number;
}

export interface PrismSvgChartProps {
  data: Array<Record<string, any>>;
  xKey: string;
  series: PrismSvgSeries[];
  height?: number;
  isLog?: boolean;
  yMinFixed?: number;
  yMaxFixed?: number;
  formatY?: (val: number) => string;
  formatXLabel?: (datum: Record<string, any>) => string;
  referenceLines?: PrismSvgReferenceLine[];
  shadedBand?: PrismSvgBand;
  renderTooltip?: (datum: Record<string, any>) => React.ReactNode;
  ariaLabel?: string;
}

const DEFAULT_MARGIN = { top: 14, right: 16, bottom: 26, left: 56 };

export const PrismSvgChart: React.FC<PrismSvgChartProps> = ({
  data,
  xKey,
  series,
  height = 240,
  isLog = false,
  yMinFixed,
  yMaxFixed,
  formatY = (v) => v.toLocaleString(undefined, { maximumFractionDigits: 2 }),
  formatXLabel,
  referenceLines = [],
  shadedBand,
  renderTooltip,
  ariaLabel = 'Editorial financial time series chart',
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState<number>(640);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const uid = React.useId().replace(/[^a-zA-Z0-9_-]/g, '');

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const measure = () => {
      const nextW = Math.floor(el.clientWidth || el.getBoundingClientRect().width || 640);
      if (nextW > 60) setWidth(nextW);
    };
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const innerW = Math.max(120, width - DEFAULT_MARGIN.left - DEFAULT_MARGIN.right);
  const innerH = Math.max(80, height - DEFAULT_MARGIN.top - DEFAULT_MARGIN.bottom);

  const computed = useMemo(() => {
    if (!data || data.length === 0) return null;

    const rawVals: number[] = [];
    for (const row of data) {
      for (const s of series) {
        const v = Number(row[s.key]);
        if (Number.isFinite(v)) {
          if (!isLog || v > 0) rawVals.push(v);
        }
      }
    }
    for (const ref of referenceLines) {
      if (Number.isFinite(ref.y) && (!isLog || ref.y > 0)) {
        rawVals.push(ref.y);
      }
    }
    if (rawVals.length === 0) return null;

    let minVal = yMinFixed !== undefined ? yMinFixed : Math.min(...rawVals);
    let maxVal = yMaxFixed !== undefined ? yMaxFixed : Math.max(...rawVals);

    if (isLog) {
      minVal = Math.max(1e-4, minVal);
      maxVal = Math.max(minVal * 1.05, maxVal);
    }

    if (minVal === maxVal) {
      const pad = Math.max(1, Math.abs(minVal) * 0.05);
      minVal = isLog ? Math.max(1e-4, minVal * 0.95) : minVal - pad;
      maxVal = maxVal + pad;
    } else if (yMinFixed === undefined || yMaxFixed === undefined) {
      const span = maxVal - minVal;
      if (yMinFixed === undefined) {
        minVal = isLog ? Math.max(1e-4, minVal * 0.96) : minVal - span * 0.06;
      }
      if (yMaxFixed === undefined) {
        maxVal = isLog ? maxVal * 1.04 : maxVal + span * 0.06;
      }
    }

    const toLog = (v: number) => Math.log10(Math.max(1e-4, v));
    const yToPx = (val: number): number => {
      if (isLog) {
        const lMin = toLog(minVal);
        const lMax = toLog(maxVal);
        const denom = lMax - lMin || 1;
        const ratio = (toLog(Math.max(1e-4, val)) - lMin) / denom;
        return DEFAULT_MARGIN.top + innerH - ratio * innerH;
      }
      const denom = maxVal - minVal || 1;
      const ratio = (val - minVal) / denom;
      return DEFAULT_MARGIN.top + innerH - ratio * innerH;
    };

    const count = data.length;
    const xToPx = (idx: number): number => {
      if (count <= 1) return DEFAULT_MARGIN.left + innerW / 2;
      return DEFAULT_MARGIN.left + (idx / (count - 1)) * innerW;
    };

    const yTickCount = 4;
    const yTicks: Array<{ val: number; y: number }> = [];
    for (let i = 0; i <= yTickCount; i++) {
      const ratio = i / yTickCount;
      let v: number;
      if (isLog) {
        const lMin = toLog(minVal);
        const lMax = toLog(maxVal);
        v = Math.pow(10, lMin + ratio * (lMax - lMin));
      } else {
        v = minVal + ratio * (maxVal - minVal);
      }
      yTicks.push({ val: v, y: yToPx(v) });
    }

    const maxXLabels = width < 440 ? 4 : 6;
    const xStep = Math.max(1, Math.ceil((count - 1) / Math.max(1, maxXLabels - 1)));
    const xTicks: Array<{ idx: number; label: string; x: number }> = [];
    for (let i = 0; i < count; i += xStep) {
      xTicks.push({ idx: i, label: String(data[i]?.[xKey] ?? ''), x: xToPx(i) });
    }
    if (count > 1 && xTicks[xTicks.length - 1]?.idx !== count - 1) {
      const lastX = xToPx(count - 1);
      const prevX = xTicks[xTicks.length - 1]?.x ?? 0;
      if (lastX - prevX > 48) {
        xTicks.push({ idx: count - 1, label: String(data[count - 1]?.[xKey] ?? ''), x: lastX });
      }
    }

    const paths = series.map((s) => {
      const segments: string[] = [];
      const points: Array<{ idx: number; x: number; y: number; val: number }> = [];
      let currentRun: Array<{ x: number; y: number }> = [];

      const flushRun = () => {
        if (currentRun.length >= 2) {
          const d = currentRun
            .map((p, idx) => `${idx === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`)
            .join(' ');
          segments.push(d);
        }
        currentRun = [];
      };

      data.forEach((row, idx) => {
        const raw = row[s.key];
        const v = raw === null || raw === undefined ? NaN : Number(raw);
        if (Number.isFinite(v) && (!isLog || v > 0)) {
          const px = xToPx(idx);
          const py = yToPx(v);
          currentRun.push({ x: px, y: py });
          points.push({ idx, x: px, y: py, val: v });
        } else {
          flushRun();
        }
      });
      flushRun();

      let areaPath = '';
      if (s.fillArea && points.length >= 2) {
        const baseY = yToPx(yMaxFixed === 0 && minVal < 0 ? 0 : minVal);
        const clampedBaseY = Math.max(DEFAULT_MARGIN.top, Math.min(DEFAULT_MARGIN.top + innerH, baseY));
        areaPath =
          points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ') +
          ` L${points[points.length - 1].x.toFixed(1)},${clampedBaseY.toFixed(1)} L${points[0].x.toFixed(1)},${clampedBaseY.toFixed(1)} Z`;
      }

      return { series: s, pathD: segments.join(' '), areaPath, points };
    });

    return { yToPx, xToPx, yTicks, xTicks, paths };
  }, [data, series, xKey, innerW, innerH, isLog, yMinFixed, yMaxFixed, referenceLines, width]);

  if (!computed || !data.length) {
    return null;
  }

  const handlePointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const relX = e.clientX - rect.left - DEFAULT_MARGIN.left;
    const clampedRatio = Math.max(0, Math.min(1, relX / Math.max(1, innerW)));
    const idx = Math.round(clampedRatio * Math.max(0, data.length - 1));
    setHoverIdx(idx);
  };

  const activeDatum = hoverIdx !== null && data[hoverIdx] ? data[hoverIdx] : null;
  const activeX = hoverIdx !== null ? computed.xToPx(hoverIdx) : 0;
  const tooltipPlaceLeft = activeX > width * 0.58;

  return (
    <div ref={containerRef} className="relative w-full select-none" style={{ height }}>
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={ariaLabel}
        className="w-full h-full overflow-visible touch-pan-y"
        onPointerMove={handlePointerMove}
        onPointerLeave={() => setHoverIdx(null)}
      >
        <defs>
          {series
            .filter((s) => s.fillArea)
            .map((s, sIdx) => (
              <linearGradient key={s.key} id={`${uid}-grad-${sIdx}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={s.color} stopOpacity={s.fillOpacity ?? 0.22} />
                <stop offset="95%" stopColor={s.color} stopOpacity={0.0} />
              </linearGradient>
            ))}
        </defs>

        {/* Horizontal Hairline Grid & Y-Axis Labels */}
        {computed.yTicks.map((tick, idx) => (
          <g key={`ytick-${idx}`}>
            <line
              x1={DEFAULT_MARGIN.left}
              x2={DEFAULT_MARGIN.left + innerW}
              y1={tick.y}
              y2={tick.y}
              stroke="var(--border-subtle)"
              strokeDasharray="3 3"
              strokeWidth={1}
            />
            <text
              x={DEFAULT_MARGIN.left - 8}
              y={tick.y + 4}
              textAnchor="end"
              fill="var(--text-muted)"
              fontSize={12}
              className="font-mono tabular-nums"
            >
              {formatY(tick.val)}
            </text>
          </g>
        ))}

        {/* Optional Shaded Band (e.g. Buy Zone Floor..Ceiling) */}
        {shadedBand && Number.isFinite(shadedBand.yMin) && Number.isFinite(shadedBand.yMax) && (
          <rect
            x={DEFAULT_MARGIN.left}
            width={innerW}
            y={Math.min(computed.yToPx(shadedBand.yMax), computed.yToPx(shadedBand.yMin))}
            height={Math.max(
              1,
              Math.abs(computed.yToPx(shadedBand.yMin) - computed.yToPx(shadedBand.yMax))
            )}
            fill={shadedBand.color}
            fillOpacity={shadedBand.opacity ?? 0.08}
          />
        )}

        {/* Horizontal Reference Anchors */}
        {referenceLines.map((ref, idx) => {
          if (!Number.isFinite(ref.y) || (isLog && ref.y <= 0)) return null;
          const ry = computed.yToPx(ref.y);
          if (ry < DEFAULT_MARGIN.top - 12 || ry > DEFAULT_MARGIN.top + innerH + 12) return null;
          const isRight = ref.labelPosition === 'right';
          return (
            <g key={`ref-${idx}`}>
              <line
                x1={DEFAULT_MARGIN.left}
                x2={DEFAULT_MARGIN.left + innerW}
                y1={ry}
                y2={ry}
                stroke={ref.color}
                strokeDasharray={ref.dashArray ?? '3 3'}
                strokeWidth={ref.strokeWidth ?? 1.25}
              />
              <text
                x={isRight ? DEFAULT_MARGIN.left + innerW - 4 : DEFAULT_MARGIN.left + 6}
                y={ry - 4}
                textAnchor={isRight ? 'end' : 'start'}
                fill={ref.color}
                fontSize={12}
                className="font-mono font-medium"
              >
                {ref.label}
              </text>
            </g>
          );
        })}

        {/* Area Fills + Series Lines */}
        {computed.paths.map((item, idx) => {
          const fillIndex = series.filter((s) => s.fillArea).findIndex((s) => s.key === item.series.key);
          return (
            <g key={item.series.key}>
              {item.areaPath && fillIndex >= 0 && (
                <path d={item.areaPath} fill={`url(#${uid}-grad-${fillIndex})`} />
              )}
              {item.pathD && (
                <path
                  d={item.pathD}
                  fill="none"
                  stroke={item.series.color}
                  strokeWidth={item.series.strokeWidth ?? 2}
                  strokeDasharray={item.series.dashArray}
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
              )}
            </g>
          );
        })}

        {/* X-Axis Labels */}
        {computed.xTicks.map((tick) => (
          <text
            key={`xtick-${tick.idx}`}
            x={tick.x}
            y={height - 6}
            textAnchor="middle"
            fill="var(--text-muted)"
            fontSize={12}
            className="font-mono"
          >
            {tick.label}
          </text>
        ))}

        {/* Interactive Crosshair & Series Dots */}
        {hoverIdx !== null && (
          <g>
            <line
              x1={activeX}
              x2={activeX}
              y1={DEFAULT_MARGIN.top}
              y2={DEFAULT_MARGIN.top + innerH}
              stroke="var(--border-ink)"
              strokeDasharray="2 2"
              strokeWidth={1}
            />
            {computed.paths.map((item) => {
              const pt = item.points.find((p) => p.idx === hoverIdx);
              if (!pt) return null;
              return (
                <circle
                  key={`dot-${item.series.key}`}
                  cx={pt.x}
                  cy={pt.y}
                  r={3.5}
                  fill="var(--bg-surface)"
                  stroke={item.series.color}
                  strokeWidth={2}
                />
              );
            })}
          </g>
        )}
      </svg>

      {/* Edge-Clamped Editorial Tooltip */}
      {activeDatum && (
        <div
          className="pointer-events-none absolute top-2 z-20 min-w-[175px] max-w-[260px] rounded-[4px] border border-border-ink bg-surface px-3 py-2 text-xs shadow-md"
          style={{
            left: tooltipPlaceLeft ? undefined : Math.min(width - 200, Math.max(DEFAULT_MARGIN.left + 8, activeX + 10)),
            right: tooltipPlaceLeft ? Math.max(12, width - activeX + 10) : undefined,
            backgroundColor: 'var(--bg-surface)',
            opacity: 1,
          }}
        >
          {renderTooltip ? (
            renderTooltip(activeDatum)
          ) : (
            <div className="space-y-1">
              <div className="font-mono font-semibold text-content-primary border-b border-border-subtle pb-1">
                {formatXLabel ? formatXLabel(activeDatum) : String(activeDatum[xKey] ?? '')}
              </div>
              {series.map((s) => {
                const raw = activeDatum[s.key];
                const num = raw === null || raw === undefined ? NaN : Number(raw);
                if (!Number.isFinite(num)) return null;
                return (
                  <div key={s.key} className="flex items-center justify-between gap-3 font-mono text-xs">
                    <span className="text-content-secondary">{s.label}</span>
                    <span className="font-semibold" style={{ color: s.color }}>
                      {s.formatValue ? s.formatValue(num, activeDatum) : formatY(num)}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
