import React from 'react';

interface LegendProps {
  items: { label: string; color: string }[];
  ariaLabel?: string;
}

export const Legend: React.FC<LegendProps> = ({ items, ariaLabel }) => {
  const label = ariaLabel ?? (items.length > 0 ? `Legend: ${items.map(i => i.label).join(', ')}` : 'Legend');

  return (
    <div className="chart-legend" role="img" aria-label={label}>
      {items.length === 0 ? (
        <p className="chart-empty">No data</p>
      ) : (
        <>
          <table className="chart-sr-only">
            <thead>
              <tr>
                <th>Label</th>
                <th>Color</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item, i) => (
                <tr key={i}>
                  <td>{item.label}</td>
                  <td>{item.color}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {items.map((item, i) => (
            <div key={i} className="chart-legend-item">
              <svg className="chart-legend-swatch" viewBox="0 0 12 12" width={12} height={12} aria-hidden="true">
                <rect width={12} height={12} rx={2} fill={item.color} />
              </svg>
              <span>{item.label}</span>
            </div>
          ))}
        </>
      )}
    </div>
  );
};
