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
      <span className="chart-sr-only">
        {ariaLabel}: {data.map(d => `${d.label}: ${d.value}`).join(', ')}
      </span>
      {data.map((d, i) => (
        <div key={i} style={{ marginBottom: '8px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
            <span>{d.label}</span>
            <span>{moneyFormatter(d.value)}</span>
          </div>
          <div style={{ background: 'var(--border-subtle)', height: '8px', borderRadius: '4px' }}>
            <div style={{ background: 'var(--chart-inflow)', height: '100%', width: `${(d.value / (max || 1)) * 100}%`, borderRadius: '4px' }} />
          </div>
        </div>
      ))}
    </div>
  );
};
