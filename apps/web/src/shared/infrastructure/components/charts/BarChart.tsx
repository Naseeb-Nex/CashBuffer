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
          <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height}>
            {data.map((d, i) => (
              <rect
                key={i}
                x={xScale(d.label)}
                y={yScale(d.value)}
                width={xScale.bandwidth}
                height={height - yScale(d.value)}
                className="chart-bar"
              >
                <title>{`${d.label}: ${d.value}`}</title>
              </rect>
            ))}
          </svg>
        </>
      )}
    </div>
  );
};
