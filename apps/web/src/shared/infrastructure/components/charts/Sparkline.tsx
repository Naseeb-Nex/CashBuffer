import React from 'react';

interface SparklineProps {
  data: number[];
  width?: number;
  height?: number;
  color?: string;
  ariaLabel: string;
}

export const Sparkline: React.FC<SparklineProps> = ({ data, width = 100, height = 30, color = 'var(--chart-inflow)', ariaLabel }) => {
  const min = data.length > 0 ? Math.min(...data, 0) : 0;
  const max = data.length > 0 ? Math.max(...data) : 0;
  const range = max - min || 1;
  const step = data.length > 0 ? width / data.length : width;
  const barWidth = Math.max(2, step * 0.55);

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
          <svg viewBox={`0 0 ${width} ${height}`} className="chart-svg">
            {data.map((d, i) => {
              const barH = Math.max(3, ((d - min) / range) * (height - 2));
              const x = i * step + (step - barWidth) / 2;
              const y = height - barH;
              return (
                <rect
                  key={i}
                  x={x}
                  y={y}
                  width={barWidth}
                  height={barH}
                  rx={1.5}
                  fill={color}
                  opacity={0.45 + (i / Math.max(data.length - 1, 1)) * 0.55}
                />
              );
            })}
          </svg>
        </>
      )}
    </div>
  );
};
