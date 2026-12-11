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
  let min = 0;
  let max = 0;

  if (mode === "stacked") {
    for (let j = 0; j < labels.length; j++) {
      let posSum = 0;
      let negSum = 0;
      for (const s of series) {
        const v = s.values[j] ?? 0;
        if (v >= 0) posSum += v;
        else negSum += v;
      }
      if (posSum > max) max = posSum;
      if (negSum < min) min = negSum;
    }
  } else {
    const flattened = series.flatMap(s => s.values);
    min = Math.min(...flattened, 0);
    max = Math.max(...flattened, 0);
  }

  if (netLine && netLine.length > 0) {
    min = Math.min(min, ...netLine);
    max = Math.max(max, ...netLine);
  }

  const span = max - min;
  let ticks: number[];
  if (span <= 0) {
    ticks = [0];
  } else {
    const base = niceTicks(span, 4);
    const step = base[1] || Math.ceil(span / 4) || 1;
    const negSteps = min < 0 ? Math.ceil(-min / step) : 0;
    const posSteps = max > 0 ? Math.ceil(max / step) : 0;
    ticks = [];
    for (let k = -negSteps; k <= posSteps; k++) {
      ticks.push(k * step);
    }
  }
  const domainMin = ticks[0] ?? 0;
  const domainMax = ticks[ticks.length - 1] ?? 0;
  const yDomain: [number, number] = [domainMin, domainMax];

  const leftMargin = 44;
  const bottomMargin = 20;
  const topMargin = 14;
  const width = 400;
  const height = 200;
  const plotBottom = height - bottomMargin;
  const xScale = bandScale(labels, [leftMargin, width], 0.22);
  const yScale = linearScale(yDomain, [plotBottom, topMargin]);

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
              <line key={i} x1={leftMargin} y1={yScale(t)} x2={width} y2={yScale(t)} className="chart-gridline" />
            ))}
            {ticks.map((t, i) => (
              <text key={i} x={0} y={yScale(t) - 2} textAnchor="start" className="chart-axis-label">{moneyFormatter(t)}</text>
            ))}
            {labels.map((label, j) => (
              <text
                key={`x-${j}`}
                x={xScale(label) + xScale.bandwidth / 2}
                y={height - 4}
                textAnchor="middle"
                className="chart-axis-label"
              >
                {label}
              </text>
            ))}
            {labels.map((label, j) => {
              let posOffset = 0;
              let negOffset = 0;
              return series.map((s, i) => {
                const v = s.values[j] ?? 0;
                const h = Math.abs(yScale(v) - yScale(0));
                let y: number;
                if (mode === "stacked") {
                  if (v >= 0) {
                    y = yScale(posOffset + v);
                    posOffset += v;
                  } else {
                    y = yScale(negOffset);
                    negOffset += v;
                  }
                } else {
                  y = v >= 0 ? yScale(v) : yScale(0);
                }
                return (
                  <rect
                    key={`${i}-${j}`}
                    x={xScale(label) + (mode === "grouped" ? i * (xScale.bandwidth / series.length) : 0)}
                    y={y}
                    width={xScale.bandwidth / (mode === "grouped" ? series.length : 1)}
                    height={h}
                    rx={5}
                    ry={5}
                    stroke="var(--nm-bg-card)"
                    strokeWidth={1.5}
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
                points={labels.map((l, j) => `${xScale(l) + xScale.bandwidth / 2},${yScale(netLine[j] ?? 0)}`).join(' ')}
              />
            )}
          </svg>
        </>
      )}
    </div>
  );
};
