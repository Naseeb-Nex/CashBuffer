export const linearScale = (domain: [number, number], range: [number, number]) => {
  const [dMin, dMax] = domain;
  const [rMin, rMax] = range;
  return (value: number) => {
    if (dMax === dMin) return rMin;
    return rMin + ((value - dMin) * (rMax - rMin)) / (dMax - dMin);
  };
};

export const bandScale = (domain: string[], range: [number, number], padding = 0.1) => {
  const [rMin, rMax] = range;
  const step = (rMax - rMin) / domain.length;
  const bandWidth = step * (1 - padding);
  const gap = step * padding;
  const scale = (value: string) => {
    const index = domain.indexOf(value);
    if (index === -1) return rMin;
    return rMin + index * step + gap / 2;
  };
  (scale as any).bandwidth = bandWidth;
  return Object.assign(scale, { bandwidth: bandWidth });
};

export const niceTicks = (max: number, count: number = 5): number[] => {
  if (max <= 0) return Array.from({ length: count }, () => 0);
  const step = Math.ceil(max / count);
  return Array.from({ length: count }, (_, i) => i * step);
};

export const donutSlices = (values: number[]): { start: number, end: number, share: number }[] => {
  const total = values.reduce((sum, v) => sum + Math.abs(v), 0);
  if (total === 0) return [];
  let current = 0;
  return values.map(v => {
    const absV = Math.abs(v);
    const share = absV / total;
    const start = current;
    current += share;
    return { start, end: current, share };
  });
};

export const arcPath = (cx: number, cy: number, r: number, start: number, end: number): string => {
  const startAngle = start * 2 * Math.PI;
  const endAngle = end * 2 * Math.PI;
  const startX = cx + r * Math.sin(startAngle);
  const startY = cy - r * Math.cos(startAngle);
  const endX = cx + r * Math.sin(endAngle);
  const endY = cy - r * Math.cos(endAngle);
  const largeArc = (end - start) > 0.5 ? 1 : 0;
  return `M ${startX} ${startY} A ${r} ${r} 0 ${largeArc} 1 ${endX} ${endY}`;
};

export const sparklinePath = (values: number[], w: number, h: number): string => {
  if (values.length < 2) return "";
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  return values.map((v, i) => {
    const x = (i / (values.length - 1)) * w;
    const y = h - ((v - min) / range) * h;
    return `${i === 0 ? 'M' : 'L'} ${x} ${y}`;
  }).join(' ');
};

export const heatmapLayout = (year: number, month: number): { day: number, col: number, row: number }[] => {
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const firstDay = new Date(year, month, 1).getDay();
  // Sun=0, Mon=1...
  // Mon-first: Mon=0, Sun=6
  const offset = firstDay === 0 ? 6 : firstDay - 1;
  return Array.from({ length: daysInMonth }, (_, i) => {
    const day = i + 1;
    const pos = offset + i;
    return {
      day,
      col: Math.floor(pos / 7),
      row: pos % 7
    };
  });
};

export const heatLevel = (value: number, allValues: number[]): number => {
  if (allValues.length === 0) return 0;
  if (allValues.every(v => v === 0)) return 0;
  const sorted = [...allValues].sort((a, b) => a - b);
  const q1 = sorted[Math.floor(sorted.length * 0.25)];
  const q2 = sorted[Math.floor(sorted.length * 0.5)];
  const q3 = sorted[Math.floor(sorted.length * 0.75)];
  if (value <= 0) return 0;
  if (value <= q1) return 1;
  if (value <= q2) return 2;
  if (value <= q3) return 3;
  return 4;
};

export const moneyFormatter = (value: number) => {
  const abs = Math.abs(value);
  const sign = value < 0 ? '-' : '';
  if (abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(1)}Cr`;
  if (abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(1)}L`;
  if (abs >= 1e3) return `${sign}₹${(abs / 1e3).toFixed(1)}K`;
  return `${sign}₹${abs}`;
};
