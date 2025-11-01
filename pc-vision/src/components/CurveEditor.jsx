import React, { useState } from "react";

export default function CurveEditor({ width, height, points, onChange }) {
  const [dragging, setDragging] = useState(null);

  const handleMouseDown = (e) => {
    const rect = e.target.closest("svg").getBoundingClientRect();
    const x = Math.max(0, Math.min(255, ((e.clientX - rect.left) / rect.width) * 255));
    const y = 255 - Math.max(0, Math.min(255, ((e.clientY - rect.top) / rect.height) * 255));

    const idx = points.findIndex(([px, py]) => Math.abs(px - x) < 10 && Math.abs(py - y) < 10);
    if (idx !== -1) setDragging(idx);
    else {
      const newPoints = [...points, [x, y]].sort((a, b) => a[0] - b[0]);
      onChange(newPoints);
    }
  };

  const handleMouseUp = () => setDragging(null);

  const handleMouseMove = (e) => {
    if (dragging === null) return;
    const rect = e.target.closest("svg").getBoundingClientRect();
    const x = Math.max(0, Math.min(255, ((e.clientX - rect.left) / rect.width) * 255));
    const y = 255 - Math.max(0, Math.min(255, ((e.clientY - rect.top) / rect.height) * 255));
    const newPoints = [...points];
    newPoints[dragging] = [x, y];
    onChange(newPoints.sort((a, b) => a[0] - b[0]));
  };

  const pathData = points
    .map(([x, y], i) =>
      i === 0
        ? `M ${(x / 255) * width},${height - (y / 255) * height}`
        : `L ${(x / 255) * width},${height - (y / 255) * height}`
    )
    .join(" ");

  const gridLines = [];
  for (let i = 0; i <= 255; i += 51) {
    const pos = (i / 255) * width;
    gridLines.push(
      <line key={`v-${i}`} x1={pos} y1={0} x2={pos} y2={height} stroke="#333" strokeWidth="1" />,
      <line key={`h-${i}`} x1={0} y1={height - pos} x2={width} y2={height - pos} stroke="#333" strokeWidth="1" />
    );
  }

  return (
    <svg
      width={width}
      height={height}
      style={{
        background: "#1f2937",
        borderRadius: "12px",
        cursor: "crosshair",
      }}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
    >
      <rect width="100%" height="100%" fill="#1f2937" />
      {gridLines}

      {/* оси */}
      <line x1="0" y1={height} x2={width} y2={height} stroke="#888" strokeWidth="2" />
      <line x1="0" y1="0" x2="0" y2={height} stroke="#888" strokeWidth="2" />

      {/* кривая */}
      <path d={pathData} stroke="#3b82f6" strokeWidth="2" fill="none" />

      {/* точки */}
      {points.map(([x, y], i) => (
        <circle
          key={i}
          cx={(x / 255) * width}
          cy={height - (y / 255) * height}
          r="6"
          fill="#f87171"
          stroke="white"
          strokeWidth="2"
        />
      ))}

      {/* подписи осей */}
      <text x={width / 2 - 20} y={height + 20} fill="#ccc" fontSize="12">
        Яркость входа →
      </text>
      <text
        x="-120"
        y="15"
        transform="rotate(-90)"
        fill="#ccc"
        fontSize="12"
      >
        ↑ Яркость выхода
      </text>
    </svg>
  );
}
