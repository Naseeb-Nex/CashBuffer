import React from 'react';
import { bandScale, linearScale } from './math.ts';

interface BarChartProps {
  series: { key: string; label: string; values: number[] }[];
  labels: string[];
  mode: "grouped" | "stacked";
  netLine?: number[];
  ariaLabel: string;
}

export const BarChart: React.FC<BarChartProps> = ({ data, width = 400, height = 200, ariaLabel }) => {
  const max = Math.max(...series.flatMap(s => s.values), 0);
  const min = Math.min(...series.flatMap(s => s.values), 0);
  const yDomain = [min, max];
  if (netLine) {
    yDomain[0] = Math.min(min, ...netLine);
    yDomain[1] = Math.max(max, ...netLine);
  }

  const xScale = bandScale(labels, [0, width]);
  const yScale = linearScale(yDomain, [height, 0]);
  const ticks = niceTicks(yDomain[1] - yDomain[0]);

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
                <th>Value</th>
              </tr>
            </thead>
            <tbody>
              {series.map((s, i) => (
                <tr key={i}>
                  <td>{s.label}</td>
                  {s.values.map((v, j) => (
                    <td key={j}>{v}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height}>
            {series.map((s, i) => (
              s.values.map((v, j) => (
                <rect
                  key={`${i}-${j}`}
                  x={xScale(labels[j]) + (mode === "grouped" ? i * xScale.bandwidth / series.length : 0)}
                  y={yScale(v)}
                  width={xScale.bandwidth / (mode === "grouped" ? 1 : series.length)}
                  height={height - yScale(v)}
                  className={`chart-c${i + 1}`}
                >
                  <title>{`${s.label} ${labels[j]}: ${v}`}</title>
                </rect>
              ))
            ))
            {netLine && (
              <polyline
                points={netLine.map((v, i) => `${xScale(labels[i]) + xScale.bandwidth / 2},${yScale(v)}`).join(' ')}
                className="chart-netline"
              />
            )}
            {ticks.map((tick, i) => (
              <g key={i}>
                <line
                  x1={0}
                  y1={yScale(tick)}
                  x2={width}
                  y2={yScale(tick)}
                  className="chart-gridline"
                />
                <text
                  x={-5}
                  y={yScale(tick)}
                  dy="0.32em"
                  textAnchor="end"
                >
                  {moneyFormatter(tick)}
                </text>
              </g>
            ))}}
          </svg>
        </>
      )}
    </div>
  );
};
