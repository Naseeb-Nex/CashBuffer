import React from 'react';

interface CalendarHeatmapProps {
  data: { date: string; value: number }[];
  ariaLabel: string;
}

export const CalendarHeatmap: React.FC<CalendarHeatmapProps> = ({ data, ariaLabel }) => (
  <div className="chart-calendar-heatmap" role="img" aria-label={ariaLabel}>
    {data.length === 0 ? (
      <p className="chart-empty">No data</p>
    ) : (
      <>
        <table className="chart-sr-only">
          <thead>
            <tr>
              <th>Date</th>
              <th>Value</th>
            </tr>
          </thead>
          <tbody>
            {data.map((d, i) => (
              <tr key={i}>
                <td>{d.date}</td>
                <td>{d.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="chart-heat-grid">
          {data.map((d, i) => {
            const intensity = Math.min(Math.floor(d.value / 10), 4);
            return (
              <div key={i} title={`${d.date}: ${d.value}`} className={`chart-heat-cell chart-heat-${intensity}`} />
            );
          })}
        </div>
      </>
    )}
  </div>
);
