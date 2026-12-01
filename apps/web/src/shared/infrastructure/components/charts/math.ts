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
  return (value: string) => {
    const index = domain.indexOf(value);
    if (index === -1) return rMin;
    return rMin + index * step + gap / 2;
  };
};

export const moneyFormatter = (value: number) => {
  if (Math.abs(value) >= 100000) {
    return `₹${(value / 100000).toFixed(1)}L`;
  }
  if (Math.abs(value) >= 1000) {
    return `₹${(value / 1000).toFixed(1)}K`;
  }
  return `₹${value}`;
};
