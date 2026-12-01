import React from 'react';

interface LegendProps {
  items: { label: string; color: string }[];
}

export const Legend: React.FC<LegendProps> = ({ items }) => (
  <div className="chart-legend" style={{ display: 'flex', gap: '16px' }}>
    {items.map((item, i) => (
      <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        <div style={{ width: '12px', height: '12px', background: item.color }} />
        <span>{item.label}</span>
      </div>
    ))}
  </div>
);
