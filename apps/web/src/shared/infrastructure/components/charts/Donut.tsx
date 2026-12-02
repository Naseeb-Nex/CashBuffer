import React from 'react';
import { donutSlices, arcPath } from './math.ts';

interface DonutProps {
  data: { label: string; value: number; color?: string }[];
  size?: number;
  thickness?: number;
  centerLabel?: string;
  ariaLabel: string;
}

export const Donut: React.FC<DonutProps> = ({ data, size = 100, thickness = 20, centerLabel, ariaLabel }) => {
  const radius = size / 2;
  const arcRadius = radius - thickness / 2;
  const slices = donutSlices(data.map(d => d.value));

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
          <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size}>
            {slices.map((slice, i) => (
              <path
                key={i}
                d={arcPath(radius, radius, arcRadius, slice.start, slice.end)}
                fill="none"
                stroke={data[i].color ?? `var(--chart-${(i % 8) + 1})`}
                strokeWidth={thickness}
              >
                <title>{`${data[i].label}: ${data[i].value}`}</title>
              </path>
            ))}
          </svg>
          {centerLabel && <div className="chart-donut-center">{centerLabel}</div>}
        </>
      )}
    </div>
  );
};
