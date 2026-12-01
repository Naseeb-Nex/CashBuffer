import React from 'react';

interface CalendarHeatmapProps {
  data: { date: string; value: number }[];
  ariaLabel: string;
}

export const CalendarHeatmap: React.FC<CalendarHeatmapProps> = ({ data, ariaLabel }) => {
  // Simplification for the month grid logic as requested: 4 quantiles
  const intensities = [0, 1, 2, 3, 4];
  
  return (
    <div className="chart-calendar-heatmap" role="img" aria-label={ariaLabel} style={{ display: 'grid', gridTemplateColumns: 'repeat(7, 1fr)', gap: '4px' }}>
      <span className="chart-sr-only">
        {ariaLabel}: {data.map(d => `${d.date}: ${d.value}`).join(', ')}
      </span>
      {data.map((d, i) => {
        // Simple intensity mapping (0-4)
        const intensity = Math.min(Math.floor(d.value / 10), 4); 
        return (
          <div key={i} title={`${d.date}: ${d.value}`} style={{ width: '16px', height: '16px', background: intensity === 0 ? 'var(--border-subtle)' : 'var(--chart-inflow)', opacity: 0.2 + (intensity * 0.2) }} />
        );
      })}
    </div>
  );
};
