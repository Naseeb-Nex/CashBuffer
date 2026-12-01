import React from 'react';
import { bandScale, linearScale } from './math.ts';

interface BarChartProps {
  data: { label: string; value: number }[];
  width?: number;
  height?: number;
  ariaLabel: string;
}

export const BarChart: React.FC<BarChartProps> = ({ data, width = 400, height = 200, ariaLabel }) => {
  const labels = data.map(d => d.label);
  const values = data.map(d => d.value);
  const max = Math.max(...values, 0);
  
  const xScale = bandScale(labels, [0, width]);
  const yScale = linearScale([0, max], [height, 0]);

  return (
    <div className="chart-bar-chart" role="img" aria-label={ariaLabel}>
      <span className="chart-sr-only">
        {ariaLabel}: {data.map(d => `${d.label}: ${d.value}`).join(', ')}
      </span>
      <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height}>
        {data.map((d, i) => (
          <rect
            key={i}
            x={xScale(d.label)}
            y={yScale(d.value)}
            width={width / data.length * 0.8}
            height={height - yScale(d.value)}
            fill="var(--chart-inflow)"
          />
        ))}
      </svg>
    </div>
  );
};
