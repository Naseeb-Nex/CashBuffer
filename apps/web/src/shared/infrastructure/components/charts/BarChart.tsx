import React from 'react';
import { bandScale, linearScale, niceTicks } from './math.ts';

interface BarChartProps {
  series: { key: string; label: string; values: number[] }[];
  labels: string[];
  mode: "grouped" | "stacked";
  netLine?: number[];
  ariaLabel: string;
}

export const BarChart: React.FC<BarChartProps> = ({ series, labels, mode, netLine, ariaLabel }) => {
  const max = Math.max(...series.flatMap(s => s.values), 0);
  const min = Math.min(...series.flatMap(s => s.values), 0);
  const yDomain: [number, number] = [min, max];
  if (netLine) {
    yDomain[0] = Math.min(min, ...netLine);
    yDomain[1] = Math.max(max, ...netLine);
  }

  const width = 400;
  const height = 200;
  const xScale = bandScale(labels, [0, width]);
  const yScale = linearScale(yDomain, [height, 0]);

  return (
    <div className="chart-bar-chart" role="img" aria-label={ariaLabel}>
      {series.length === 0 ? (
        <p className="chart-empty">No data</p>
      ) : (
        <>
          <table className="chart-sr-only">
            <thead>
              <tr>
                <th>Label</th>
                {series.map(s => <th key={s.key}>{s.label}</th>)}
              </tr>
            </thead>
            <tbody>
              {labels.map((label, j) => (
                <tr key={label}>
                  <td>{label}</td>
                  {series.map((s, i) => <td key={i}>{s.values[j]}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
          <svg viewBox={`0 0 ${width} ${height}`} className="chart-svg">
            {series.map((s, i) => (
              s.values.map((v, j) => (
                <rect
                  key={`${i}-${j}`}
                  x={xScale(labels[j]) + (mode === "grouped" ? i * (xScale.bandwidth / series.length) : 0)}
                  y={yScale(Math.max(0, v))}
                  width={xScale.bandwidth / (mode === "grouped" ? series.length : 1)}
                  height={Math.abs(yScale(v) - yScale(0))}
                  className={`chart-c${i + 1}`}
                >
                  <title>{`${s.label}: ${v}`}</title>
                </rect>
              ))
            ))}
            {netLine && (
              <polyline
                className="chart-netline"
                points={labels.map((l, j) => `${xScale(l) + xScale.bandwidth / 2},${yScale(netLine[j])}`).join(' ')}
              />
            )}
          </svg>
        </>
      )}
    </div>
  );
};
