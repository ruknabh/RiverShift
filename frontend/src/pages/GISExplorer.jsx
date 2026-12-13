
import { useEffect, useState } from "react";

import { getMapLayers } from "../services/api";

import RiverMap from "../features/map/RiverMap";
import MapLegend from "../features/map/MapLegend";
import LayerControl from "../features/map/LayerControl";

import "../styles/gis-explorer.css";

function GISExplorer({ metadata }) {
  // Store the currently selected study area.
  const [selectedArea, setSelectedArea] = useState("dhubri");

  // Store the selected background map.
  const [baseMap, setBaseMap] = useState("street");

  // Store the comparison years.
  const [yearA, setYearA] = useState(2021);
  const [yearB, setYearB] = useState(2025);

  // Store GeoJSON layers received from FastAPI.
  const [layers, setLayers] = useState({});

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // Control the visibility of individual GIS layers.
  const [visibleLayers, setVisibleLayers] = useState({
    bankline_a: true,
    bankline_b: true,
    erosion_zones: true,
    accretion_zones: true,
    hotspots: true,
  });

  // Fetch spatial data whenever the study area or years change.
  useEffect(() => {
    let cancelled = false;

    async function loadLayers() {
      setLoading(true);
      setError(null);
      setLayers({});

      try {
        const result = await getMapLayers(
          selectedArea,
          yearA,
          yearB
        );

        if (!cancelled) {
          setLayers(result);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadLayers();

    return () => {
      cancelled = true;
    };
  }, [selectedArea, yearA, yearB]);

  // Update the visibility of a selected GIS layer.
  const handleLayerChange = (layerName, isVisible) => {
    setVisibleLayers((previous) => ({
      ...previous,
      [layerName]: isVisible,
    }));
  };

  // Retrieve metadata for the selected study area.
  const reach = metadata?.reaches?.[selectedArea];

  if (!reach) {
    return <p>Study area metadata is unavailable.</p>;
  }

  return (
    <div className="gis-page">

      {/* Page heading */}
      <header className="gis-heading">
        <div>
          <h1>GIS Explorer</h1>
          <p>
            Explore riverbank boundaries and spatial changes.
          </p>
        </div>
      </header>

      {/* Study area, year and basemap filters */}
      <section className="gis-toolbar">

        <label>
          <span>Study Area</span>

          <select
            value={selectedArea}
            onChange={(event) =>
              setSelectedArea(event.target.value)
            }
          >
            {Object.entries(metadata.reaches).map(([id, area]) => (
              <option key={id} value={id}>
                {area.name}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span>Earlier Year</span>

          <select
            value={yearA}
            onChange={(event) =>
              setYearA(Number(event.target.value))
            }
          >
            {metadata.years
              .filter((year) => year < yearB)
              .map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
          </select>
        </label>

        <label>
          <span>Later Year</span>

          <select
            value={yearB}
            onChange={(event) =>
              setYearB(Number(event.target.value))
            }
          >
            {metadata.years
              .filter((year) => year > yearA)
              .map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
          </select>
        </label>

        {/* Basemap selection */}
        <label>
          <span>Base Map</span>

          <select
            value={baseMap}
            onChange={(event) =>
              setBaseMap(event.target.value)
            }
          >
            <option value="street">Street Map</option>
            <option value="satellite">Satellite Imagery</option>
          </select>
        </label>

      </section>

      {/* Map workspace */}
      <section className="gis-workspace">

        <div className="gis-map-container">

          {/* Map information header */}
          <div className="gis-map-header">
            <div>
              <h3>{reach.name}</h3>

              <p>
                {yearA} — {yearB} · {reach.lat}, {reach.lon}
              </p>
            </div>

            <span
              className={`gis-status ${
                loading ? "loading" : ""
              }`}
            >
              {loading
                ? "Loading layers..."
                : error
                  ? "Layer error"
                  : "Map ready"}
            </span>
          </div>

          {/* Display API errors */}
          {error && (
            <div className="gis-error">
              Unable to load map layers: {error}
            </div>
          )}

          {/* Main Leaflet map */}
          <RiverMap
            metadata={metadata}
            selectedReach={selectedArea}
            layers={layers}
            visibleLayers={visibleLayers}
            baseMap={baseMap}
          />

        </div>

        {/* Layer controls and map legend */}
        <aside className="gis-sidebar">

          <LayerControl
            visibleLayers={visibleLayers}
            onLayerChange={handleLayerChange}
            layers={layers}
          />

          <MapLegend />

        </aside>

      </section>
    </div>
  );
}

export default GISExplorer;
