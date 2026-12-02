import React from 'react';

interface SparklineProps {
  data: number[];
  width?: number;
  height?: number;
  color?: string;
  ariaLabel: string;
}

export const Sparkline: React.FC<SparklineProps> = ({ data, width = 100, height = 30, color = 'var(--chart-inflow)', ariaLabel }) => {
  const min = data.length > 0 ? Math.min(...data) : 0;
  const max = data.length > 0 ? Math.max(...data) : 0;
  const range = max - min;

  const points = data.map((d, i) => {
    const x = data.length > 1 ? (i / (data.length - 1)) * width : 0;
    const y = height - ((d - min) / (range || 1)) * height;
    return `${x},${y}`;
  }).join(' ');

  return (
    <div className="chart-sparkline" role="img" aria-label={ariaLabel}>
      {data.length < 2 ? (
        <p className="chart-empty">No data</p>
      ) : (
        <>
          <table className="chart-sr-only">
            <thead>
              <tr>
                <th>Index</th>
                <th>Value</th>
              </tr>
            </thead>
            <tbody>
              {data.map((d, i) => (
                <tr key={i}>
                  <td>{i + 1}</td>
                  <td>{d}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height}>
            <polyline fill="none" stroke={color} strokeWidth="2" points={points} />
          </svg>
        </>
      )}
    </div>
  );
};
