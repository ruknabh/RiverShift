
import { useEffect } from "react";
import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Popup,
  useMap,
} from "react-leaflet";
import "leaflet/dist/leaflet.css";

// Automatically adjust the map to include all hotspot markers.
function FitHotspots({ hotspots }) {
  const map = useMap();

  useEffect(() => {
    if (!hotspots.length) return;

    const validCoordinates = hotspots
      .filter(
        (item) =>
          Number.isFinite(Number(item.lat)) &&
          Number.isFinite(Number(item.lon))
      )
      .map((item) => [Number(item.lat), Number(item.lon)]);

    if (validCoordinates.length === 0) return;

    // Fit the map around all valid hotspot locations.
    if (validCoordinates.length === 1) {
      map.setView(validCoordinates[0], 12);
    } else {
      map.fitBounds(validCoordinates, {
        padding: [40, 40],
        maxZoom: 12,
      });
    }
  }, [hotspots, map]);

  return null;
}

function HotspotMap({ hotspots = [], reach }) {
  const center = reach
    ? [reach.lat, reach.lon]
    : [26.057444, 89.974746];

  // Keep only hotspot records with valid coordinates.
  const validHotspots = hotspots.filter(
    (item) =>
      Number.isFinite(Number(item.lat)) &&
      Number.isFinite(Number(item.lon))
  );

  return (
    <div className="hotspot-map-wrapper">
      <div className="hotspot-map-heading">
        <div>
          <h3>Geographic Distribution</h3>
          <p>Click a marker to inspect its erosion measurements.</p>
        </div>

        <span>{validHotspots.length} mapped locations</span>
      </div>

      <div className="hotspot-map-container">
        <MapContainer
          center={center}
          zoom={10}
          scrollWheelZoom
          className="hotspot-leaflet-map"
        >
          {/* OpenStreetMap base layer */}
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          <FitHotspots hotspots={validHotspots} />

          {/* Display each hotspot as a clickable marker. */}
          {validHotspots.map((item, index) => (
            <CircleMarker
              key={`${item.transect_id}-${index}`}
              center={[Number(item.lat), Number(item.lon)]}
              radius={8}
              pathOptions={{
                color: "#ffffff",
                weight: 2,
                fillColor: "#dc5d55",
                fillOpacity: 0.9,
              }}
            >
              <Popup>
                <div className="hotspot-popup">
                  <strong>Transect #{item.transect_id}</strong>
                  <p>Bank: {item.bank_side}</p>
                  <p>
                    Maximum erosion:{" "}
                    {Number(item.max_erosion_m).toLocaleString("en-IN")} m
                  </p>
                  {item.avg_shift_m !== undefined && (
                    <p>
                      Average shift:{" "}
                      {Number(item.avg_shift_m).toLocaleString("en-IN")} m
                    </p>
                  )}
                  <p>
                    Coordinates: {Number(item.lat).toFixed(5)},{" "}
                    {Number(item.lon).toFixed(5)}
                  </p>
                </div>
              </Popup>
            </CircleMarker>
          ))}
        </MapContainer>

        {validHotspots.length === 0 && (
          <div className="hotspot-map-empty">
            No hotspot coordinates are available for this selection.
          </div>
        )}
      </div>
    </div>
  );
}

export default HotspotMap;
