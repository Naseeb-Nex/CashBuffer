import React from 'react';
import { moneyFormatter } from './math.ts';

interface HBarListProps {
  data: { label: string; value: number }[];
  ariaLabel: string;
}

export const HBarList: React.FC<HBarListProps> = ({ data, ariaLabel }) => {
  const max = Math.max(...data.map(d => d.value), 0);

  return (
    <div className="chart-h-bar-list" role="img" aria-label={ariaLabel}>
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
                  <td>{moneyFormatter(d.value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {data.map((d, i) => (
            <div key={i} className="chart-hbar-row" title={`${d.label}: ${moneyFormatter(d.value)}`}>
              <div className="chart-hbar-label">
                <span>{d.label}</span>
                <span>{moneyFormatter(d.value)}</span>
              </div>
              <svg className="chart-hbar-track" viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true">
                <rect
                  className="chart-hbar-fill"
                  x={0}
                  y={0}
                  width={(d.value / (max || 1)) * 100}
                  height={8}
                  rx={4}
                />
              </svg>
            </div>
          ))}
        </>
      )}
    </div>
  );
};
