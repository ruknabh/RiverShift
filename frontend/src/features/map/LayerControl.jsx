
const layerOptions = [
  { id: "bankline_a", label: "Earlier bankline" },
  { id: "bankline_b", label: "Later bankline" },
  { id: "erosion_zones", label: "Erosion zones" },
  { id: "accretion_zones", label: "Accretion zones" },
  { id: "hotspots", label: "Hotspots" },
];

function LayerControl({ visibleLayers, onLayerChange }) {
  return (
    <div className="map-layer-control">
      <h4>Map Layers</h4>

      {layerOptions.map((layer) => (
        <label key={layer.id} className="map-layer-option">
          <input
            type="checkbox"
            checked={visibleLayers[layer.id] ?? true}
            onChange={(event) =>
              onLayerChange(layer.id, event.target.checked)
            }
          />

          <span>{layer.label}</span>
        </label>
      ))}
    </div>
  );
}

export default LayerControl;
