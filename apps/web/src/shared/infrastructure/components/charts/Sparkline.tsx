import React from 'react';

interface SparklineProps {
  data: number[];
  width?: number;
  height?: number;
  color?: string;
  ariaLabel: string;
}

export const Sparkline: React.FC<SparklineProps> = ({ data, width = 100, height = 30, color = 'var(--chart-inflow)', ariaLabel }) => {
  if (data.length < 2) return null;
  
  const min = Math.min(...data);
  const max = Math.max(...data);
  const range = max - min;
  
  const points = data.map((d, i) => {
    const x = (i / (data.length - 1)) * width;
    const y = height - ((d - min) / (range || 1)) * height;
    return `${x},${y}`;
  }).join(' ');

  return (
    <div className="chart-sparkline" role="img" aria-label={ariaLabel}>
      <span className="chart-sr-only">{ariaLabel}: {data.join(', ')}</span>
      <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height}>
        <polyline fill="none" stroke={color} strokeWidth="2" points={points} />
      </svg>
    </div>
  );
};
