
import {
  MapContainer,
  TileLayer,
  GeoJSON,
  useMap,
} from "react-leaflet";

import L from "leaflet";
import { useEffect } from "react";

// --------------------------------------------------
// 1. GIS LAYER STYLES
// --------------------------------------------------

// Consistent colors for all RiverShift spatial layers.
const layerStyles = {
  bankline_a: {
    color: "#3B82F6",
    weight: 3,
    opacity: 0.95,
  },

  bankline_b: {
    color: "#F59E0B",
    weight: 3,
    opacity: 0.95,
  },

  erosion_zones: {
    color: "#EF4444",
    fillColor: "#EF4444",
    fillOpacity: 0.35,
    weight: 1,
  },

  accretion_zones: {
    color: "#22A06B",
    fillColor: "#22A06B",
    fillOpacity: 0.35,
    weight: 1,
  },
};

// --------------------------------------------------
// 2. MAP VIEWPORT
// --------------------------------------------------

// Move the map when the selected study area changes.
function MapViewport({ center, zoom }) {
  const map = useMap();

  useEffect(() => {
    map.flyTo(center, zoom, {
      duration: 1.2,
    });
  }, [center, zoom, map]);

  return null;
}

// --------------------------------------------------
// 3. AUTOMATIC MAP BOUNDS
// --------------------------------------------------

// Automatically fit the map to all available GeoJSON layers.
function FitLayerBounds({ layers }) {
  const map = useMap();

  useEffect(() => {
    if (!layers) return;

    const featureGroup = L.featureGroup();

    // Add valid GeoJSON layers to calculate their combined extent.
    Object.values(layers).forEach((geoJson) => {
      if (
        geoJson?.type === "FeatureCollection" &&
        Array.isArray(geoJson.features) &&
        geoJson.features.length > 0
      ) {
        featureGroup.addLayer(L.geoJSON(geoJson));
      }
    });

    const bounds = featureGroup.getBounds();

    // Zoom to the available features.
    if (bounds.isValid()) {
      map.fitBounds(bounds, {
        padding: [30, 30],
        maxZoom: 12,
        animate: true,
      });
    }
  }, [layers, map]);

  return null;
}

// --------------------------------------------------
// 4. FEATURE POPUPS
// --------------------------------------------------

// Display feature properties safely when a feature is clicked.
function bindFeaturePopup(feature, layer) {
  const properties = feature.properties || {};

  const container = document.createElement("div");

  const heading = document.createElement("strong");
  heading.textContent = feature.geometry?.type || "Map feature";

  container.appendChild(heading);

  Object.entries(properties).forEach(([key, value]) => {
    const row = document.createElement("div");

    row.textContent = `${key}: ${value}`;

    container.appendChild(row);
  });

  layer.bindPopup(container);
}

// --------------------------------------------------
// 5. EROSION HOTSPOT MARKERS
// --------------------------------------------------

// Render hotspot points as purple circular markers.
function createHotspotMarker(feature, latlng) {
  const marker = L.circleMarker(latlng, {
    radius: 8,
    color: "#7E22CE",
    fillColor: "#9333EA",
    fillOpacity: 0.9,
    weight: 2,
  });

  bindFeaturePopup(feature, marker);

  return marker;
}

// --------------------------------------------------
// 6. MAIN RIVER MAP COMPONENT
// --------------------------------------------------

function RiverMap({
  metadata,
  selectedReach,
  layers,
  visibleLayers,
  baseMap = "street",
}) {
  // Get the selected study area from backend metadata.
  const reach = metadata?.reaches?.[selectedReach];

  // Handle unavailable study area information.
  if (!reach) {
    return (
      <div className="map-error">
        Study area not found.
      </div>
    );
  }

  // Leaflet expects [latitude, longitude].
  const center = [reach.lat, reach.lon];

  return (
    <MapContainer
      center={center}
      zoom={reach.zoom || 11}
      scrollWheelZoom={true}
      className="river-map"
    >
      {/* Automatically update the map position. */}
      <MapViewport
        center={center}
        zoom={reach.zoom || 11}
      />

      {/* Fit the map to the loaded spatial features. */}
      <FitLayerBounds layers={layers} />

      {/* ------------------------------------------
          7. BASEMAP SWITCHER
      ------------------------------------------ */}

      {/* Only one basemap is rendered at a time. */}
      <TileLayer
        key={baseMap}
        attribution={
          baseMap === "satellite"
            ? "Imagery © Esri, Maxar, Earthstar Geographics, and the GIS User Community"
            : '&copy; OpenStreetMap contributors'
        }
        url={
          baseMap === "satellite"
            ? "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
            : "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        }
        maxZoom={19}
        eventHandlers={{
          load: () => {
            console.log(`${baseMap} basemap loaded`);
          },

          tileerror: (event) => {
            console.error("Basemap tile error:", event);
          },
        }}
      />

      {/* ------------------------------------------
          8. BANKLINES AND CHANGE POLYGONS
      ------------------------------------------ */}

      {Object.keys(layerStyles).map((layerName) => {
        const geoJson = layers?.[layerName];

        // Skip disabled or unavailable layers.
        if (
          !visibleLayers?.[layerName] ||
          !geoJson?.features?.length
        ) {
          return null;
        }

        return (
          <GeoJSON
            key={layerName}
            data={geoJson}
            style={layerStyles[layerName]}
            onEachFeature={bindFeaturePopup}
          />
        );
      })}

      {/* ------------------------------------------
          9. EROSION HOTSPOTS
      ------------------------------------------ */}

      {visibleLayers?.hotspots &&
        layers?.hotspots?.features?.length > 0 && (
          <GeoJSON
            key="hotspots"
            data={layers.hotspots}
            pointToLayer={createHotspotMarker}
          />
        )}
    </MapContainer>
  );
}

export default RiverMap;
