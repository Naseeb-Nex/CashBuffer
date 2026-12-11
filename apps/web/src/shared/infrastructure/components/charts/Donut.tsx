import React from 'react';
import { donutSlices } from './math.ts';

interface DonutProps {
  data: { label: string; value: number; color?: string }[];
  size?: number;
  thickness?: number;
  centerLabel?: string;
  ariaLabel: string;
}

const DONUT_PALETTE = [
  'var(--chart-6)', // teal
  'var(--chart-7)', // white
  'var(--chart-2)', // steel blue
  'var(--chart-5)', // pink
  'var(--chart-1)', // sky blue
  'var(--chart-3)', // slate
  'var(--chart-4)', // charcoal
  'var(--chart-8)', // muted grey
];

const halfArcPath = (cx: number, cy: number, r: number, startFrac: number, endFrac: number): string => {
  // Map [0..1] onto [-PI, 0] (left 180deg to right 0deg) for a top half-donut gauge
  const startAngle = Math.PI + startFrac * Math.PI;
  const endAngle = Math.PI + endFrac * Math.PI;
  const startX = cx + r * Math.cos(startAngle);
  const startY = cy + r * Math.sin(startAngle);
  const endX = cx + r * Math.cos(endAngle);
  const endY = cy + r * Math.sin(endAngle);
  return `M ${startX} ${startY} A ${r} ${r} 0 0 1 ${endX} ${endY}`;
};

export const Donut: React.FC<DonutProps> = ({ data, size = 100, thickness = 20, centerLabel, ariaLabel }) => {
  const strokeW = Math.min(thickness, 10);
  const radius = size / 2;
  const arcRadius = radius - strokeW;
  const cy = radius + strokeW * 0.25;
  const viewHeight = Math.round(size * 0.62);
  const slices = donutSlices(data.map(d => d.value));
  const gap = slices.length > 1 ? 0.022 : 0;

  return (
    <div className="chart-donut" role="img" aria-label={ariaLabel}>
      {data.length === 0 ? (
        <p className="chart-empty">No data</p>
      ) : (
        <>
          <table className="chart-sr-only">
            <thead>
              <tr>
                <th>Label</th>
                <th>Value</th>
              </tr>
            </thead>
            <tbody>
              {data.map((d, i) => (
                <tr key={i}>
                  <td>{d.label}</td>
                  <td>{d.value}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <svg viewBox={`0 0 ${size} ${viewHeight}`} width={size} height={viewHeight}>
            <path
              d={halfArcPath(radius, cy, arcRadius, 0, 1)}
              fill="none"
              stroke="rgba(255, 255, 255, 0.06)"
              strokeWidth={strokeW}
              strokeLinecap="round"
            />
            {slices.map((slice, i) => {
              const s = Math.min(slice.start + (i > 0 ? gap / 2 : 0), slice.end);
              const e = Math.max(slice.end - (i < slices.length - 1 ? gap / 2 : 0), s);
              if (e <= s) return null;
              return (
                <path
                  key={i}
                  d={halfArcPath(radius, cy, arcRadius, s, e)}
                  fill="none"
                  stroke={data[i].color ?? DONUT_PALETTE[i % DONUT_PALETTE.length]}
                  strokeWidth={strokeW}
                  strokeLinecap="round"
                >
                  <title>{`${data[i].label}: ${data[i].value}`}</title>
                </path>
              );
            })}
          </svg>
          {centerLabel && (
            <div className="chart-donut-center" style={{ alignItems: 'flex-end', paddingBottom: '4px' }}>
              {centerLabel}
            </div>
          )}
        </>
      )}
    </div>
  );
};
