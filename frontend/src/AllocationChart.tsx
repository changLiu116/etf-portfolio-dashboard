import { useEffect, useRef } from "react";
import type { Allocation } from "./portfolio";

const colors = ["#1764dc", "#ffcf35", "#6aaffb", "#f1a511", "#a8d8ff", "#b9cbe4"];

interface Props {
  allocations: Allocation[];
  holdingCount: number;
}

export default function AllocationChart({ allocations, holdingCount }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const sorted = [...allocations].sort((a, b) => b.value - a.value);
  const visible = sorted.length > 5
    ? [
        ...sorted.slice(0, 5),
        {
          ticker: "Other",
          value: sorted.slice(5).reduce((sum, item) => sum + item.value, 0),
          percent: sorted.slice(5).reduce((sum, item) => sum + item.percent, 0),
        },
      ]
    : sorted;

  useEffect(() => {
    const context = canvasRef.current?.getContext("2d");
    if (!context) return;
    context.clearRect(0, 0, 96, 96);
    let start = -Math.PI / 2;
    visible.forEach((item, index) => {
      const end = start + (item.percent / 100) * Math.PI * 2;
      context.beginPath();
      context.arc(48, 48, 38, start, end);
      context.arc(48, 48, 23, end, start, true);
      context.closePath();
      context.fillStyle = colors[index];
      context.fill();
      start = end;
    });
  }, [visible]);

  return (
    <aside className="allocation" aria-label="Holding allocation">
      <div className="allocation-visual">
        <canvas ref={canvasRef} width={96} height={96} role="img" aria-label="Holdings allocation donut chart" />
        <span className="allocation-center"><strong>{holdingCount}</strong><small>holdings</small></span>
      </div>
      <div className="allocation-legend">
        <h3>Holdings allocation</h3>
        {visible.map((item, index) => (
          <div className="legend-row" key={item.ticker}>
            <span className="legend-swatch" style={{ backgroundColor: colors[index] }} />
            <span>{item.ticker}</span>
            <strong>{item.percent.toFixed(1)}%</strong>
          </div>
        ))}
      </div>
    </aside>
  );
}
