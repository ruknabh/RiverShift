
const legendItems = [
  { color: "#e74c3c", label: "Erosion zones" },
  { color: "#20a675", label: "Accretion zones" },
  { color: "#3478db", label: "Earlier bankline" },
  { color: "#f39c35", label: "Later bankline" },
  { color: "#8b5cf6", label: "Erosion hotspots" },
];

function MapLegend() {
  return (
    <div className="map-legend">
      <h4>Map Legend</h4>

      {legendItems.map((item) => (
        <div key={item.label} className="map-legend-item">
          <span
            className="map-legend-symbol"
            style={{ backgroundColor: item.color }}
          />
          <span>{item.label}</span>
        </div>
      ))}
    </div>
  );
}

export default MapLegend;
