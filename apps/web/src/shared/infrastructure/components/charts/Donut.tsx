import React from 'react';

interface DonutProps {
  data: { label: string; value: number; color?: string }[];
  size?: number;
  thickness?: number;
  centerLabel?: string;
  ariaLabel: string;
}

export const Donut: React.FC<DonutProps> = ({ data, size = 100, thickness = 20, centerLabel, ariaLabel }) => {
  const total = data.reduce((sum, d) => sum + d.value, 0);
  let currentAngle = 0;

  const radius = size / 2;
  const innerRadius = radius - thickness;

  const getPath = (startAngle: number, endAngle: number) => {
    const start = {
      x: radius + radius * Math.cos(startAngle),
      y: radius + radius * Math.sin(startAngle)
    };
    const end = {
      x: radius + radius * Math.cos(endAngle),
      y: radius + radius * Math.sin(endAngle)
    };
    const largeArcFlag = endAngle - startAngle > Math.PI ? 1 : 0;
    return `M ${start.x} ${start.y} A ${radius} ${radius} 0 ${largeArcFlag} 1 ${end.x} ${end.y}`;
  };

  return (
    <div className="chart-donut" role="img" aria-label={ariaLabel} style={{ width: size, height: size, position: 'relative' }}>
      <span className="chart-sr-only">
        {ariaLabel}: {data.map(d => `${d.label}: ${d.value}`).join(', ')}
      </span>
      <svg viewBox={`0 0 ${size} ${size}`}>
        {data.map((d, i) => {
          const angle = (d.value / total) * 2 * Math.PI;
          const path = getPath(currentAngle, currentAngle + angle);
          currentAngle += angle;
          return <path key={i} d={path} fill="none" stroke={d.color || 'var(--chart-inflow)'} strokeWidth={thickness} />;
        })}
      </svg>
      {centerLabel && (
        <div style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          {centerLabel}
        </div>
      )}
    </div>
  );
};
