import React from 'react';
import { bandScale, linearScale, niceTicks, moneyFormatter } from './math.ts';

interface BarChartProps {
  series: { key: string; label: string; values: number[] }[];
  labels: string[];
  mode: "grouped" | "stacked";
  netLine?: number[];
  ariaLabel: string;
}

export const BarChart: React.FC<BarChartProps> = ({ series, labels, mode, netLine, ariaLabel }) => {
  const flattened = series.flatMap(s => s.values);
  let min = Math.min(...flattened, 0);
  let max = Math.max(...flattened, 0);
  if (netLine) {
    min = Math.min(min, ...netLine);
    max = Math.max(max, ...netLine);
  }
  const yDomain: [number, number] = [min, max];
  const width = 400;
  const height = 200;
  const xScale = bandScale(labels, [0, width]);
  const yScale = linearScale(yDomain, [height, 0]);
  const ticks = niceTicks(max - min, 5);

  return (
    <div className="chart-bar-chart" role="img" aria-label={ariaLabel}>
      {series.length === 0 ? (
        <p className="chart-empty">No data</p>
      ) : (
        <>
          <table className="chart-sr-only">
            <thead><tr><th>Label</th>{series.map(s => <th key={s.key}>{s.label}</th>)}</tr></thead>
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
            {ticks.map((t, i) => (
              <line key={i} x1="0" y1={yScale(t)} x2={width} y2={yScale(t)} className="chart-gridline" />
            ))}
            {ticks.map((t, i) => (
              <text key={i} x="0" y={yScale(t)} fontSize="10">{moneyFormatter(t)}</text>
            ))}
            {labels.map((label, j) => {
              let stackedOffset = 0;
              return series.map((s, i) => {
                const v = s.values[j];
                const h = Math.abs(yScale(v) - yScale(0));
                const y = mode === "stacked" ? yScale(stackedOffset + v) : yScale(Math.max(0, v));
                if (mode === "stacked") stackedOffset += v;
                return (
                  <rect
                    key={`${i}-${j}`}
                    x={xScale(label) + (mode === "grouped" ? i * (xScale.bandwidth / series.length) : 0)}
                    y={y}
                    width={xScale.bandwidth / (mode === "grouped" ? series.length : 1)}
                    height={h}
                    className={`chart-c${i + 1}`}
                  >
                    <title>{`${s.label}: ${v}`}</title>
                  </rect>
                );
              });
            })}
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
